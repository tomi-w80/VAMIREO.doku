"""Fachdaten entfernen vor dem Echtbetrieb (0.5.5, Nr. 77).

Entfernt alle Klientendaten samt Dokumentation, Anhängen, Unterschriften, Kontakten und
Mitteilungen sowie die Demokonten mit bekanntem Passwort. Es bleiben: Einstellungen (sys),
Organisation und Logo, Benutzerkonten, Rollen, Fachbereiche, Gruppen, Kataloge und das
Audit-Protokoll (das ohnehin keine Inhalte enthält, SEC-003).

Aufruf nur über ``scripts/fachdaten-entfernen`` (vorher Sicherung) oder
``python -m app.cli fachdaten-entfernen [--ja]``. Ohne ``--ja`` wird nur gezählt.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from sqlalchemy import delete, func, select, text, update
from sqlalchemy.orm import Session

from app import accounts, audit
from app.core.config import get_settings
from app.db.base import Base
from app.models import Client, User

#: Tabellen mit Klientendaten. Gelöscht wird in umgekehrter Abhängigkeitsfolge.
FACH_TABLES = frozenset(
    {
        "clients",
        "client_history",
        "csv_import_jobs",
        "csv_import_rows",
        "client_group_memberships",
        "client_assignments",
        "documentations",
        "documentation_participants",
        "documentation_versions",
        "documentation_addenda",
        "signatures",
        "documentation_staff",
        "attachments",
        "contact_persons",
        "contact_person_roles",
        "client_contacts",
        "client_documents",
        "client_notes",
        "client_consents",
        "client_favorites",
        "client_phones",
        "client_phone_purposes",
        "message_batches",
        "message_recipients",
    }
)
#: Lesbare Namen für die Ausgabe
LABELS = {
    "clients": "Klienten",
    "documentations": "Dokumentationen",
    "attachments": "Anhänge",
    "signatures": "Unterschriften",
    "client_documents": "Dokumente in Klientenakten",
    "client_notes": "Notizen",
    "contact_persons": "Kontaktpersonen",
    "message_batches": "Mitteilungen",
    "csv_import_jobs": "CSV-Importe",
}
#: Ordner, deren Dateien nur zu Fachdaten gehören – sie werden vollständig geleert
FACH_DIRS = ("attachments", "signatures")
#: Konten aus ``python -m app.cli seed-demo`` (gemeinsames, bekanntes Passwort)
# Höchstens so lange auf Sperren laufender Anfragen warten (nur PostgreSQL)
LOCK_TIMEOUT_S = 60

DEMO_USERNAMES = ("demo.admin", "olga.orga", "anna.beispiel", "bernd.muster", "carla.leitung")


@dataclass
class Result:
    rows: dict[str, int] = field(default_factory=dict)
    files: int = 0
    demo_deleted: list[str] = field(default_factory=list)
    demo_deactivated: list[str] = field(default_factory=list)

    def lines(self) -> list[str]:
        out = []
        for table, label in LABELS.items():
            out.append(f"  {label:<28} {self.rows.get(table, 0):>7}")
        other = sum(n for t, n in self.rows.items() if t not in LABELS)
        out.append(f"  {'weitere Einträge':<28} {other:>7}")
        out.append(f"  {'Dateien':<28} {self.files:>7}")
        return out


def _ordered_tables():  # noqa: ANN202
    return [t for t in reversed(Base.metadata.sorted_tables) if t.name in FACH_TABLES]


def _files_dir() -> Path:
    return Path(get_settings().files_dir)


def _fach_files(db: Session) -> list[Path]:
    """Dateien der Fachdaten: Inhalt der Ordner in FACH_DIRS und die Fotos der Klienten."""
    base = _files_dir()
    found = [
        p for d in FACH_DIRS if (base / d).is_dir() for p in (base / d).rglob("*") if p.is_file()
    ]
    photos = db.execute(select(Client.photo_file).where(Client.photo_file.is_not(None))).scalars()
    for name in photos:
        p = base / "photos" / Path(name).name
        if p.is_file():
            found.append(p)
    return found


def count(db: Session) -> Result:
    """Was entfernt würde – ohne etwas zu ändern."""
    result = Result()
    for table in _ordered_tables():
        result.rows[table.name] = db.execute(select(func.count()).select_from(table)).scalar_one()
    result.files = len(_fach_files(db))
    existing = db.execute(select(User.username).where(User.username.in_(DEMO_USERNAMES)))
    result.demo_deleted = sorted(existing.scalars())
    return result


def _release_demo_references(db: Session, ids: list) -> None:  # noqa: ANN001
    """Verweise anderer Datensätze auf Demokonten (z. B. „vergeben von“) leeren, soweit erlaubt."""
    for table, column in accounts._user_references():
        if table.name in ("users", *FACH_TABLES):
            continue
        if accounts.OWN_ROWS.get(table.name) == column.name or not column.nullable:
            continue
        db.execute(update(table).where(column.in_(ids)).values({column.name: None}))


def remove(db: Session, *, actor: str = "scripts/fachdaten-entfernen") -> Result:
    """Löscht Fachdaten und Demokonten in einer Transaktion; Dateien erst nach dem Commit."""
    result = count(db)
    files = _fach_files(db)
    tables = _ordered_tables()
    if db.get_bind().dialect.name == "postgresql":
        # Versionen, Nachträge, Unterschriften und Klientenverlauf sind per Trigger unveränderlich
        # (nur INSERT). TRUNCATE löst diese Zeilen-Trigger nicht aus. Ohne CASCADE: Verweist eine
        # Tabelle außerhalb der Liste auf Fachdaten, bricht PostgreSQL ab, statt mitzulöschen.
        # TRUNCATE wartet auf alle offenen Transaktionen auf diesen Tabellen; nicht endlos warten.
        db.execute(text(f"SET LOCAL lock_timeout = '{LOCK_TIMEOUT_S}s'"))
        names = ", ".join(t.name for t in tables)
        db.execute(text(f"TRUNCATE {names}"))  # noqa: S608 – feste Tabellennamen aus dem Modell
    else:
        for table in tables:
            db.execute(delete(table))

    demo = (
        db.execute(select(User).where(User.username.in_(DEMO_USERNAMES)).order_by(User.username))
        .scalars()
        .all()
    )
    _release_demo_references(db, [u.id for u in demo])
    db.flush()
    result.demo_deleted = []
    for user in demo:
        avatar = user.avatar_file
        if accounts.deletion_blockers(db, user):
            # Verweise ohne Löschmöglichkeit: Konto unbrauchbar machen statt löschen
            user.is_active = False
            user.password_hash = None
            user.roles.clear()
            user.mfa_secret_enc = user.mfa_pending_secret_enc = None
            user.mfa_enabled_at = None
            user.mfa_recovery_hashes = None
            user.avatar_file = None
            result.demo_deactivated.append(user.username)
        else:
            accounts.delete_user(db, user)
            result.demo_deleted.append(user.username)
        if avatar:
            files.append(_files_dir() / "photos" / Path(avatar).name)

    audit.record(
        db,
        "fachdaten.removed",
        details={
            "actor": actor,
            "rows": {k: v for k, v in result.rows.items() if v},
            "files": len(files),
            "demo_deleted": len(result.demo_deleted),
            "demo_deactivated": len(result.demo_deactivated),
        },
    )
    db.commit()
    for path in files:
        path.unlink(missing_ok=True)
    return result
