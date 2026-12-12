"""Benachrichtigung „VAMIREO.doku wurde aktualisiert“ (ADR 0008, Nr. 36).

Beim Start vergleicht die API ihre Version mit der zuletzt gemeldeten. Hat sie sich geändert,
erhält jeder aktive Benutzer mit Rolle Leitung, Organisations- oder Systemadministration, der
eine E-Mail-Adresse hinterlegt hat, einen Versandauftrag in der E-Mail-Warteschlange (HL-103).
Der Worker-Dienst verschickt ihn mit Wiederholung bei vorübergehenden Fehlern. Die Mail enthält
nur Versionsnummer und Neuerungen – keine Klientendaten.
"""

import logging

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import __version__, audit
from app.changelog import releases_between
from app.core.config import get_settings
from app.db.session import get_sessionmaker
from app.files import organization as ORG
from app.mail import outbox, smtp
from app.models import AppSetting, MailJob, Role, User, UserRole, utcnow

log = logging.getLogger("lh.mail")

SETTING = "announced_version"
KIND = "version_notice"
#: „Leitungskraft oder höher“ (Entscheidung Nr. 36)
NOTIFIED_ROLES = (Role.LEAD.value, Role.ORG_ADMIN.value, Role.SYSTEM_ADMIN.value)


def _notified(db: Session, with_address: bool) -> list[User]:
    has_address = User.email.is_not(None) if with_address else User.email.is_(None)
    return list(
        db.execute(
            select(User)
            .where(
                User.is_active.is_(True),
                has_address,
                User.id.in_(select(UserRole.user_id).where(UserRole.role.in_(NOTIFIED_ROLES))),
            )
            .order_by(User.display_name)
        ).scalars()
    )


def recipients(db: Session) -> list[User]:
    return _notified(db, with_address=True)


def without_address(db: Session) -> list[User]:
    """Konten, die informiert würden, aber keine Adresse hinterlegt haben."""
    return _notified(db, with_address=False)


def compose(
    name: str, previous: str | None, current: str, organization: str | None
) -> tuple[str, str]:
    subject = f"VAMIREO.doku wurde auf Version {current} aktualisiert"
    lines = [
        f"Guten Tag {name},",
        "",
        f"VAMIREO.doku{f' ({organization})' if organization else ''} wurde auf Version {current} "
        f"aktualisiert{f' (bisher {previous})' if previous else ''}.",
    ]
    for release in releases_between(previous, current):
        lines += ["", f"Neu in Version {release.version} – {release.title}:"]
        lines += [f"  - {change}" for change in release.changes]
    lines += ["", "Alle Änderungen finden Sie in VAMIREO.doku unter „Software-Info“."]
    public_url = get_settings().public_url
    if public_url:
        lines.append(public_url)
    lines += [
        "",
        "Falls die Oberfläche noch die alte Version zeigt, laden Sie die Seite bitte einmal neu.",
        "",
        "Diese Nachricht wurde automatisch verschickt, weil für Ihr Konto (Leitung oder "
        "Administration) eine E-Mail-Adresse hinterlegt ist. Sie können die Adresse in "
        "VAMIREO.doku unter „Mein Profil“ ändern oder entfernen.",
    ]
    return subject, "\n".join(lines)


def _claim(db: Session, previous: str | None) -> bool:
    """Merkt die neue Version, bevor verschickt wird – höchstens ein Versand je Version,
    auch wenn mehrere API-Prozesse gleichzeitig starten oder der Versand abbricht."""
    try:
        if previous is None and db.get(AppSetting, SETTING) is None:
            db.add(AppSetting(key=SETTING, value=__version__, updated_at=utcnow()))
            db.commit()
            return True
        done = db.execute(
            update(AppSetting)
            .where(AppSetting.key == SETTING, AppSetting.value == previous)
            .values(value=__version__, updated_at=utcnow())
        )
        db.commit()
        return done.rowcount == 1
    except IntegrityError:  # ein anderer Prozess war schneller
        db.rollback()
        return False


def announce(db: Session) -> dict[str, object]:
    """Meldet eine neue Version genau einmal. Liefert, was geschehen ist (für Tests/Protokoll)."""
    previous = ORG.get(db, SETTING)
    if previous == __version__:
        return {"announced": False, "reason": "unchanged"}
    if not _claim(db, previous):
        return {"announced": False, "reason": "claimed"}

    queued = 0
    if smtp.enabled():
        for user in recipients(db):
            if outbox.queue(
                db,
                KIND,
                user.id,
                dedupe_key=f"{KIND}:{__version__}:{user.id}",
                meta={"version": __version__, "previous": previous},
            ):
                queued += 1

    audit.record(
        db,
        "version.announced",
        details={
            "version": __version__,
            "previous": previous,
            "mail": smtp.enabled(),
            "queued": queued,
        },
    )
    db.commit()
    return {"announced": True, "previous": previous, "queued": queued}


def _stale(db: Session, job: MailJob, user: User) -> str | None:
    """Kein Versand, wenn das Konto inaktiv ist oder nicht mehr benachrichtigt wird."""
    if not user.is_active:
        return "no_access"
    if not user.role_names & set(NOTIFIED_ROLES):
        return "not_recipient"
    return None


def _compose(db: Session, job: MailJob, user: User) -> tuple[str, str]:
    return compose(
        user.display_name,
        job.meta.get("previous"),
        job.meta.get("version", __version__),
        ORG.get(db, ORG.ORG_NAME),
    )


outbox.register(KIND, outbox.Kind(compose=_compose, stale=_stale))


def announce_in_background() -> None:
    """Beim Start der API aufgerufen – darf den Start nie verzögern oder verhindern."""
    try:
        with get_sessionmaker()() as db:
            result = announce(db)
        if result.get("announced"):
            log.info("version gemeldet version=%s auftraege=%s", __version__, result.get("queued"))
    except Exception:  # noqa: BLE001 – ein Fehler hier darf die Anwendung nicht stoppen
        log.exception("versionshinweis fehlgeschlagen")
