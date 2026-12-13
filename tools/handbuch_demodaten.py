"""Synthetische Demodaten für die Handbuch-Bildschirmfotos (tools/handbuch-bilder.cjs).

Nur für eine leere Entwicklungs- oder Demo-Datenbank, NIE für Produktion (CLAUDE.md: nur
synthetische Daten). Ergänzt die Daten von ``python -m app.cli seed-demo`` um Versandaufträge der
E-Mail-Warteschlange (HL-103) in verschiedenen Zuständen, damit das Bild „E-Mail-Versand“
(Handbuch Kapitel 19) etwas zeigt. Es wird nichts verschickt; die Aufträge enthalten wie im
Betrieb nur Art, Empfänger-ID und Versionsangaben.

Für die Bilder der Windows-Anmeldung (HL-403) erhält demo.admin zusätzlich die
Verzeichnisadministration. Ist ``LH_KERBEROS_KEYTAB`` gesetzt, wird dort eine **synthetische**
Keytab mit Zufallsschlüsseln für ``HTTP/doku.vamireo.example@VAMIREO.EXAMPLE`` angelegt – sie passt
zu keinem echten Dienstkonto. Die API für die Bilder dann mit ``LH_LDAP=ad`` und derselben
``LH_KERBEROS_KEYTAB`` starten.

    cd backend
    LH_DATABASE_URL=postgresql+psycopg://…/vamireo_doku_demo alembic upgrade head
    LH_DATABASE_URL=… python -m app.cli seed-demo
    LH_DATABASE_URL=… python ../tools/handbuch_demodaten.py
"""

import os
import struct
import sys
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

os.environ.setdefault("LH_COOKIE_SECURE", "false")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from app import __version__
from app.core.config import get_settings
from app.db.session import get_sessionmaker
from app.mail import version_notice
from app.models import AppSetting, MailJob, Role, User, UserRole
from app.worker import SEEN_SETTING
from sqlalchemy import select

#: Zustand, Versuche, Fehlerkategorie, Grund – je Empfänger ein Auftrag
JOBS = (
    ("sent", 1, None, None),
    ("sent", 1, None, None),
    ("suppressed", 0, None, "not_recipient"),
    ("pending", 2, "timeout", None),
    ("failed", 1, "recipient_refused", None),
    ("review", 1, None, None),
)


class Fail(RuntimeError):
    pass


def mail_jobs() -> None:
    now = datetime.now(UTC)
    with get_sessionmaker()() as db:
        admin = db.execute(
            select(User).where(User.username == "demo.admin")
        ).scalar_one_or_none()
        if admin is None:
            raise Fail("Zuerst `python -m app.cli seed-demo` ausführen.")
        if db.execute(select(MailJob).limit(1)).first():
            raise Fail("Die Handbuch-Demodaten sind bereits vorhanden.")
        users = db.execute(select(User).order_by(User.username)).scalars().all()
        for index, (status, attempts, error, reason) in enumerate(JOBS):
            user = users[index % len(users)]
            created = now - timedelta(hours=6 - index)
            db.add(
                MailJob(
                    id=uuid.uuid4(),
                    kind=version_notice.KIND,
                    recipient_id=user.id,
                    meta={"version": __version__, "previous": "0.0.9"},
                    status=status,
                    reason=reason,
                    attempts=attempts,
                    created_at=created,
                    next_attempt_at=now + timedelta(minutes=5)
                    if status == "pending"
                    else created,
                    last_error_category=error,
                    last_error_at=created + timedelta(minutes=1) if error else None,
                    sent_at=created + timedelta(seconds=40)
                    if status == "sent"
                    else None,
                    finished_at=created + timedelta(seconds=40)
                    if status in ("sent", "suppressed", "failed")
                    else None,
                    dedupe_key=f"demo:{index}:{user.id}",
                )
            )
        db.merge(AppSetting(key=SEEN_SETTING, value=now.isoformat(), updated_at=now))
        db.commit()


DEMO_PRINCIPAL = ("HTTP", "doku.vamireo.example", "VAMIREO.EXAMPLE")


def demo_keytab() -> bytes:
    """MIT-Keytab 0x0502 mit zwei AES-Einträgen; Schlüssel sind Zufallszahlen (synthetisch)."""
    service, host, realm = DEMO_PRINCIPAL
    out = b"\x05\x02"
    for enctype, size in ((18, 32), (17, 16)):
        rec = struct.pack(">HH", 2, len(realm)) + realm.encode()
        for part in (service, host):
            rec += struct.pack(">H", len(part)) + part.encode()
        key = os.urandom(size)
        rec += struct.pack(">IIBHH", 1, 0, 2, enctype, len(key)) + key
        out += struct.pack(">i", len(rec)) + rec
    return out


def windows_login() -> None:
    with get_sessionmaker()() as db:
        admin = db.execute(select(User).where(User.username == "demo.admin")).scalar_one()
        if Role.DIRECTORY_ADMIN.value not in admin.role_names:
            admin.roles = [*admin.roles, UserRole(role=Role.DIRECTORY_ADMIN.value)]
            db.commit()
    target = os.environ.get("LH_KERBEROS_KEYTAB")
    if target and not (Path(target).exists() and Path(target).stat().st_size):
        Path(target).parent.mkdir(parents=True, exist_ok=True)
        Path(target).write_bytes(demo_keytab())
        print("Synthetische Keytab angelegt:", target)


def main() -> int:
    if get_settings().environment == "production":
        print("Fehler: Demodaten sind in Produktion nicht erlaubt.", file=sys.stderr)
        return 1
    try:
        mail_jobs()
        windows_login()
    except Fail as exc:
        print("Fehler:", exc, file=sys.stderr)
        return 1
    print("Handbuch-Demodaten angelegt.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
