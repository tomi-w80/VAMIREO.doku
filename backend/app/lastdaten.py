"""Synthetische Daten für den Lasttest (NFR-001).

Legt in einer **Test-Datenbank** an, was NFR-001 als typische Pilotlast nennt: 10.000 Klienten
und 50 Konten, die sich gleichzeitig anmelden, dazu Fachbereiche, Gruppen, Zuordnungen und
abgeschlossene Dokumentationen. Alle Namen sind aus kurzen Listen zusammengesetzt und gehören zu
niemandem (CLAUDE.md: nur synthetische Daten). Im Betrieb (``LH_ENVIRONMENT=production``) lehnt
der Befehl ab; danach wird die Test-Datenbank verworfen.

    python -m app.cli lastdaten [--klienten 10000] [--nutzer 50] [--dokumentationen 10]

Verteilung der Konten (``last.001`` …), angelehnt an eine Einrichtung mit Werkstatt, Wohnen und
Außenarbeitsplätzen; je Gruppe 50 Klienten:

- 2 Konten Organisationsadministration in je 40 Gruppen (sehen 2.000 Klienten – die Grenze der
  Übersicht „Meine Klienten“, der schwerste Fall),
- 16 % Leitung in je 10 Gruppen (500 Klienten),
- die übrigen Betreuungskräfte in je 3 Gruppen (150 Klienten).

Die Dokumentationen verteilen sich über die letzten zwei Jahre; Verfasser ist eine Person mit
Zugriff auf den Klienten. Abgeschlossen wird wie in der Anwendung über ``finalize`` – mit Fassung
und Prüfsumme (DOK-006).
"""

import secrets
import sys
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta

from sqlalchemy import func, insert, select
from sqlalchemy.orm import Session

from app import audit
from app.core.security import hash_password
from app.documentation.service import finalize
from app.models import (
    AuthSource,
    CareGroup,
    Client,
    ClientGroupMembership,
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

PREFIX = "last."
GROUP_SIZE = 50
ORG_ADMIN_GROUPS = 40
LEAD_GROUPS = 10
STAFF_GROUPS = 3
BATCH = 500

DEPARTMENTS = ("Last Werkstatt", "Last Wohnen", "Last Außenarbeitsplätze", "Last Förderbereich")
CATEGORIES = ("Last Verlaufsbericht", "Last Gespräch", "Last Beobachtung")
FIRST_NAMES = (
    "Monika", "Peter", "Sabine", "Tom", "Lisa", "Jan", "Anke", "Uwe", "Katrin", "Frank",
    "Petra", "Jens", "Silke", "Dirk", "Heike", "Sven", "Birgit", "Lars", "Nicole", "Marco",
)  # fmt: skip
LAST_NAMES = (
    "Meyer", "Schulz", "Lehmann", "Krause", "Wolf", "Beispiel", "Muster", "Probe", "Test",
    "Fischer", "Weber", "Becker", "Hoffmann", "Koch", "Richter", "Klein", "Neumann", "Schwarz",
    "Zimmermann", "Braun", "Hartmann", "Lange", "Werner", "Krüger", "Schmitt",
)  # fmt: skip
TEXTS = (
    "Synthetischer Lasttext: Arbeitsauftrag selbstständig erledigt, Pausen eingehalten.",
    "Synthetischer Lasttext: Gespräch über die Wochenplanung, Ziele besprochen.",
    "Synthetischer Lasttext: Unterstützung beim Einkauf, sicher im Straßenverkehr.",
)


class LastdatenError(Exception):
    pass


@dataclass
class Umfang:
    klienten: int = 10_000
    nutzer: int = 50
    dokumentationen: int = 10  # je Klient
    entwuerfe_je_nutzer: int = 3


@dataclass
class Ergebnis:
    passwort: str
    klienten: int = 0
    gruppen: int = 0
    nutzer: dict[str, int] = field(default_factory=dict)  # Rolle → Anzahl
    dokumentationen: int = 0
    entwuerfe: int = 0


def _role_of(index: int, total: int) -> tuple[Role, int]:
    """Rolle und Anzahl der Gruppen für das Konto mit dieser laufenden Nummer (ab 0)."""
    leads = max(1, round(total * 0.16)) if total >= 3 else 0
    org_admins = 2 if total >= 10 else 0
    if index < org_admins:
        return Role.ORG_ADMIN, ORG_ADMIN_GROUPS
    if index < org_admins + leads:
        return Role.LEAD, LEAD_GROUPS
    return Role.STAFF, STAFF_GROUPS


def erzeugen(db: Session, umfang: Umfang, passwort: str | None = None) -> Ergebnis:
    if umfang.klienten < 1 or umfang.nutzer < 1 or umfang.dokumentationen < 0:
        raise LastdatenError("Klienten und Konten müssen mindestens 1 sein.")
    existing = db.execute(
        select(func.count()).select_from(User).where(User.username.like(f"{PREFIX}%"))
    ).scalar_one()
    if existing:
        raise LastdatenError(
            "Lastdaten sind bereits vorhanden. Für einen neuen Lauf die Test-Datenbank verwerfen."
        )
    passwort = passwort or "Last-" + secrets.token_urlsafe(12)
    result = Ergebnis(passwort=passwort)
    now = utcnow()
    since = now - timedelta(days=800)

    departments = [Department(name=name) for name in DEPARTMENTS]
    categories = [DocCategory(name=name) for name in CATEGORIES]
    db.add_all(departments + categories)
    db.flush()
    category_ids = [c.id for c in categories]

    group_count = max(1, -(-umfang.klienten // GROUP_SIZE))
    groups = [
        CareGroup(name=f"Last-Gruppe {i + 1:03d}", department_id=departments[i % 4].id)
        for i in range(group_count)
    ]
    db.add_all(groups)
    db.flush()
    result.gruppen = group_count

    # Konten: ein Passwort-Hash für alle (Argon2 ist absichtlich langsam)
    password_hash = hash_password(passwort)
    users: list[User] = []
    group_users: dict[int, list[User]] = {}
    user_groups: list[range] = []
    for index in range(umfang.nutzer):
        role, count = _role_of(index, umfang.nutzer)
        user = User(
            username=f"{PREFIX}{index + 1:03d}",
            display_name=f"Last Konto {index + 1:03d}",
            auth_source=AuthSource.LOCAL,
            password_hash=password_hash,
            roles=[UserRole(role=role)],
        )
        db.add(user)
        users.append(user)
        result.nutzer[role.value] = result.nutzer.get(role.value, 0) + 1
        start = (index * STAFF_GROUPS) % group_count
        user_groups.append(range(start, start + min(count, group_count)))
        for offset in range(min(count, group_count)):
            group_users.setdefault((start + offset) % group_count, []).append(user)
    db.flush()
    user_ids = [u.id for u in users]
    db.execute(
        insert(UserGroupMembership),
        [
            {
                "id": uuid.uuid4(),
                "user_id": user.id,
                "group_id": groups[g].id,
                "valid_from": since,
                "created_at": now,
            }
            for g, members in group_users.items()
            for user in members
        ],
    )

    # Klienten in Blöcken; Kundennummern sind Text mit führender Null (CSV-002)
    client_ids: list[tuple[uuid.UUID, int]] = []
    for block in range(0, umfang.klienten, BATCH):
        rows = []
        for i in range(block, min(block + BATCH, umfang.klienten)):
            first = FIRST_NAMES[i % len(FIRST_NAMES)]
            rows.append(
                {
                    "id": uuid.uuid4(),
                    "customer_number": f"09{i:06d}",
                    "first_name": first,
                    "last_name": LAST_NAMES[(i // len(FIRST_NAMES)) % len(LAST_NAMES)],
                    "birth_date": date(1960 + i % 45, 1 + i % 12, 1 + i % 28),
                    "department": DEPARTMENTS[(i // GROUP_SIZE) % 4],
                    "entry_date": date(2015 + i % 10, 1, 1),
                    "postal_code": "06484",
                    "city": "Musterstadt",
                    "street": "Musterweg",
                    "house_number": str(i % 90 + 1),
                    "is_active": True,
                    "version": 1,
                    "created_at": now,
                    "updated_at": now,
                }
            )
        db.execute(insert(Client), rows)
        db.execute(
            insert(ClientGroupMembership),
            [
                {
                    "id": uuid.uuid4(),
                    "client_id": row["id"],
                    "group_id": groups[(block + n) // GROUP_SIZE].id,
                    "valid_from": since,
                    "created_at": now,
                }
                for n, row in enumerate(rows)
            ],
        )
        client_ids.extend((row["id"], (block + n) // GROUP_SIZE) for n, row in enumerate(rows))
    result.klienten = len(client_ids)
    db.commit()

    # Dokumentationen: je Klient mehrere, abgeschlossen wie in der Anwendung. Nach jedem Block
    # werden die Objekte aus der Sitzung gelöst; ab hier daher nur noch mit Kennungen arbeiten.
    today = now.date()
    author_ids = {g: [u.id for u in members] for g, members in group_users.items()}
    actors = {u.id: u for u in users}
    clients_by_group: dict[int, list[uuid.UUID]] = {}
    for cid, g in client_ids:
        clients_by_group.setdefault(g, []).append(cid)
    pending: list[Documentation] = []
    counter = 0
    for client_id, g in client_ids:
        authors = author_ids.get(g) or user_ids
        for k in range(umfang.dokumentationen):
            counter += 1
            doc = Documentation(
                doc_type=DocType.CARE,
                status=DocStatus.DRAFT,
                author_id=authors[counter % len(authors)],
                service_date=today - timedelta(days=(counter * 7 + k) % 730),
                start_time=time(8 + counter % 8, 0),
                end_time=time(9 + counter % 8, 0),
                category_id=category_ids[counter % len(category_ids)],
                content=TEXTS[counter % len(TEXTS)],
                outcome="Synthetisch: Ziel teilweise erreicht.",
                lock_version=1,
                version_no=0,
                participants=[DocumentationParticipant(client_id=client_id, position=0)],
            )
            db.add(doc)
            pending.append(doc)
        if len(pending) >= BATCH:
            _finalize_all(db, pending, actors)
            result.dokumentationen += len(pending)
            pending = []
    if pending:
        _finalize_all(db, pending, actors)
        result.dokumentationen += len(pending)

    # Offene Entwürfe für die Startseite („Offene Entwürfe“)
    for user_id, own_groups in zip(user_ids, user_groups, strict=True):
        own_clients = clients_by_group.get(own_groups.start % group_count, [])
        for cid in own_clients[: umfang.entwuerfe_je_nutzer]:
            db.add(
                Documentation(
                    doc_type=DocType.CARE,
                    status=DocStatus.DRAFT,
                    author_id=user_id,
                    service_date=today,
                    category_id=category_ids[0],
                    content="Synthetischer Entwurf für den Lasttest.",
                    lock_version=1,
                    version_no=0,
                    participants=[DocumentationParticipant(client_id=cid, position=0)],
                )
            )
            result.entwuerfe += 1
    audit.record(
        db,
        "lastdaten.created",
        details={
            "clients": result.klienten,
            "users": umfang.nutzer,
            "documentations": result.dokumentationen,
        },
    )
    db.commit()
    return result


def _finalize_all(db: Session, docs: list[Documentation], actors: dict[uuid.UUID, User]) -> None:
    db.flush()
    for doc in docs:
        finalize(db, doc, actors[doc.author_id])
    db.commit()
    db.expunge_all()
    # expunge_all trennt auch die Konten; für die nächsten Fassungen neu laden
    for user_id in list(actors):
        actors[user_id] = db.get(User, user_id)


def main(klienten: int, nutzer: int, dokumentationen: int) -> int:
    from app.core.config import get_settings
    from app.db.session import get_sessionmaker

    if get_settings().environment == "production":
        print(
            "Fehler: Lastdaten sind im Betrieb nicht erlaubt – nur in einer Test-Datenbank.",
            file=sys.stderr,
        )
        return 1
    started = datetime.now()
    with get_sessionmaker()() as db:
        try:
            result = erzeugen(db, Umfang(klienten, nutzer, dokumentationen))
        except LastdatenError as exc:
            print(f"Fehler: {exc}", file=sys.stderr)
            return 1
    seconds = (datetime.now() - started).total_seconds()
    roles = ", ".join(f"{n} {r}" for r, n in sorted(result.nutzer.items()))
    print(f"Lastdaten angelegt in {seconds:.0f} s:")
    print(f"  {result.klienten} Klienten in {result.gruppen} Gruppen")
    print(f"  {nutzer} Konten {PREFIX}001 … ({roles})")
    print(f"  {result.dokumentationen} abgeschlossene Dokumentationen, {result.entwuerfe} Entwürfe")
    print("Passwort für alle Lastkonten:", result.passwort)
    return 0
