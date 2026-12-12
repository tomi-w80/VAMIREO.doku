"""Fachlogik der Dokumentation (DOK-001 … DOK-010).

Zugriffsregeln (zentral, AUTH-010):
- Eine Dokumentation ist sichtbar, wenn der Benutzer auf **mindestens einen** Teilnehmer
  aktuell Zugriff hat. Entwürfe sieht nur ihr Verfasser.
- Teilnehmer, auf die der Benutzer keinen Zugriff hat, werden nicht namentlich angezeigt –
  weder in der aktuellen Fassung noch in früheren Versionen (nur als Anzahl).
- Anlegen/Teilnehmer hinzufügen: nur Klienten, auf die der Benutzer Zugriff hat (DOK-004).
- Entwurf bearbeiten, abschließen, verwerfen: nur der Verfasser.
- Korrektur (neue Version): Verfasser oder Leitung – jeweils nur mit Zugriff auf ALLE Teilnehmer.
- Nachtrag: alle, die die finalisierte Dokumentation sehen dürfen.
"""

import hashlib
import json
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, time
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import and_, exists, or_, select
from sqlalchemy.orm import Session

from app.access import accessible_client_condition
from app.core.config import get_settings
from app.models import (
    AckStatus,
    Attachment,
    Attendance,
    CareGroup,
    Client,
    DocCategory,
    DocStatus,
    DocType,
    Documentation,
    DocumentationParticipant,
    DocumentationStaff,
    DocumentationVersion,
    Role,
    Signature,
    User,
    UserGroupMembership,
    as_utc,
    utcnow,
)

MAX_CONTENT = 20000


class DocError(Exception):
    """Fachlicher Fehler mit Meldung für Benutzer. `status` = HTTP-Status."""

    def __init__(self, message: str, status: int = 422):
        super().__init__(message)
        self.status = status


def berlin_today() -> date:
    return datetime.now(ZoneInfo(get_settings().timezone_display)).date()


def recorded_date(doc: Documentation) -> date:
    return as_utc(doc.created_at).astimezone(ZoneInfo(get_settings().timezone_display)).date()


def backdated_days(doc: Documentation) -> int:
    """DOK-008: Wie viele Tage liegt das Leistungsdatum vor dem Erfassungstag?"""
    return max(0, (recorded_date(doc) - doc.service_date).days)


# --------------------------------------------------------------------------- Zugriff


def _participant_access(user: User):
    return exists().where(
        DocumentationParticipant.documentation_id == Documentation.id,
        Client.id == DocumentationParticipant.client_id,
        accessible_client_condition(user),
    )


def visible_docs_condition(user: User):
    """SQL-Bedingung: Benutzer darf die Dokumentation sehen."""
    return and_(
        _participant_access(user),
        or_(Documentation.status != DocStatus.DRAFT, Documentation.author_id == user.id),
    )


def accessible_client_ids(db: Session, user: User, client_ids: list[uuid.UUID]) -> set[uuid.UUID]:
    if not client_ids:
        return set()
    rows = db.execute(
        select(Client.id).where(Client.id.in_(client_ids), accessible_client_condition(user))
    ).scalars()
    return set(rows)


def get_visible(db: Session, user: User, doc_id: uuid.UUID) -> Documentation | None:
    return db.execute(
        select(Documentation).where(Documentation.id == doc_id, visible_docs_condition(user))
    ).scalar_one_or_none()


@dataclass
class Permissions:
    can_edit: bool
    can_correct: bool
    can_addendum: bool
    can_sign: bool
    # Aktuelle Fassung ist unterschrieben → nur noch Nachtrag (DOK-006, SIG-004)
    signed: bool


def is_signed(db: Session, doc: Documentation) -> bool:
    return (
        db.execute(
            select(Signature.id).where(
                Signature.documentation_id == doc.id, Signature.version_no == doc.version_no
            )
        ).first()
        is not None
    )


def permissions(db: Session, user: User, doc: Documentation) -> Permissions:
    is_author = doc.author_id == user.id
    if doc.status == DocStatus.DRAFT:
        return Permissions(
            can_edit=is_author, can_correct=False, can_addendum=False, can_sign=False, signed=False
        )
    ids = [p.client_id for p in doc.participants]
    sees_all = accessible_client_ids(db, user, ids) == set(ids)
    signed = is_signed(db, doc)
    may_correct = sees_all and not signed and (is_author or Role.LEAD.value in user.role_names)
    return Permissions(
        can_edit=False, can_correct=may_correct, can_addendum=True, can_sign=True, signed=signed
    )


# --------------------------------------------------------------------------- Eingaben


@dataclass
class ParticipantIn:
    client_id: uuid.UUID
    attendance: str | None = None


@dataclass
class DocFields:
    doc_type: str
    service_date: date
    participants: list[ParticipantIn]
    content: str = ""
    start_time: time | None = None
    end_time: time | None = None
    category_id: uuid.UUID | None = None
    group_id: uuid.UUID | None = None
    title: str | None = None
    responsible: str | None = None
    materials: str | None = None
    # Betreuungsdokumentation (Eingliederungshilfe)
    goal: str | None = None
    action_taken: str | None = None
    outcome: str | None = None
    follow_up: str | None = None
    involved_persons: str | None = None
    involved_staff: list[uuid.UUID] = field(default_factory=list)


CARE_TEXT_FIELDS = ("goal", "action_taken", "outcome", "follow_up", "involved_persons")
CARE_LABELS = {
    "goal": "Betreuungsziel / Förderziel",
    "action_taken": "Durchgeführte Maßnahme",
    "outcome": "Ergebnis / Reaktion",
    "follow_up": "Weiterer Handlungsbedarf",
    "involved_persons": "Beteiligte Personen",
}


def _clean(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip()
    return value or None


def validate_fields(
    db: Session,
    user: User,
    fields: DocFields,
    *,
    allow_quick: bool,
    current: Documentation | None = None,
) -> None:
    """Prüfungen, die bereits beim Speichern eines Entwurfs gelten.

    `current`: bei Korrekturen dürfen unveränderte Kategorie/Gruppe bestehen bleiben,
    auch wenn die korrigierende Person (z. B. Leitung) nicht Mitglied der Gruppe ist."""
    if fields.doc_type not in {t.value for t in DocType}:
        raise DocError("Unbekannter Dokumentationstyp.")
    if fields.doc_type == DocType.QUICK and not allow_quick:
        raise DocError("Eine Schnelldokumentation kann nur als Entwurf existieren.")
    if not fields.participants:
        raise DocError("Bitte mindestens einen Klienten auswählen.")
    ids = [p.client_id for p in fields.participants]
    if len(set(ids)) != len(ids):
        raise DocError("Ein Klient ist mehrfach ausgewählt.")
    # DOK-004: nur Klienten, auf die die erfassende Person Zugriff hat (aktive Klienten)
    allowed = accessible_client_ids(db, user, ids)
    active = set(
        db.execute(select(Client.id).where(Client.id.in_(ids), Client.is_active)).scalars()
    )
    if allowed & active != set(ids):
        raise DocError("Mindestens ein ausgewählter Klient ist für Sie nicht verfügbar.")
    for p in fields.participants:
        if p.attendance is not None and p.attendance not in {a.value for a in Attendance}:
            raise DocError("Unbekannter Teilnahmestatus.")

    today = berlin_today()
    if fields.service_date > today:
        raise DocError("Das Leistungsdatum darf nicht in der Zukunft liegen.")
    if fields.service_date.year < 1900:
        raise DocError("Ungültiges Leistungsdatum.")
    if fields.start_time and fields.end_time and fields.end_time <= fields.start_time:
        raise DocError("Die Endzeit muss nach der Startzeit liegen.")
    if len(fields.content) > MAX_CONTENT:
        raise DocError(f"Der Text ist länger als {MAX_CONTENT} Zeichen.")
    for name in CARE_TEXT_FIELDS:
        if len(getattr(fields, name) or "") > MAX_CONTENT:
            raise DocError(f"{CARE_LABELS[name]}: länger als {MAX_CONTENT} Zeichen.")
    if fields.involved_staff:
        if len(set(fields.involved_staff)) != len(fields.involved_staff):
            raise DocError("Ein Mitarbeiter ist mehrfach ausgewählt.")
        if user.id in fields.involved_staff:
            raise DocError(
                "Der Verfasser ist automatisch beteiligt und muss nicht ausgewählt werden."
            )
        active = set(
            db.execute(
                select(User.id).where(User.id.in_(fields.involved_staff), User.is_active.is_(True))
            ).scalars()
        )
        if active != set(fields.involved_staff) and not (
            current
            and {s.user_id for s in current.involved_staff} >= set(fields.involved_staff) - active
        ):
            raise DocError("Mindestens ein ausgewählter Mitarbeiter ist nicht verfügbar.")

    if fields.category_id is not None and not (
        current and current.category_id == fields.category_id
    ):
        category = db.get(DocCategory, fields.category_id)
        if category is None or not category.is_active:
            raise DocError("Die gewählte Kategorie ist nicht verfügbar.")
    if fields.group_id is not None and not (current and current.group_id == fields.group_id):
        group = db.get(CareGroup, fields.group_id)
        member = db.execute(
            select(UserGroupMembership.id).where(
                UserGroupMembership.group_id == fields.group_id,
                UserGroupMembership.user_id == user.id,
                UserGroupMembership.valid_from <= utcnow(),
                or_(
                    UserGroupMembership.valid_until.is_(None),
                    UserGroupMembership.valid_until > utcnow(),
                ),
            )
        ).first()
        # GR-002: keine Buchung in inaktive Gruppen; nur eigene Gruppen
        if group is None or not group.is_active or member is None:
            raise DocError("Die gewählte Gruppe ist für Sie nicht verfügbar.")


def validate_final(doc: Documentation) -> None:
    """DOK-001/002: Pflichtangaben je Typ vor dem Abschluss."""
    missing: list[str] = []
    if doc.doc_type == DocType.QUICK:
        raise DocError(
            "Eine Schnelldokumentation muss zuerst in eine vollständige Dokumentation "
            "umgewandelt werden."
        )
    if doc.category_id is None:
        missing.append("Kategorie")
    if doc.doc_type == DocType.CARE:
        # Entscheidung offene Frage Nr. 19: vorerst keine inhaltlichen Pflichtfelder
        pass
    elif not doc.content.strip():
        missing.append("Beschreibung" if doc.doc_type == DocType.MEASURE else "Dokumentationstext")
    if doc.doc_type == DocType.GROUP and len(doc.participants) < 2:
        missing.append("mindestens zwei Klienten")
    if doc.doc_type == DocType.MEASURE:
        if not doc.title:
            missing.append("Titel")
        if any(p.attendance is None for p in doc.participants):
            missing.append("Teilnahmestatus aller Teilnehmer")
    if missing:
        raise DocError("Zum Abschließen fehlen: " + ", ".join(missing) + ".")


def apply_fields(doc: Documentation, fields: DocFields) -> None:
    doc.doc_type = fields.doc_type
    doc.service_date = fields.service_date
    doc.start_time, doc.end_time = fields.start_time, fields.end_time
    doc.category_id, doc.group_id = fields.category_id, fields.group_id
    doc.title = _clean(fields.title)
    doc.content = fields.content.strip()
    is_measure = fields.doc_type == DocType.MEASURE
    doc.responsible = _clean(fields.responsible) if is_measure else None
    doc.materials = _clean(fields.materials) if is_measure else None
    is_care = fields.doc_type in (DocType.CARE, DocType.QUICK)
    for name in CARE_TEXT_FIELDS:
        setattr(doc, name, _clean(getattr(fields, name)) if is_care else None)
    existing_staff = {s.user_id: s for s in doc.involved_staff}
    doc.involved_staff = [
        existing_staff.get(uid) or DocumentationStaff(user_id=uid, position=i)
        for i, uid in enumerate(fields.involved_staff if is_care else [])
    ]
    for i, s in enumerate(doc.involved_staff):
        s.position = i

    existing = {p.client_id: p for p in doc.participants}
    new_list: list[DocumentationParticipant] = []
    for position, p in enumerate(fields.participants):
        participant = existing.get(p.client_id) or DocumentationParticipant(client_id=p.client_id)
        participant.position = position
        participant.attendance = (p.attendance or Attendance.PRESENT) if is_measure else None
        new_list.append(participant)
    doc.participants = new_list


# --------------------------------------------------------------------------- Versionen


def snapshot(db: Session, doc: Documentation) -> dict[str, Any]:
    category = db.get(DocCategory, doc.category_id) if doc.category_id else None
    group = db.get(CareGroup, doc.group_id) if doc.group_id else None
    clients = {
        c.id: c
        for c in db.execute(
            select(Client).where(Client.id.in_([p.client_id for p in doc.participants]))
        ).scalars()
    }
    staff_ids = [s.user_id for s in doc.involved_staff]
    staff_names = (
        dict(db.execute(select(User.id, User.display_name).where(User.id.in_(staff_ids))).all())
        if staff_ids
        else {}
    )
    # Nur vor dem Abschluss hinzugefügte Anhänge gehören zur Fassung (DOK-011, SIG-004)
    attachments = (
        db.execute(
            select(Attachment)
            .where(
                Attachment.documentation_id == doc.id,
                Attachment.status == "active",
                Attachment.after_final.is_(False),
            )
            .order_by(Attachment.uploaded_at)
        )
        .scalars()
        .all()
    )
    return {
        "doc_type": doc.doc_type,
        "service_date": doc.service_date.isoformat(),
        "start_time": doc.start_time.isoformat(timespec="minutes") if doc.start_time else None,
        "end_time": doc.end_time.isoformat(timespec="minutes") if doc.end_time else None,
        "category": {"id": str(category.id), "name": category.name} if category else None,
        "group": {"id": str(group.id), "name": group.name} if group else None,
        "title": doc.title,
        "content": doc.content,
        "responsible": doc.responsible,
        "materials": doc.materials,
        **{name: getattr(doc, name) for name in CARE_TEXT_FIELDS},
        "involved_staff": [staff_names.get(s.user_id, "–") for s in doc.involved_staff],
        "attachments": [
            {"filename": a.filename, "sha256": a.sha256, "size": a.size_bytes} for a in attachments
        ],
        "participants": [
            {
                "client_id": str(p.client_id),
                "customer_number": clients[p.client_id].customer_number,
                "name": f"{clients[p.client_id].first_name} {clients[p.client_id].last_name}",
                "attendance": p.attendance,
            }
            for p in doc.participants
        ],
    }


def content_hash(data: dict[str, Any]) -> str:
    canonical = json.dumps(data, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def add_version(
    db: Session, doc: Documentation, actor: User, *, kind: str, reason: str | None = None
) -> DocumentationVersion:
    data = snapshot(db, doc)
    doc.version_no += 1
    version = DocumentationVersion(
        documentation_id=doc.id,
        version_no=doc.version_no,
        created_by=actor.id,
        kind=kind,
        reason=reason,
        snapshot=data,
        content_hash=content_hash(data),
    )
    db.add(version)
    return version


def start_acknowledgements(doc: Documentation) -> None:
    """Maßnahmennachweis: Quittierung für anwesende Teilnehmer ausstehend (DOK-005/007).
    Die eigentliche Quittierung per Unterschrift folgt in P4."""
    for p in doc.participants:
        if doc.doc_type == DocType.MEASURE and p.attendance == Attendance.PRESENT:
            if p.ack_status == AckStatus.NOT_REQUIRED:
                p.ack_status = AckStatus.PENDING
        elif p.ack_status == AckStatus.PENDING:
            p.ack_status = AckStatus.NOT_REQUIRED


def ack_summary(participants: list[DocumentationParticipant]) -> str | None:
    """DOK-007: ausstehend / teilweise / vollständig (nur wenn Quittierung vorgesehen)."""
    relevant = [p for p in participants if p.ack_status != AckStatus.NOT_REQUIRED]
    if not relevant:
        return None
    done = sum(p.ack_status == AckStatus.ACKNOWLEDGED for p in relevant)
    if done == 0:
        return "pending"
    return "complete" if done == len(relevant) else "partial"


def finalize(db: Session, doc: Documentation, actor: User) -> None:
    validate_final(doc)
    start_acknowledgements(doc)
    doc.status = DocStatus.FINAL
    doc.finalized_at = utcnow()
    doc.finalized_by = actor.id
    doc.lock_version += 1
    add_version(db, doc, actor, kind="final")


def check_lock(doc: Documentation, lock_version: int) -> None:
    if doc.lock_version != lock_version:
        raise DocError(
            "Die Dokumentation wurde zwischenzeitlich von anderer Stelle gespeichert. "
            "Bitte neu laden – Ihre Eingaben wurden nicht übernommen.",
            status=409,
        )


def recorded_at(doc: Documentation) -> datetime:
    return as_utc(doc.created_at)
