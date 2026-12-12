"""Dokumentationen: Anlegen, Entwürfe, Abschluss, Korrektur, Nachtrag, Suche (DOK-001 … DOK-010)."""

import uuid
from datetime import date, datetime, time
from typing import Annotated, Any, Literal

from fastapi import APIRouter, File, HTTPException, Query, Response, UploadFile, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import exists, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import audit
from app.api.admin_clients import read_upload
from app.auth.deps import CurrentUser, DbSession
from app.core.config import get_settings
from app.documentation import service as S
from app.documentation import signatures as SIG
from app.files import attachments as FILES
from app.files import organization as ORG
from app.models import (
    AckStatus,
    Attachment,
    CareGroup,
    Client,
    ClientGroupMembership,
    DocCategory,
    DocStatus,
    Documentation,
    DocumentationAddendum,
    DocumentationParticipant,
    DocumentationVersion,
    Signature,
    User,
    utcnow,
)
from app.reports import pdf as PDF

router = APIRouter(prefix="/documentations", tags=["Dokumentation"])

DocTypeLit = Literal["care", "group", "measure", "quick"]
AttendanceLit = Literal["present", "absent", "excused"]


# --------------------------------------------------------------------------- Schemas


class ParticipantIn(BaseModel):
    client_id: uuid.UUID
    attendance: AttendanceLit | None = None


class DocBody(BaseModel):
    service_date: date
    start_time: time | None = None
    end_time: time | None = None
    category_id: uuid.UUID | None = None
    group_id: uuid.UUID | None = None
    title: str | None = Field(default=None, max_length=200)
    content: str = Field(default="", max_length=S.MAX_CONTENT)
    responsible: str | None = Field(default=None, max_length=300)
    materials: str | None = Field(default=None, max_length=5000)
    participants: list[ParticipantIn] = Field(min_length=1, max_length=200)
    # Betreuungsdokumentation
    goal: str | None = Field(default=None, max_length=S.MAX_CONTENT)
    action_taken: str | None = Field(default=None, max_length=S.MAX_CONTENT)
    outcome: str | None = Field(default=None, max_length=S.MAX_CONTENT)
    follow_up: str | None = Field(default=None, max_length=S.MAX_CONTENT)
    involved_persons: str | None = Field(default=None, max_length=5000)
    involved_staff: list[uuid.UUID] = Field(default_factory=list, max_length=20)


class DocCreate(DocBody):
    doc_type: DocTypeLit
    #: Kennung des Geräts für offline erfasste Notizen; dieselbe Kennung legt nie zwei
    #: Dokumentationen an (ADR 0007).
    client_ref: uuid.UUID | None = None


class DocUpdate(DocCreate):
    lock_version: int


class LockIn(BaseModel):
    lock_version: int


class CorrectionIn(DocBody):
    lock_version: int
    reason: str = Field(min_length=5, max_length=1000)


class AddendumIn(BaseModel):
    text: str = Field(min_length=1, max_length=5000)


class ParticipantOut(BaseModel):
    client_id: uuid.UUID
    customer_number: str
    name: str
    attendance: str | None
    ack_status: str


class DocSummary(BaseModel):
    id: uuid.UUID
    doc_type: str
    status: str
    service_date: date
    start_time: time | None
    end_time: time | None
    title: str | None
    excerpt: str
    category_name: str | None
    group_name: str | None
    author_name: str | None
    is_own: bool
    created_at: datetime
    finalized_at: datetime | None
    version_no: int
    backdated_days: int
    participants: list[ParticipantOut]
    hidden_participants: int
    ack: str | None
    addenda_count: int
    has_follow_up: bool = False
    attachment_count: int = 0


class VersionMeta(BaseModel):
    version_no: int
    created_at: datetime
    created_by_name: str | None
    kind: str
    reason: str | None
    content_hash: str


class AddendumOut(BaseModel):
    id: uuid.UUID
    created_at: datetime
    author_name: str | None
    text: str


class PermissionsOut(BaseModel):
    can_edit: bool
    can_correct: bool
    can_addendum: bool
    can_sign: bool
    signed: bool


class SignatureOut(BaseModel):
    id: uuid.UUID
    signer_kind: str
    signer_name: str
    client_id: uuid.UUID | None
    signer_user_id: uuid.UUID | None
    version_no: int
    content_hash: str
    current: bool  # bezieht sich auf die aktuelle Fassung
    captured_at: datetime
    captured_by_name: str | None
    pointer_type: str


class StaffRef(BaseModel):
    user_id: uuid.UUID
    name: str


class AttachmentOut(BaseModel):
    id: uuid.UUID
    filename: str
    content_type: str
    size_bytes: int
    sha256: str
    scan_status: str
    uploaded_at: datetime
    uploaded_by_name: str | None
    after_final: bool


class DocDetail(DocSummary):
    content: str
    responsible: str | None
    materials: str | None
    goal: str | None
    action_taken: str | None
    outcome: str | None
    follow_up: str | None
    involved_persons: str | None
    involved_staff: list[StaffRef]
    attachments: list[AttachmentOut]
    category_id: uuid.UUID | None
    group_id: uuid.UUID | None
    lock_version: int
    versions: list[VersionMeta]
    addenda: list[AddendumOut]
    permissions: PermissionsOut
    signatures: list[SignatureOut]


class VersionDetail(VersionMeta):
    snapshot: dict[str, Any]
    hidden_participants: int


# --------------------------------------------------------------------------- Hilfen


def _fields(body: DocBody, doc_type: str) -> S.DocFields:
    return S.DocFields(
        doc_type=doc_type,
        service_date=body.service_date,
        participants=[S.ParticipantIn(p.client_id, p.attendance) for p in body.participants],
        content=body.content,
        start_time=body.start_time,
        end_time=body.end_time,
        category_id=body.category_id,
        group_id=body.group_id,
        title=body.title,
        responsible=body.responsible,
        materials=body.materials,
        goal=body.goal,
        action_taken=body.action_taken,
        outcome=body.outcome,
        follow_up=body.follow_up,
        involved_persons=body.involved_persons,
        involved_staff=list(body.involved_staff),
    )


def _http(exc: S.DocError) -> HTTPException:
    return HTTPException(exc.status, detail=str(exc))


def _not_found() -> HTTPException:
    # Gleiche Antwort für „gibt es nicht“ und „keine Berechtigung“ (AT-01, AT-20)
    return HTTPException(status.HTTP_404_NOT_FOUND, detail="Nicht gefunden.")


def _names(db: Session, ids: set[uuid.UUID], model, attr: str) -> dict[uuid.UUID, str]:
    if not ids:
        return {}
    rows = db.execute(select(model.id, getattr(model, attr)).where(model.id.in_(ids))).all()
    return {r[0]: r[1] for r in rows}


def _summaries(db: Session, user: User, docs: list[Documentation]) -> list[DocSummary]:
    client_ids = {p.client_id for d in docs for p in d.participants}
    allowed = S.accessible_client_ids(db, user, list(client_ids))
    clients = (
        {c.id: c for c in db.execute(select(Client).where(Client.id.in_(allowed))).scalars()}
        if allowed
        else {}
    )
    categories = _names(db, {d.category_id for d in docs if d.category_id}, DocCategory, "name")
    groups = _names(db, {d.group_id for d in docs if d.group_id}, CareGroup, "name")
    authors = _names(db, {d.author_id for d in docs}, User, "display_name")
    addenda: dict[uuid.UUID, int] = {}
    if docs:
        for (doc_id,) in db.execute(
            select(DocumentationAddendum.documentation_id).where(
                DocumentationAddendum.documentation_id.in_([d.id for d in docs])
            )
        ):
            addenda[doc_id] = addenda.get(doc_id, 0) + 1

    attachment_counts: dict[uuid.UUID, int] = {}
    if docs:
        for (doc_id,) in db.execute(
            select(Attachment.documentation_id).where(
                Attachment.documentation_id.in_([d.id for d in docs]),
                Attachment.status == "active",
            )
        ):
            attachment_counts[doc_id] = attachment_counts.get(doc_id, 0) + 1
    result = []
    for d in docs:
        visible = [p for p in d.participants if p.client_id in clients]
        text = " ".join((d.content or d.action_taken or d.outcome or "").split())
        result.append(
            DocSummary(
                id=d.id,
                doc_type=d.doc_type,
                status=d.status,
                service_date=d.service_date,
                start_time=d.start_time,
                end_time=d.end_time,
                title=d.title,
                excerpt=text[:160] + ("…" if len(text) > 160 else ""),
                category_name=categories.get(d.category_id) if d.category_id else None,
                group_name=groups.get(d.group_id) if d.group_id else None,
                author_name=authors.get(d.author_id),
                is_own=d.author_id == user.id,
                created_at=d.created_at,
                finalized_at=d.finalized_at,
                version_no=d.version_no,
                backdated_days=S.backdated_days(d),
                participants=[
                    ParticipantOut(
                        client_id=p.client_id,
                        customer_number=clients[p.client_id].customer_number,
                        name=f"{clients[p.client_id].first_name} {clients[p.client_id].last_name}",
                        attendance=p.attendance,
                        ack_status=p.ack_status,
                    )
                    for p in visible
                ],
                hidden_participants=len(d.participants) - len(visible),
                ack=S.ack_summary(visible),
                addenda_count=addenda.get(d.id, 0),
                has_follow_up=bool(d.follow_up),
                attachment_count=attachment_counts.get(d.id, 0),
            )
        )
    return result


def _signatures(db: Session, user: User, doc: Documentation) -> list[SignatureOut]:
    rows = (
        db.execute(
            select(Signature)
            .where(Signature.documentation_id == doc.id)
            .order_by(Signature.version_no, Signature.captured_at)
        )
        .scalars()
        .all()
    )
    client_ids = [s.client_id for s in rows if s.client_id]
    allowed = S.accessible_client_ids(db, user, client_ids)
    clients = (
        {c.id: c for c in db.execute(select(Client).where(Client.id.in_(allowed))).scalars()}
        if allowed
        else {}
    )
    users = _names(
        db,
        {s.signer_user_id for s in rows if s.signer_user_id} | {s.captured_by for s in rows},
        User,
        "display_name",
    )
    result = []
    for s in rows:
        if s.signer_kind == "client":
            if s.client_id not in clients:
                continue  # AUTH-010: Unterschriften nicht berechtigter Klienten nicht zeigen
            c = clients[s.client_id]
            name = f"{c.first_name} {c.last_name}"
        else:
            name = users.get(s.signer_user_id, "–")
        result.append(
            SignatureOut(
                id=s.id,
                signer_kind=s.signer_kind,
                signer_name=name,
                client_id=s.client_id,
                signer_user_id=s.signer_user_id,
                version_no=s.version_no,
                content_hash=s.content_hash,
                current=s.version_no == doc.version_no,
                captured_at=s.captured_at,
                captured_by_name=users.get(s.captured_by),
                pointer_type=s.pointer_type,
            )
        )
    return result


def _attachments(db: Session, doc: Documentation) -> list[AttachmentOut]:
    rows = db.execute(
        select(Attachment, User.display_name)
        .outerjoin(User, User.id == Attachment.uploaded_by)
        .where(Attachment.documentation_id == doc.id, Attachment.status == "active")
        .order_by(Attachment.uploaded_at)
    ).all()
    return [
        AttachmentOut(
            id=a.id,
            filename=a.filename,
            content_type=a.content_type,
            size_bytes=a.size_bytes,
            sha256=a.sha256,
            scan_status=a.scan_status,
            uploaded_at=a.uploaded_at,
            uploaded_by_name=name,
            after_final=a.after_final,
        )
        for a, name in rows
    ]


def _detail(db: Session, user: User, doc: Documentation) -> DocDetail:
    summary = _summaries(db, user, [doc])[0]
    staff_names = _names(db, {st.user_id for st in doc.involved_staff}, User, "display_name")
    versions = db.execute(
        select(DocumentationVersion, User.display_name)
        .outerjoin(User, User.id == DocumentationVersion.created_by)
        .where(DocumentationVersion.documentation_id == doc.id)
        .order_by(DocumentationVersion.version_no)
    ).all()
    addenda = db.execute(
        select(DocumentationAddendum, User.display_name)
        .outerjoin(User, User.id == DocumentationAddendum.author_id)
        .where(DocumentationAddendum.documentation_id == doc.id)
        .order_by(DocumentationAddendum.created_at)
    ).all()
    perms = S.permissions(db, user, doc)
    return DocDetail(
        **summary.model_dump(),
        content=doc.content,
        responsible=doc.responsible,
        materials=doc.materials,
        **{name: getattr(doc, name) for name in S.CARE_TEXT_FIELDS},
        involved_staff=[
            StaffRef(user_id=s.user_id, name=staff_names.get(s.user_id, "–"))
            for s in doc.involved_staff
        ],
        attachments=_attachments(db, doc),
        category_id=doc.category_id,
        group_id=doc.group_id,
        lock_version=doc.lock_version,
        versions=[
            VersionMeta(
                version_no=v.version_no,
                created_at=v.created_at,
                created_by_name=name,
                kind=v.kind,
                reason=v.reason,
                content_hash=v.content_hash,
            )
            for v, name in versions
        ],
        addenda=[
            AddendumOut(id=a.id, created_at=a.created_at, author_name=name, text=a.text)
            for a, name in addenda
        ],
        permissions=PermissionsOut(**perms.__dict__),
        signatures=_signatures(db, user, doc),
    )


def _get(db: Session, user: User, doc_id: uuid.UUID) -> Documentation:
    doc = S.get_visible(db, user, doc_id)
    if doc is None:
        raise _not_found()
    return doc


def _audit_details(doc: Documentation) -> dict[str, Any]:
    details: dict[str, Any] = {"type": doc.doc_type, "participants": len(doc.participants)}
    if (days := S.backdated_days(doc)) > 0:
        details["backdated_days"] = days  # DOK-008: Rückdatierung protokollieren
    return details


def _by_client_ref(db: Session, user: User, client_ref: uuid.UUID) -> Documentation | None:
    return db.execute(
        select(Documentation).where(
            Documentation.author_id == user.id, Documentation.client_ref == client_ref
        )
    ).scalar_one_or_none()


# --------------------------------------------------------------------------- Endpunkte


@router.get("", response_model=list[DocSummary], summary="Dokumentationen suchen/filtern (DOK-009)")
def list_docs(
    user: CurrentUser,
    db: DbSession,
    client_id: uuid.UUID | None = None,
    group_id: uuid.UUID | None = None,
    doc_type: DocTypeLit | None = None,
    status_filter: Annotated[
        Literal["draft", "final", "corrected", "finalized"] | None, Query(alias="status")
    ] = None,
    author: Annotated[str | None, Query(description="'me' oder Benutzer-ID")] = None,
    date_from: date | None = None,
    date_to: date | None = None,
    q: str | None = Query(default=None, max_length=100),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> list[DocSummary]:
    stmt = select(Documentation).where(S.visible_docs_condition(user))
    if client_id:
        stmt = stmt.where(
            exists().where(
                DocumentationParticipant.documentation_id == Documentation.id,
                DocumentationParticipant.client_id == client_id,
            )
        )
    if group_id:
        now = utcnow()
        stmt = stmt.where(
            or_(
                Documentation.group_id == group_id,
                exists().where(
                    DocumentationParticipant.documentation_id == Documentation.id,
                    ClientGroupMembership.client_id == DocumentationParticipant.client_id,
                    ClientGroupMembership.group_id == group_id,
                    ClientGroupMembership.valid_from <= now,
                    or_(
                        ClientGroupMembership.valid_until.is_(None),
                        ClientGroupMembership.valid_until > now,
                    ),
                ),
            )
        )
    if doc_type:
        stmt = stmt.where(Documentation.doc_type == doc_type)
    if status_filter == "finalized":
        stmt = stmt.where(Documentation.status.in_([DocStatus.FINAL, DocStatus.CORRECTED]))
    elif status_filter:
        stmt = stmt.where(Documentation.status == status_filter)
    if author == "me":
        stmt = stmt.where(Documentation.author_id == user.id)
    elif author:
        try:
            stmt = stmt.where(Documentation.author_id == uuid.UUID(author))
        except ValueError:
            raise HTTPException(422, detail="Ungültiger Verfasser.") from None
    if date_from:
        stmt = stmt.where(Documentation.service_date >= date_from)
    if date_to:
        stmt = stmt.where(Documentation.service_date <= date_to)
    if q and q.strip():
        term = q.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        pattern = f"%{term}%"
        stmt = stmt.where(
            or_(
                Documentation.title.ilike(pattern, escape="\\"),
                Documentation.content.ilike(pattern, escape="\\"),
            )
        )
    stmt = (
        stmt.order_by(Documentation.service_date.desc(), Documentation.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    return _summaries(db, user, list(db.execute(stmt).scalars()))


@router.post(
    "", response_model=DocDetail, status_code=201, summary="Dokumentation (Entwurf) anlegen"
)
def create_doc(body: DocCreate, user: CurrentUser, db: DbSession) -> DocDetail:
    if body.client_ref is not None and (known := _by_client_ref(db, user, body.client_ref)):
        return _detail(db, user, known)  # bereits übertragen – nichts doppelt anlegen
    fields = _fields(body, body.doc_type)
    try:
        S.validate_fields(db, user, fields, allow_quick=True)
    except S.DocError as exc:
        raise _http(exc) from None
    doc = Documentation(
        author_id=user.id,
        status=DocStatus.DRAFT,
        lock_version=1,
        version_no=0,
        client_ref=body.client_ref,
    )
    S.apply_fields(doc, fields)
    db.add(doc)
    try:
        db.flush()
    except IntegrityError:
        # Zwei Übertragungen derselben Notiz gleichzeitig: die erste gewinnt
        db.rollback()
        if body.client_ref is not None and (known := _by_client_ref(db, user, body.client_ref)):
            return _detail(db, user, known)
        raise
    details = _audit_details(doc)
    if body.client_ref is not None:
        details["offline"] = True
    audit.record(
        db,
        "doc.created",
        actor_id=user.id,
        entity="documentation",
        entity_id=doc.id,
        details=details,
    )
    db.commit()
    return _detail(db, user, doc)


@router.get("/{doc_id}", response_model=DocDetail, summary="Dokumentation anzeigen")
def get_doc(doc_id: uuid.UUID, user: CurrentUser, db: DbSession) -> DocDetail:
    return _detail(db, user, _get(db, user, doc_id))


@router.put("/{doc_id}", response_model=DocDetail, summary="Entwurf speichern")
def update_draft(doc_id: uuid.UUID, body: DocUpdate, user: CurrentUser, db: DbSession) -> DocDetail:
    doc = _get(db, user, doc_id)
    if doc.status != DocStatus.DRAFT:
        raise HTTPException(409, detail="Finalisierte Dokumentationen nur per Korrektur ändern.")
    if doc.author_id != user.id:
        raise HTTPException(403, detail="Nur der Verfasser darf den Entwurf bearbeiten.")
    fields = _fields(body, body.doc_type)
    try:
        S.check_lock(doc, body.lock_version)
        S.validate_fields(db, user, fields, allow_quick=True)
    except S.DocError as exc:
        raise _http(exc) from None
    S.apply_fields(doc, fields)
    doc.lock_version += 1
    audit.record(
        db,
        "doc.draft_saved",
        actor_id=user.id,
        entity="documentation",
        entity_id=doc.id,
        details=_audit_details(doc),
    )
    db.commit()
    return _detail(db, user, doc)


@router.post("/{doc_id}/finalize", response_model=DocDetail, summary="Abschließen (DOK-007)")
def finalize_doc(doc_id: uuid.UUID, body: LockIn, user: CurrentUser, db: DbSession) -> DocDetail:
    doc = _get(db, user, doc_id)
    if doc.status != DocStatus.DRAFT:
        raise HTTPException(409, detail="Die Dokumentation ist bereits abgeschlossen.")
    if doc.author_id != user.id:
        raise HTTPException(403, detail="Nur der Verfasser darf den Entwurf abschließen.")
    try:
        S.check_lock(doc, body.lock_version)
        # Zugriff könnte seit dem Speichern entfallen sein → erneut prüfen
        S.validate_fields(
            db,
            user,
            S.DocFields(
                doc_type=doc.doc_type,
                service_date=doc.service_date,
                participants=[S.ParticipantIn(p.client_id, p.attendance) for p in doc.participants],
                content=doc.content,
                start_time=doc.start_time,
                end_time=doc.end_time,
                category_id=doc.category_id,
                group_id=doc.group_id,
            ),
            allow_quick=True,
        )
        S.finalize(db, doc, user)
    except S.DocError as exc:
        db.rollback()
        raise _http(exc) from None
    audit.record(
        db,
        "doc.finalized",
        actor_id=user.id,
        entity="documentation",
        entity_id=doc.id,
        details=_audit_details(doc),
    )
    db.commit()
    return _detail(db, user, doc)


@router.delete("/{doc_id}", status_code=204, summary="Entwurf verwerfen")
def discard_draft(doc_id: uuid.UUID, user: CurrentUser, db: DbSession) -> None:
    doc = _get(db, user, doc_id)
    if doc.status != DocStatus.DRAFT:
        raise HTTPException(
            409, detail="Abgeschlossene Dokumentationen können nicht gelöscht werden."
        )
    if doc.author_id != user.id:
        raise HTTPException(403, detail="Nur der Verfasser darf den Entwurf verwerfen.")
    # Entwürfe sind noch keine Fachdatensätze – Datensparsamkeit: wirklich löschen (DOK-006)
    audit.record(
        db,
        "doc.draft_discarded",
        actor_id=user.id,
        entity="documentation",
        entity_id=doc.id,
        details={"type": doc.doc_type},
    )
    db.delete(doc)
    db.commit()


@router.post("/{doc_id}/corrections", response_model=DocDetail, summary="Korrektur (neue Version)")
def correct_doc(
    doc_id: uuid.UUID, body: CorrectionIn, user: CurrentUser, db: DbSession
) -> DocDetail:
    doc = _get(db, user, doc_id)
    if doc.status == DocStatus.DRAFT:
        raise HTTPException(409, detail="Entwürfe werden direkt bearbeitet.")
    perms = S.permissions(db, user, doc)
    if perms.signed:
        # DOK-006/SIG-004: unterschriebene Fassung bleibt unverändert → Nachtrag verwenden
        raise HTTPException(
            409,
            detail="Diese Fassung ist bereits unterschrieben. "
            "Änderungen sind nur noch als Nachtrag möglich.",
        )
    if not perms.can_correct:
        raise HTTPException(403, detail="Keine Berechtigung zur Korrektur dieser Dokumentation.")
    fields = _fields(body, doc.doc_type)
    try:
        S.check_lock(doc, body.lock_version)
        S.validate_fields(db, user, fields, allow_quick=False, current=doc)
        before = S.snapshot(db, doc)
        S.apply_fields(doc, fields)
        db.flush()
        S.validate_final(doc)
        if S.snapshot(db, doc) == before:
            raise S.DocError("Die Korrektur enthält keine Änderung.")
        S.start_acknowledgements(doc)
        doc.status = DocStatus.CORRECTED
        doc.lock_version += 1
        S.add_version(db, doc, user, kind="correction", reason=body.reason.strip())
    except S.DocError as exc:
        db.rollback()
        raise _http(exc) from None
    changed = sorted(k for k, v in S.snapshot(db, doc).items() if before.get(k) != v)
    audit.record(
        db,
        "doc.corrected",
        actor_id=user.id,
        entity="documentation",
        entity_id=doc.id,
        details={"version": doc.version_no, "fields": changed},
    )
    db.commit()
    return _detail(db, user, doc)


@router.post("/{doc_id}/addenda", response_model=DocDetail, status_code=201, summary="Nachtrag")
def add_addendum(
    doc_id: uuid.UUID, body: AddendumIn, user: CurrentUser, db: DbSession
) -> DocDetail:
    doc = _get(db, user, doc_id)
    if doc.status == DocStatus.DRAFT:
        raise HTTPException(
            409, detail="Nachträge sind nur zu abgeschlossenen Dokumentationen möglich."
        )
    db.add(
        DocumentationAddendum(documentation_id=doc.id, author_id=user.id, text=body.text.strip())
    )
    audit.record(
        db, "doc.addendum_added", actor_id=user.id, entity="documentation", entity_id=doc.id
    )
    db.commit()
    return _detail(db, user, doc)


@router.get(
    "/{doc_id}/versions/{version_no}",
    response_model=VersionDetail,
    summary="Frühere Version anzeigen",
)
def get_version(
    doc_id: uuid.UUID, version_no: int, user: CurrentUser, db: DbSession
) -> VersionDetail:
    doc = _get(db, user, doc_id)
    row = db.execute(
        select(DocumentationVersion, User.display_name)
        .outerjoin(User, User.id == DocumentationVersion.created_by)
        .where(
            DocumentationVersion.documentation_id == doc.id,
            DocumentationVersion.version_no == version_no,
        )
    ).first()
    if row is None:
        raise _not_found()
    version, name = row
    data = dict(version.snapshot)
    participants = data.get("participants", [])
    allowed = {
        str(c)
        for c in S.accessible_client_ids(
            db, user, [uuid.UUID(p["client_id"]) for p in participants]
        )
    }
    # AUTH-010: auch in früheren Versionen keine Namen nicht berechtigter Klienten
    data["participants"] = [p for p in participants if p["client_id"] in allowed]
    return VersionDetail(
        version_no=version.version_no,
        created_at=version.created_at,
        created_by_name=name,
        kind=version.kind,
        reason=version.reason,
        content_hash=version.content_hash,
        snapshot=data,
        hidden_participants=len(participants) - len(data["participants"]),
    )


# --------------------------------------------------------------------------- Unterschriften (P4)


class SignatureIn(BaseModel):
    signer_kind: Literal["client", "employee"]
    client_id: uuid.UUID | None = None
    pointer_type: Literal["touch", "pen", "mouse"]
    # PNG als Data-URL aus dem Signaturfeld
    image: str = Field(min_length=30, max_length=SIG.MAX_DATA_URL)


@router.post(
    "/{doc_id}/signatures",
    response_model=DocDetail,
    status_code=201,
    summary="Elektronisch erfasste Unterschrift/Quittierung (SIG-001 … SIG-005)",
)
def add_signature(
    doc_id: uuid.UUID, body: SignatureIn, user: CurrentUser, db: DbSession
) -> DocDetail:
    doc = _get(db, user, doc_id)
    if doc.status == DocStatus.DRAFT:
        raise HTTPException(409, detail="Unterschriften sind erst nach dem Abschluss möglich.")
    version = db.execute(
        select(DocumentationVersion).where(
            DocumentationVersion.documentation_id == doc.id,
            DocumentationVersion.version_no == doc.version_no,
        )
    ).scalar_one()

    participant = None
    if body.signer_kind == "client":
        participant = next((p for p in doc.participants if p.client_id == body.client_id), None)
        # Nur Teilnehmer dieser Dokumentation, auf die die erfassende Person Zugriff hat (SIG-003)
        if participant is None or not S.accessible_client_ids(db, user, [participant.client_id]):
            raise HTTPException(
                422, detail="Dieser Klient ist kein (für Sie sichtbarer) Teilnehmer."
            )
        duplicate = Signature.client_id == participant.client_id
    else:
        if body.client_id is not None:
            raise HTTPException(422, detail="Mitarbeiter unterschreiben nur für sich selbst.")
        duplicate = Signature.signer_user_id == user.id
    exists_already = db.execute(
        select(Signature.id).where(
            Signature.documentation_id == doc.id, Signature.version_no == doc.version_no, duplicate
        )
    ).first()
    if exists_already:
        raise HTTPException(409, detail="Für diese Fassung liegt bereits eine Unterschrift vor.")

    try:
        png = SIG.process(body.image)
    except SIG.SignatureImageError as exc:
        raise HTTPException(422, detail=str(exc)) from None
    name, digest = SIG.store(png)

    db.add(
        Signature(
            documentation_id=doc.id,
            version_no=version.version_no,
            content_hash=version.content_hash,
            signer_kind=body.signer_kind,
            client_id=participant.client_id if participant else None,
            signer_user_id=user.id if body.signer_kind == "employee" else None,
            captured_by=user.id,
            pointer_type=body.pointer_type,
            image_file=name,
            image_sha256=digest,
        )
    )
    if participant is not None and participant.ack_status == AckStatus.PENDING:
        participant.ack_status = AckStatus.ACKNOWLEDGED
    audit.record(
        db,
        "doc.signed",
        actor_id=user.id,
        entity="documentation",
        entity_id=doc.id,
        details={
            "kind": body.signer_kind,
            "version": version.version_no,
            "pointer": body.pointer_type,
        },
    )
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            409, detail="Für diese Fassung liegt bereits eine Unterschrift vor."
        ) from None
    return _detail(db, user, doc)


@router.get("/{doc_id}/signatures/{signature_id}/image", summary="Unterschriftsbild (geschützt)")
def signature_image(
    doc_id: uuid.UUID, signature_id: uuid.UUID, user: CurrentUser, db: DbSession
) -> FileResponse:
    doc = _get(db, user, doc_id)
    sig = db.get(Signature, signature_id)
    if sig is None or sig.documentation_id != doc.id:
        raise _not_found()
    if sig.client_id is not None and not S.accessible_client_ids(db, user, [sig.client_id]):
        raise _not_found()  # AUTH-010: Signaturen nur mit Zugriff auf den Klienten
    file_path = SIG.path(sig.image_file)
    if file_path is None:
        raise _not_found()
    return FileResponse(
        file_path,
        media_type="image/png",
        headers={
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
            "Content-Disposition": 'inline; filename="unterschrift.png"',
        },
    )


# ---------------------------------------------------------------- Anhänge (DAT-001 … DAT-003)


@router.post(
    "/{doc_id}/attachments",
    response_model=DocDetail,
    status_code=201,
    summary="Datei anhängen (PDF, DOCX, XLSX, JPG, PNG)",
)
def upload_attachment(
    doc_id: uuid.UUID,
    file: Annotated[UploadFile, File(description="Datei")],
    user: CurrentUser,
    db: DbSession,
) -> DocDetail:
    doc = _get(db, user, doc_id)
    perms = S.permissions(db, user, doc)
    if not (perms.can_edit or perms.can_addendum):
        raise HTTPException(403, detail="Keine Berechtigung, hier Dateien anzuhängen.")
    raw = read_upload(file, get_settings().attachment_max_bytes, "Die Datei")
    try:
        checked = FILES.check_upload(raw, file.filename)
    except FILES.UploadRejected as exc:
        audit.record(
            db,
            "attachment.rejected",
            actor_id=user.id,
            entity="documentation",
            entity_id=doc.id,
            details={"reason": str(exc)[:120]},
        )
        db.commit()
        raise HTTPException(422, detail=str(exc)) from None
    except FILES.ScannerUnavailable:
        # DAT-002: ohne Virenprüfung keine Annahme („fail closed“)
        raise HTTPException(
            503,
            detail="Die Virenprüfung ist derzeit nicht erreichbar. Bitte später erneut versuchen.",
        ) from None
    attachment = Attachment(
        documentation_id=doc.id,
        filename=checked.filename,
        content_type=checked.content_type,
        size_bytes=len(checked.data),
        sha256=checked.sha256,
        storage_name=FILES.store(checked.data),
        scan_status=checked.scan_status,
        uploaded_by=user.id,
        after_final=doc.status != DocStatus.DRAFT,
    )
    db.add(attachment)
    db.flush()
    audit.record(
        db,
        "attachment.uploaded",
        actor_id=user.id,
        entity="attachment",
        entity_id=attachment.id,
        details={
            "documentation": str(doc.id),
            "type": checked.content_type,
            "size": len(checked.data),
            "scan": checked.scan_status,
        },
    )
    db.commit()
    return _detail(db, user, doc)


def _get_attachment(db: Session, doc: Documentation, attachment_id: uuid.UUID) -> Attachment:
    attachment = db.get(Attachment, attachment_id)
    if attachment is None or attachment.documentation_id != doc.id or attachment.status != "active":
        raise _not_found()
    return attachment


@router.get("/{doc_id}/attachments/{attachment_id}", summary="Anhang herunterladen")
def download_attachment(
    doc_id: uuid.UUID, attachment_id: uuid.UUID, user: CurrentUser, db: DbSession
) -> FileResponse:
    doc = _get(db, user, doc_id)  # AUTH-010 / AT-13: gleiche Prüfung wie die Dokumentation
    attachment = _get_attachment(db, doc, attachment_id)
    file_path = FILES.path(attachment.storage_name)
    if file_path is None:
        raise _not_found()
    audit.record(
        db, "attachment.downloaded", actor_id=user.id, entity="attachment", entity_id=attachment.id
    )
    db.commit()
    return FileResponse(
        file_path,
        media_type=attachment.content_type,
        filename=attachment.filename,  # Content-Disposition: attachment (RFC 5987)
        headers={
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "sandbox; default-src 'none'",
        },
    )


@router.delete(
    "/{doc_id}/attachments/{attachment_id}",
    response_model=DocDetail,
    summary="Anhang entfernen (nur im Entwurf)",
)
def remove_attachment(
    doc_id: uuid.UUID, attachment_id: uuid.UUID, user: CurrentUser, db: DbSession
) -> DocDetail:
    doc = _get(db, user, doc_id)
    if doc.status != DocStatus.DRAFT or doc.author_id != user.id:
        raise HTTPException(409, detail="Anhänge abgeschlossener Dokumentationen bleiben erhalten.")
    attachment = _get_attachment(db, doc, attachment_id)
    attachment.status, attachment.removed_at, attachment.removed_by = "removed", utcnow(), user.id
    FILES.delete(attachment.storage_name)  # Datei löschen, Metadaten bleiben (DAT-003)
    audit.record(
        db, "attachment.removed", actor_id=user.id, entity="attachment", entity_id=attachment.id
    )
    db.commit()
    return _detail(db, user, doc)


# --------------------------------------------------------------------------- PDF (DAT-004, AT-14)


@router.get("/{doc_id}/pdf", summary="PDF-Bericht herunterladen")
def export_pdf(doc_id: uuid.UUID, user: CurrentUser, db: DbSession) -> Response:
    doc = _get(db, user, doc_id)
    detail = _detail(db, user, doc)
    signature_files = {
        str(s.id): SIG.path(s.image_file)
        for s in db.execute(select(Signature).where(Signature.documentation_id == doc.id)).scalars()
    }
    logo = ORG.logo_path()
    context = PDF.ReportContext(
        org_name=ORG.get(db, ORG.ORG_NAME),
        org_logo=logo if ORG.get(db, ORG.ORG_LOGO) and logo.is_file() else None,
        generated_by=user.display_name,
        generated_at=utcnow(),
        signature_images={k: v for k, v in signature_files.items() if v is not None},
    )
    content = PDF.render(detail, context)
    audit.record(
        db,
        "doc.exported_pdf",
        actor_id=user.id,
        entity="documentation",
        entity_id=doc.id,
        details={"version": doc.version_no, "status": doc.status},
    )
    db.commit()
    stamp = detail.service_date.strftime("%Y-%m-%d")
    filename = f"dokumentation_{stamp}_{str(doc.id)[:8]}.pdf"
    return Response(
        content=content,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "private, no-store",
        },
    )
