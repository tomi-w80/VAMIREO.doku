"""Verwaltungsbefehle für die Kommandozeile.

python -m app.cli create-admin <benutzername> [--name "Anzeigename"]
    Legt ein lokales Konto mit der Rolle Systemadministration an (TA-P04). Das Startpasswort wird
    erzeugt und nur einmal angezeigt; bei der ersten Anmeldung sind ein neues Passwort und die
    Zwei-Faktor-Anmeldung Pflicht.

python -m app.cli reset-2fa <benutzername>
    Notfallweg: Zwei-Faktor-Anmeldung eines Kontos zurücksetzen (TA-P05).

python -m app.cli seed-demo
    Legt SYNTHETISCHE Demodaten an (Gruppen, Klienten, Testkonten). In Produktion gesperrt.

python -m app.cli lastdaten [--klienten 10000] [--nutzer 50] [--dokumentationen 10]
    Legt SYNTHETISCHE Daten für den Lasttest an (NFR-001, tools/lasttest.py). In Produktion
    gesperrt; nur für eine Test-Datenbank, die danach verworfen wird.
"""

import argparse
import re
import secrets
import shutil
import sys
import uuid
from datetime import date, timedelta
from pathlib import Path

from sqlalchemy import delete, func, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app import audit
from app.auth import mfa, role_rules
from app.core import password_policy
from app.core.config import get_settings
from app.core.security import hash_password
from app.db.session import get_engine, get_sessionmaker
from app.documentation.service import berlin_today
from app.documentation.service import finalize as finalize_doc
from app.models import (
    AuthSession,
    AuthSource,
    CareGroup,
    Client,
    ClientAssignment,
    ClientContact,
    ClientGroupMembership,
    ContactPerson,
    ContactPersonRole,
    ContactRole,
    Department,
    DocCategory,
    DocStatus,
    DocType,
    Documentation,
    DocumentationParticipant,
    Role,
    User,
    UserGroupMembership,
    UserRole,
    utcnow,
)

DEMO_PASSWORD = "Demo-Passwort-2026"  # noqa: S105 – nur für synthetische Entwicklungsdaten


def _user_exists(db: Session, username: str) -> bool:
    return (
        db.execute(select(User.id).where(func.lower(User.username) == username)).first() is not None
    )


def create_admin(username: str, display_name: str | None) -> int:
    """Erst-Administrationskonto (TA-P04): nur Systemadministration, kein fachliches Recht.

    Das Passwort wird erzeugt und nur einmal angezeigt; bei der ersten Anmeldung sind ein
    neues Passwort und die Einrichtung der Zwei-Faktor-Anmeldung Pflicht (HL-401).
    """
    username = username.strip().lower()
    if not re.fullmatch(r"[a-z0-9._-]{3,150}", username):
        print(
            "Fehler: Benutzername nur aus a–z, 0–9, Punkt, Unterstrich, Bindestrich (3–150).",
            file=sys.stderr,
        )
        return 1
    with get_sessionmaker()() as db:
        if _user_exists(db, username):
            print(f"Fehler: Benutzer '{username}' existiert bereits.", file=sys.stderr)
            return 1
        password = _start_password()
        user = User(
            username=username,
            display_name=display_name or username,
            auth_source=AuthSource.LOCAL,
            password_hash=hash_password(password),
            must_change_password=True,
            roles=[UserRole(role=Role.SYSTEM_ADMIN)],
        )
        db.add(user)
        db.flush()
        audit.record(
            db,
            "user.created",
            entity="user",
            entity_id=user.id,
            details={"via": "cli", "roles": ["system_admin"]},
        )
        db.commit()
    print(f"Administrationskonto '{username}' wurde angelegt.")
    print(f"Startpasswort (wird nur jetzt angezeigt): {password}")
    print("Bei der ersten Anmeldung: neues Passwort vergeben und Zwei-Faktor-Anmeldung einrichten.")
    return 0


def _start_password() -> str:
    """Gut abtippbares Startpasswort, das die Passwortregeln erfüllt."""
    alphabet = "abcdefghjkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    while True:
        groups = ["".join(secrets.choice(alphabet) for _ in range(5)) for _ in range(4)]
        password = "-".join(groups)
        if not password_policy.violations(password):
            return password


def reset_2fa(username: str) -> int:
    """Notfallweg (TA-P05): Zwei-Faktor eines Kontos auf dem Server zurücksetzen."""
    username = username.strip().lower()
    with get_sessionmaker()() as db:
        user = db.execute(
            select(User).where(func.lower(User.username) == username)
        ).scalar_one_or_none()
        if user is None:
            print(f"Fehler: Benutzer '{username}' gibt es nicht.", file=sys.stderr)
            return 1
        mfa.disable(user)
        db.execute(delete(AuthSession).where(AuthSession.user_id == user.id))
        audit.record(db, "user.mfa_reset", entity="user", entity_id=user.id, details={"via": "cli"})
        db.commit()
    print(f"Zwei-Faktor-Anmeldung von '{username}' wurde zurückgesetzt.")
    print("Bei der nächsten Anmeldung wird sie neu eingerichtet.")
    return 0


def grant_directory_admin(username: str) -> int:
    """Erste Verzeichnisadministration vergeben (AUTH-006): In der Oberfläche darf nur, wer die
    Rolle hat, sie weitergeben – der erste Inhaber braucht deshalb den Zugang zum Server."""
    username = username.strip().lower()
    with get_sessionmaker()() as db:
        user = db.execute(
            select(User).where(func.lower(User.username) == username)
        ).scalar_one_or_none()
        if user is None:
            print(f"Fehler: Benutzer '{username}' gibt es nicht.", file=sys.stderr)
            return 1
        if Role.DIRECTORY_ADMIN.value in user.role_names:
            print(f"'{username}' hat die Verzeichnisadministration bereits.")
            return 0
        reason = role_rules.problem(
            user.auth_source, user.assigned_role_names | {Role.DIRECTORY_ADMIN.value}
        )
        if reason:
            print(f"Fehler: {reason}", file=sys.stderr)
            return 1
        user.roles = [*user.roles, UserRole(role=Role.DIRECTORY_ADMIN.value)]
        audit.record(
            db,
            "user.roles_changed",
            entity="user",
            entity_id=user.id,
            details={"via": "cli", "added": ["directory_admin"], "removed": []},
        )
        db.commit()
    print(f"'{username}' hat jetzt die Rolle Verzeichnisadministration.")
    return 0


def seed_demo() -> int:
    if get_settings().environment == "production":
        print("Fehler: Demodaten sind in Produktion nicht erlaubt (TECH-003).", file=sys.stderr)
        return 1
    with get_sessionmaker()() as db:
        if _user_exists(db, "demo.admin"):
            print("Demodaten sind bereits vorhanden.")
            return 0

        def user(username: str, name: str, *roles: Role) -> User:
            u = User(
                username=username,
                display_name=name,
                auth_source=AuthSource.LOCAL,
                password_hash=hash_password(DEMO_PASSWORD),
                roles=[UserRole(role=r) for r in roles],
            )
            db.add(u)
            return u

        # Getrennte Konten für Administration und fachliche Organisationsadministration (HL-402)
        admin = user("demo.admin", "Demo Administration", Role.SYSTEM_ADMIN)
        user("olga.orga", "Olga Organisation", Role.ORG_ADMIN)
        anna = user("anna.beispiel", "Anna Beispiel", Role.STAFF)
        bernd = user("bernd.muster", "Bernd Muster", Role.STAFF)
        carla = user("carla.leitung", "Carla Leitung", Role.LEAD)

        werkstatt = Department(name="Werkstatt")
        aussen = Department(name="Außenarbeitsplätze")
        db.add_all([werkstatt, aussen, Department(name="Wohnen")])
        tischlerei = CareGroup(name="Tischlerei", department_ref=werkstatt)
        garten = CareGroup(name="Garten- und Landschaftspflege", department_ref=werkstatt)
        aap = CareGroup(name="Außenarbeitsplätze Nord", department_ref=aussen)
        db.add_all([tischlerei, garten, aap])

        def client(nr: str, first: str, last: str, dept: str, year: int) -> Client:
            c = Client(
                customer_number=nr,
                first_name=first,
                last_name=last,
                department=dept,
                birth_date=date(year, 3, 14),
                birth_place="Musterstadt",
                entry_date=date(2020, 1, 1),
                salutation="Frau" if first in ("Monika", "Lisa", "Sabine") else "Herr",
                street="Musterweg",
                house_number=str(int(nr) % 40 + 1),
                postal_code="06484",
                city="Musterstadt",
                contract_start=date(2020, 2, 1),
                personnel_number="00" + nr[-3:],
            )
            db.add(c)
            return c

        meyer = client("0815", "Monika", "Meyer", "Werkstatt", 1985)
        schulz = client("00816", "Peter", "Schulz", "Werkstatt", 1990)
        lehmann = client("0817", "Sabine", "Lehmann", "Werkstatt", 1978)
        krause = client("0818", "Tom", "Krause", "Außenarbeitsplätze", 1995)
        wolf = client("0819", "Lisa", "Wolf", "Außenarbeitsplätze", 1988)
        db.flush()

        now = utcnow()
        db.add_all(
            [
                ClientGroupMembership(client_id=meyer.id, group_id=tischlerei.id),
                ClientGroupMembership(client_id=schulz.id, group_id=tischlerei.id),
                ClientGroupMembership(client_id=schulz.id, group_id=garten.id),
                ClientGroupMembership(client_id=lehmann.id, group_id=garten.id),
                ClientGroupMembership(client_id=krause.id, group_id=aap.id),
                ClientGroupMembership(client_id=wolf.id, group_id=aap.id),
                # Anna: Tischlerei + direkt Lisa Wolf
                UserGroupMembership(user_id=anna.id, group_id=tischlerei.id),
                ClientAssignment(user_id=anna.id, client_id=wolf.id),
                # Bernd: Garten, früher Außenarbeitsplätze (abgelaufen → kein Zugriff mehr)
                UserGroupMembership(user_id=bernd.id, group_id=garten.id),
                UserGroupMembership(
                    user_id=bernd.id,
                    group_id=aap.id,
                    valid_from=now - timedelta(days=400),
                    valid_until=now - timedelta(days=30),
                ),
                # Carla (Leitung): alle Werkstattgruppen
                UserGroupMembership(user_id=carla.id, group_id=tischlerei.id),
                UserGroupMembership(user_id=carla.id, group_id=garten.id),
            ]
        )
        # Dokumentationskategorien (synthetische Beispiele – im Echtbetrieb legt die
        # Organisationsadministration sie selbst fest)
        categories = [
            DocCategory(name=n)
            for n in (
                "Verlaufsbericht",
                "Gespräch",
                "Beobachtung",
                "Unterweisung/Belehrung",
            )
        ]
        db.add_all(categories)
        db.flush()
        example = Documentation(
            doc_type=DocType.CARE,
            status=DocStatus.DRAFT,
            author_id=anna.id,
            service_date=berlin_today(),
            category_id=categories[0].id,
            lock_version=1,
            version_no=0,
            content="Synthetischer Beispieltext: Arbeitsauftrag selbstständig erledigt, "
            "Pausen eingehalten.",
            participants=[DocumentationParticipant(client_id=meyer.id, position=0)],
        )
        db.add(example)
        db.flush()
        finalize_doc(db, example, anna)

        # Kontaktpersonen (synthetisch) und Zuordnung zu Monika Meyer
        def role(name: str) -> ContactRole:
            found = db.execute(
                select(ContactRole).where(ContactRole.name == name)
            ).scalar_one_or_none()
            if found is None:
                found = ContactRole(name=name)
                db.add(found)
                db.flush()
            return found

        arzt, betreuung, kosten = (
            role("Arzt/Ärztin"),
            role("Gesetzliche Betreuung"),
            role("Kostenträger"),
        )
        aerztin = ContactPerson(
            kind="person",
            title="Dr. med.",
            first_name="Erika",
            last_name="Musterärztin",
            organization="Hausarztpraxis Musterstadt",
            phone="03946 000000",
            city="Musterstadt",
            roles=[ContactPersonRole(role_id=arzt.id)],
        )
        betreuer = ContactPerson(
            kind="person",
            first_name="Hans",
            last_name="Beispielbetreuer",
            phone="0170 0000000",
            email="betreuung@example.org",
            roles=[ContactPersonRole(role_id=betreuung.id)],
        )
        amt = ContactPerson(
            kind="organization",
            organization="Landkreis Musterkreis – Sozialamt",
            city="Musterstadt",
            roles=[ContactPersonRole(role_id=kosten.id)],
        )
        db.add_all([aerztin, betreuer, amt])
        db.flush()
        start = date(2024, 1, 1)
        db.add_all(
            [
                ClientContact(
                    client_id=meyer.id, person_id=aerztin.id, role_id=arzt.id, valid_from=start
                ),
                ClientContact(
                    client_id=meyer.id,
                    person_id=betreuer.id,
                    role_id=betreuung.id,
                    valid_from=start,
                    is_emergency=True,
                    note="Aufgabenkreis: Vermögenssorge",
                ),
                ClientContact(
                    client_id=meyer.id, person_id=amt.id, role_id=kosten.id, valid_from=start
                ),
            ]
        )
        audit.record(db, "demo.seeded", actor_id=admin.id)
        db.commit()

    print("Synthetische Demodaten angelegt. Passwort für alle Demokonten:", DEMO_PASSWORD)
    print("  demo.admin     – Systemadministration (Zwei-Faktor bei der ersten Anmeldung)")
    print("  olga.orga      – Organisationsadministration (fachlich)")
    print("  anna.beispiel  – sieht Tischlerei (Meyer, Schulz) + direkt Wolf")
    print("  bernd.muster   – sieht Garten (Schulz, Lehmann); alte AAP-Zuordnung abgelaufen")
    print("  carla.leitung  – sieht Tischlerei + Garten")
    return 0


def import_vamireo(protocol_path: str | None) -> int:
    """Übernahme aus VAMIREO 0.37.5: Tar-Paket von der Standardeingabe (HL-305).

    Aufruf nur über scripts/import-from-vamireo, das die Übergabedatei entschlüsselt.
    """
    from app import uebernahme

    files_dir = Path(get_settings().files_dir)
    staging = files_dir / f".uebernahme-{uuid.uuid4().hex}"
    protocol = None
    try:
        uebernahme.extract(sys.stdin.buffer, staging)
        protocol = uebernahme.run(get_engine(), staging, files_dir)
    except uebernahme.TransferError as exc:
        print(f"Übernahme abgebrochen: {exc}", file=sys.stderr)
        return 1
    finally:
        shutil.rmtree(staging, ignore_errors=True)
    text_ = "\n".join(protocol.lines()) + "\n"
    print(text_, end="")
    if protocol_path:
        Path(protocol_path).write_text(text_, encoding="utf-8")
    return 0


def kerberos_test(kdc: str | None) -> int:
    """Windows-Anmeldung auf dem Server prüfen: Keytab lesen, Ticket vom AD holen, prüfen (0.5.4).

    Gibt nur Prinzipal, Schlüsselversion, Verschlüsselung und Fehlermeldungen aus – nie Schlüssel.
    """
    from app.auth import kerberos

    ok = True
    for passed, text_ in kerberos.self_test(kdc):
        print(("  OK      " if passed else "  FEHLER  ") + text_)
        ok = ok and passed
    print("Ergebnis: in Ordnung" if ok else "Ergebnis: nicht in Ordnung")
    return 0 if ok else 1


def fachdaten_entfernen(confirmed: bool) -> int:
    """Klientendaten und Demokonten entfernen, Einstellungen behalten (0.5.5, Nr. 77)."""
    from app import fachdaten

    with get_sessionmaker()() as db:
        if not confirmed:
            result = fachdaten.count(db)
            print("Würde entfernen (nichts geändert):")
            print("\n".join(result.lines()))
            print("  Demokonten:", ", ".join(result.demo_deleted) or "keine")
            print("Zum Ausführen: scripts/fachdaten-entfernen (legt vorher eine Sicherung an).")
            return 0
        try:
            result = fachdaten.remove(db)
        except OperationalError:
            db.rollback()
            print(
                "Abgebrochen, nichts geändert: Die Datenbank war länger als "
                f"{fachdaten.LOCK_TIMEOUT_S} Sekunden durch laufende Anfragen belegt. "
                "Bitte in einer ruhigen Zeit erneut versuchen.",
                file=sys.stderr,
            )
            return 1
    print("Entfernt:")
    print("\n".join(result.lines()))
    print("  Demokonten gelöscht:", ", ".join(result.demo_deleted) or "keine")
    if result.demo_deactivated:
        print("  Demokonten gesperrt (Verweise vorhanden):", ", ".join(result.demo_deactivated))
    print("Erhalten: Einstellungen, Organisation, Benutzerkonten, Rollen, Fachbereiche, Gruppen,")
    print("Kataloge und Audit-Protokoll.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    sub = parser.add_subparsers(dest="command", required=True)
    p_admin = sub.add_parser("create-admin", help="Lokales Administratorkonto anlegen")
    p_admin.add_argument("username")
    p_admin.add_argument("--name", help="Anzeigename")
    p_dir = sub.add_parser(
        "grant-directory-admin", help="Rolle Verzeichnisadministration vergeben (erste Person)"
    )
    p_dir.add_argument("username")
    p_mfa = sub.add_parser("reset-2fa", help="Zwei-Faktor eines Kontos zurücksetzen (Notfall)")
    p_mfa.add_argument("username")
    sub.add_parser("seed-demo", help="Synthetische Demodaten anlegen (nicht in Produktion)")
    p_imp = sub.add_parser(
        "import-vamireo", help="Übernahme aus VAMIREO 0.37.5 (Tar-Paket von stdin, HL-305)"
    )
    p_imp.add_argument("--protokoll", help="Protokoll zusätzlich in diese Datei schreiben")
    p_krb = sub.add_parser(
        "kerberos-test", help="Windows-Anmeldung prüfen: Keytab, Ticket vom AD, Prüfung (0.5.4)"
    )
    p_krb.add_argument(
        "--kdc", help="Domänencontroller (Name[:Port]); Vorgabe: LH_LDAP_HOST, sonst DNS"
    )
    p_fach = sub.add_parser(
        "fachdaten-entfernen",
        help="Klientendaten und Demokonten entfernen, Einstellungen behalten (0.5.5)",
    )
    p_fach.add_argument("--ja", action="store_true", help="wirklich löschen (sonst nur zählen)")
    p_last = sub.add_parser(
        "lastdaten", help="Synthetische Daten für den Lasttest (NFR-001, nicht in Produktion)"
    )
    p_last.add_argument("--klienten", type=int, default=10_000)
    p_last.add_argument("--nutzer", type=int, default=50)
    p_last.add_argument(
        "--dokumentationen", type=int, default=10, help="abgeschlossene Dokumentationen je Klient"
    )
    args = parser.parse_args(argv)

    if args.command == "lastdaten":
        from app import lastdaten

        return lastdaten.main(args.klienten, args.nutzer, args.dokumentationen)

    if args.command == "fachdaten-entfernen":
        return fachdaten_entfernen(args.ja)
    if args.command == "kerberos-test":
        return kerberos_test(args.kdc)

    if args.command == "import-vamireo":
        return import_vamireo(args.protokoll)

    if args.command == "create-admin":
        return create_admin(args.username, args.name)
    if args.command == "grant-directory-admin":
        return grant_directory_admin(args.username)
    if args.command == "reset-2fa":
        return reset_2fa(args.username)
    return seed_demo()


if __name__ == "__main__":
    raise SystemExit(main())
