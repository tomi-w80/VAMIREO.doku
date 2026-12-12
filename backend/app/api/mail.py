"""E-Mail-Versand: Status und Testnachricht (ADR 0008) – nur Systemadministration."""

import uuid
from datetime import datetime

from fastapi import APIRouter, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import func, select

from app import __version__, audit, worker
from app.api.admin import SystemAdmin
from app.auth.deps import DbSession
from app.files import organization as ORG
from app.mail import smtp
from app.mail import version_notice as notice
from app.models import MAIL_STATUSES, MailJob, utcnow

router = APIRouter(prefix="/admin/mail", tags=["Verwaltung"])


class MailStatus(BaseModel):
    enabled: bool
    version: str
    announced_version: str | None
    #: Leitung/Administration mit bzw. ohne hinterlegte Adresse (nur Anzahl)
    recipients: int
    without_address: int
    own_address: bool


@router.get("", response_model=MailStatus, summary="Status des E-Mail-Versands")
def mail_status(actor: SystemAdmin, db: DbSession) -> MailStatus:
    return MailStatus(
        enabled=smtp.enabled(),
        version=__version__,
        announced_version=ORG.get(db, notice.SETTING),
        recipients=len(notice.recipients(db)),
        without_address=len(notice.without_address(db)),
        own_address=bool(actor.email),
    )


@router.post("/test", status_code=status.HTTP_204_NO_CONTENT, summary="Testnachricht an mich")
def send_test(actor: SystemAdmin, db: DbSession) -> None:
    """Schickt eine Testnachricht ausschließlich an die eigene, hinterlegte Adresse."""
    if not smtp.enabled():
        raise HTTPException(
            status.HTTP_409_CONFLICT, detail="Der E-Mail-Versand ist ausgeschaltet."
        )
    if not actor.email:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail="Bitte zuerst im eigenen Profil eine E-Mail-Adresse hinterlegen.",
        )
    try:
        smtp.send(
            actor.email,
            "VAMIREO.doku: Testnachricht",
            f"Guten Tag {actor.display_name},\n\n"
            "der E-Mail-Versand von VAMIREO.doku ist eingerichtet und funktioniert.\n\n"
            f"Version {__version__}\n",
        )
    except smtp.MailError as exc:
        audit.record(db, "mail.test", actor_id=actor.id, details={"ok": False, "code": exc.code})
        db.commit()
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, detail=smtp.reason(exc.code)) from None
    audit.record(db, "mail.test", actor_id=actor.id, details={"ok": True})
    db.commit()


# ------------------------------------------- E-Mail-Warteschlange (HL-103)


class MailJobOut(BaseModel):
    """Nur Metadaten – keine Adresse, kein Inhalt."""

    id: uuid.UUID
    kind: str
    status: str
    reason: str | None
    attempts: int
    created_at: datetime
    next_attempt_at: datetime | None
    sent_at: datetime | None
    finished_at: datetime | None
    last_error_category: str | None
    last_error_at: datetime | None
    #: verständliche Erklärung der Fehlerkategorie
    error_text: str | None


class MailOverview(BaseModel):
    enabled: bool
    #: letzter Lauf des Worker-Dienstes (None = noch nie)
    worker_seen: datetime | None
    counts: dict[str, int]
    total: int
    items: list[MailJobOut]


def _job_out(job: MailJob) -> MailJobOut:
    return MailJobOut(
        id=job.id,
        kind=job.kind,
        status=job.status,
        reason=job.reason,
        attempts=job.attempts,
        created_at=job.created_at,
        next_attempt_at=job.next_attempt_at if job.status == "pending" else None,
        sent_at=job.sent_at,
        finished_at=job.finished_at,
        last_error_category=job.last_error_category,
        last_error_at=job.last_error_at,
        error_text=smtp.reason(job.last_error_category) if job.last_error_category else None,
    )


@router.get("/jobs", response_model=MailOverview, summary="E-Mail-Warteschlange")
def mail_jobs(
    actor: SystemAdmin,
    db: DbSession,
    status_filter: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> MailOverview:
    if status_filter is not None and status_filter not in MAIL_STATUSES:
        raise HTTPException(422, detail="Unbekannter Status.")
    counts = dict(db.execute(select(MailJob.status, func.count()).group_by(MailJob.status)).all())
    stmt = select(MailJob)
    if status_filter:
        stmt = stmt.where(MailJob.status == status_filter)
    total = db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()
    jobs = db.execute(
        stmt.order_by(MailJob.created_at.desc(), MailJob.id).limit(limit).offset(offset)
    ).scalars()
    seen = ORG.get(db, worker.SEEN_SETTING)
    return MailOverview(
        enabled=smtp.enabled(),
        worker_seen=datetime.fromisoformat(seen) if seen else None,
        counts=counts,
        total=total,
        items=[_job_out(job) for job in jobs],
    )


def _decide(db: DbSession, job_id: uuid.UUID) -> MailJob:
    job = db.execute(
        select(MailJob).where(MailJob.id == job_id).with_for_update()
    ).scalar_one_or_none()
    if job is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Versandauftrag nicht gefunden.")
    if job.status not in ("review", "failed"):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail="Nur Aufträge „zur Prüfung“ oder „fehlgeschlagen“ lassen sich entscheiden.",
        )
    return job


@router.post("/jobs/{job_id}/retry", response_model=MailJobOut, summary="Erneut senden")
def retry_job(job_id: uuid.UUID, actor: SystemAdmin, db: DbSession) -> MailJobOut:
    """Erneut senden. Vor dem Versand prüft der Worker erneut, ob der Auftrag noch passt."""
    job = _decide(db, job_id)
    previous = job.status
    job.status, job.attempts, job.reason = "pending", 0, None
    job.next_attempt_at, job.claimed_until, job.finished_at = utcnow(), None, None
    audit.record(
        db,
        "mail_job.retried",
        actor_id=actor.id,
        entity="mail_job",
        entity_id=job.id,
        details={"from": previous},
    )
    db.commit()
    return _job_out(job)


@router.post("/jobs/{job_id}/discard", response_model=MailJobOut, summary="Verwerfen")
def discard_job(job_id: uuid.UUID, actor: SystemAdmin, db: DbSession) -> MailJobOut:
    job = _decide(db, job_id)
    previous = job.status
    job.status, job.finished_at, job.claimed_until = "discarded", utcnow(), None
    audit.record(
        db,
        "mail_job.discarded",
        actor_id=actor.id,
        entity="mail_job",
        entity_id=job.id,
        details={"from": previous},
    )
    db.commit()
    return _job_out(job)
