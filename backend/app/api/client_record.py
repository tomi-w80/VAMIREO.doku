"""Klientenakte: Dokumente, wichtige Hinweise, Einwilligungen (KL-003, KL-005, DAT-001 … 003).

Rechte (Entscheidung Projektleitung, 10.11.2026, offene Frage Nr. 23):
- Lesen: alle mit Zugriff auf den Klienten (Organisationsadministration: alle Klienten).
- Dokumente hochladen/bearbeiten, Hinweise pflegen: Betreuungskräfte und Leitung mit Zugriff.
- Dokumente archivieren/wiederherstellen, Einwilligungen erfassen/widerrufen: nur Leitung und
  Organisationsadministration.
Nichts wird gelöscht: Dokumente und Hinweise werden archiviert, Einwilligungen widerrufen.
"""

import uuid
from datetime import date, datetime, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import audit
from app.access import client_for_record
from app.api.admin_clients import read_upload
from app.auth.deps import CurrentUser, DbSession
from app.core.config import get_settings
from app.documentation.service import berlin_today
from app.files import attachments as FILES
from app.models import (
    Client,
    ClientConsent,
    ClientDocType,
    ClientDocument,
    ClientNote,
    ClientPhonePurpose,
    ConsentPurpose,
    PhonePurpose,
    User,
    utcnow,
)
from app.permissions import Perm, check

router = APIRouter(tags=["Klientenakte"])

REVIEW_WINDOW_DAYS = 14


def _not_found() -> HTTPException:
    return HTTPException(404, detail="Nicht gefunden.")


def _client(db: Session, user: User, client_id: uuid.UUID) -> Client:
    client = client_for_record(db, user, client_id)
    if client is None:
        raise _not_found()
    return client


def _names(db: Session, ids: set) -> dict:
    ids = {i for i in ids if i}
    if not ids:
        return {}
    return dict(db.execute(select(User.id, User.display_name).where(User.id.in_(ids))).all())


# =========================================================================== Kataloge


class CatalogItem(BaseModel):
    id: uuid.UUID
    name: str
    is_active: bool
    key: str | None = None
    usage: int = 0


class CatalogIn(BaseModel):
    name: str = Field(min_length=1, max_length=150)


def _catalog_routes(
    model, path: str, usage_model, usage_fk: str, label: str, permission: str
) -> None:
    Manager = Perm(permission)  # noqa: N806
    """Gleiches Muster für Dokumentarten und Einwilligungszwecke."""

    def out(db: Session, item) -> CatalogItem:
        usage = db.execute(
            select(func.count())
            .select_from(usage_model)
            .where(getattr(usage_model, usage_fk) == item.id)
        ).scalar_one()
        return CatalogItem(
            id=item.id,
            name=item.name,
            is_active=item.is_active,
            key=getattr(item, "key", None),
            usage=usage,
        )

    def active(_: CurrentUser, db: DbSession) -> list[CatalogItem]:
        rows = db.execute(select(model).where(model.is_active.is_(True)).order_by(model.name))
        return [
            CatalogItem(id=r.id, name=r.name, is_active=True, key=getattr(r, "key", None))
            for r in rows.scalars()
        ]

    def all_items(_: Manager, db: DbSession) -> list[CatalogItem]:
        return [out(db, r) for r in db.execute(select(model).order_by(model.name)).scalars()]

    def create(body: CatalogIn, actor: Manager, db: DbSession) -> CatalogItem:
        item = model(name=body.name.strip())
        db.add(item)
        try:
            db.flush()
        except IntegrityError:
            db.rollback()
            raise HTTPException(409, detail=f"{label} gibt es bereits.") from None
        audit.record(db, f"{path}.created", actor_id=actor.id, entity=path, entity_id=item.id)
        db.commit()
        return out(db, item)

    def rename(item_id: uuid.UUID, body: CatalogIn, actor: Manager, db: DbSession) -> CatalogItem:
        item = db.get(model, item_id)
        if item is None:
            raise _not_found()
        item.name = body.name.strip()
        try:
            db.flush()
        except IntegrityError:
            db.rollback()
            raise HTTPException(409, detail=f"{label} gibt es bereits.") from None
        audit.record(db, f"{path}.renamed", actor_id=actor.id, entity=path, entity_id=item.id)
        db.commit()
        return out(db, item)

    def toggle(
        item_id: uuid.UUID,
        action: Literal["activate", "deactivate"],
        actor: Manager,
        db: DbSession,
    ) -> CatalogItem:
        item = db.get(model, item_id)
        if item is None:
            raise _not_found()
        if getattr(item, "key", None) and action == "deactivate":
            raise HTTPException(409, detail="Dieser Eintrag wird von der Software benötigt.")
        item.is_active = action == "activate"
        audit.record(db, f"{path}.{action}d", actor_id=actor.id, entity=path, entity_id=item.id)
        db.commit()
        return out(db, item)

    tag = ["Verwaltung"]
    router.add_api_route(
        f"/{path}",
        active,
        methods=["GET"],
        response_model=list[CatalogItem],
        name=f"{path}_active",
        summary=f"Aktive Einträge: {label}",
    )
    router.add_api_route(
        f"/admin/{path}",
        all_items,
        methods=["GET"],
        response_model=list[CatalogItem],
        name=f"{path}_all",
        tags=tag,
    )
    router.add_api_route(
        f"/admin/{path}",
        create,
        methods=["POST"],
        status_code=201,
        response_model=CatalogItem,
        name=f"{path}_create",
        tags=tag,
    )
    router.add_api_route(
        f"/admin/{path}/{{item_id}}",
        rename,
        methods=["PATCH"],
        response_model=CatalogItem,
        name=f"{path}_rename",
        tags=tag,
    )
    router.add_api_route(
        f"/admin/{path}/{{item_id}}/{{action}}",
        toggle,
        methods=["POST"],
        response_model=CatalogItem,
        name=f"{path}_toggle",
        tags=tag,
    )


_catalog_routes(
    ClientDocType,
    "client-doc-types",
    ClientDocument,
    "doc_type_id",
    "Diese Dokumentart",
    "client_doc_types.manage",
)
_catalog_routes(
    ConsentPurpose,
    "consent-purposes",
    ClientConsent,
    "purpose_id",
    "Diesen Einwilligungszweck",
    "consent_purposes.manage",
)
_catalog_routes(
    PhonePurpose,
    "phone-purposes",
    ClientPhonePurpose,
    "purpose_id",
    "Diesen Rufnummernzweck",
    "phone_purposes.manage",
)


# =========================================================================== Dokumente


class DocumentOut(BaseModel):
    id: uuid.UUID
    doc_type: CatalogItem
    title: str
    description: str | None
    document_date: date | None
    valid_until: date | None
    review_on: date | None
    filename: str
    content_type: str
    size_bytes: int
    sha256: str
    scan_status: str
    uploaded_at: datetime
    uploaded_by_name: str | None
    status: str
    archived_at: datetime | None
    archive_reason: str | None
    # Hinweise für die Oberfläche
    expired: bool
    review_due: bool


class DocumentPatch(BaseModel):
    doc_type_id: uuid.UUID | None = None
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=1000)
    document_date: date | None = None
    valid_until: date | None = None
    review_on: date | None = None


class ArchiveIn(BaseModel):
    reason: str = Field(min_length=3, max_length=500)


def _doc_out(doc: ClientDocument, names: dict, today: date) -> DocumentOut:
    return DocumentOut(
        id=doc.id,
        doc_type=CatalogItem(
            id=doc.doc_type.id, name=doc.doc_type.name, is_active=doc.doc_type.is_active
        ),
        title=doc.title,
        description=doc.description,
        document_date=doc.document_date,
        valid_until=doc.valid_until,
        review_on=doc.review_on,
        filename=doc.filename,
        content_type=doc.content_type,
        size_bytes=doc.size_bytes,
        sha256=doc.sha256,
        scan_status=doc.scan_status,
        uploaded_at=doc.uploaded_at,
        uploaded_by_name=names.get(doc.uploaded_by),
        status=doc.status,
        archived_at=doc.archived_at,
        archive_reason=doc.archive_reason,
        expired=bool(doc.valid_until and doc.valid_until < today),
        review_due=bool(doc.review_on and doc.review_on <= today + timedelta(REVIEW_WINDOW_DAYS)),
    )


def _active_type(db: Session, type_id: uuid.UUID, current: uuid.UUID | None = None):
    doc_type = db.get(ClientDocType, type_id)
    if doc_type is None or (not doc_type.is_active and type_id != current):
        raise HTTPException(422, detail="Die gewählte Dokumentart ist nicht verfügbar.")
    return doc_type


@router.get(
    "/clients/{client_id}/documents",
    response_model=list[DocumentOut],
    summary="Dokumente der Klientenakte",
)
def list_documents(
    client_id: uuid.UUID, user: CurrentUser, db: DbSession, include_archived: bool = False
) -> list[DocumentOut]:
    client = _client(db, user, client_id)
    stmt = select(ClientDocument).where(ClientDocument.client_id == client.id)
    if not include_archived:
        stmt = stmt.where(ClientDocument.status == "active")
    docs = db.execute(stmt.order_by(ClientDocument.uploaded_at.desc())).scalars().all()
    names = _names(db, {d.uploaded_by for d in docs})
    today = berlin_today()
    return [_doc_out(d, names, today) for d in docs]


@router.post(
    "/clients/{client_id}/documents",
    response_model=DocumentOut,
    status_code=201,
    summary="Dokument hochladen",
)
def upload_document(
    client_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
    file: Annotated[UploadFile, File()],
    doc_type_id: Annotated[uuid.UUID, Form()],
    title: Annotated[str, Form(min_length=1, max_length=200)],
    description: Annotated[str | None, Form(max_length=1000)] = None,
    document_date: Annotated[date | None, Form()] = None,
    valid_until: Annotated[date | None, Form()] = None,
    review_on: Annotated[date | None, Form()] = None,
) -> DocumentOut:
    check(db, user, "record.documents.edit", "Dokumente hochladen")
    client = _client(db, user, client_id)
    _active_type(db, doc_type_id)
    raw = read_upload(file, get_settings().attachment_max_bytes, "Die Datei")
    try:
        checked = FILES.check_upload(raw, file.filename)
    except FILES.UploadRejected as exc:
        audit.record(
            db,
            "client_document.rejected",
            actor_id=user.id,
            entity="client",
            entity_id=client.id,
            details={"reason": str(exc)[:120]},
        )
        db.commit()
        raise HTTPException(422, detail=str(exc)) from None
    except FILES.ScannerUnavailable:
        raise HTTPException(
            503,
            detail="Die Virenprüfung ist derzeit nicht erreichbar. Bitte später erneut versuchen.",
        ) from None
    doc = ClientDocument(
        client_id=client.id,
        doc_type_id=doc_type_id,
        title=title.strip(),
        description=(description or "").strip() or None,
        document_date=document_date,
        valid_until=valid_until,
        review_on=review_on,
        filename=checked.filename,
        content_type=checked.content_type,
        size_bytes=len(checked.data),
        sha256=checked.sha256,
        storage_name=FILES.store(checked.data),
        scan_status=checked.scan_status,
        uploaded_by=user.id,
    )
    db.add(doc)
    db.flush()
    audit.record(
        db,
        "client_document.uploaded",
        actor_id=user.id,
        entity="client",
        entity_id=client.id,
        details={
            "document": str(doc.id),
            "type": checked.content_type,
            "scan": checked.scan_status,
        },
    )
    db.commit()
    db.refresh(doc)
    return _doc_out(doc, _names(db, {user.id}), berlin_today())


def _get_doc(db: Session, client: Client, doc_id: uuid.UUID) -> ClientDocument:
    doc = db.get(ClientDocument, doc_id)
    if doc is None or doc.client_id != client.id:
        raise _not_found()
    return doc


@router.patch(
    "/clients/{client_id}/documents/{doc_id}",
    response_model=DocumentOut,
    summary="Angaben zum Dokument ändern",
)
def update_document(
    client_id: uuid.UUID,
    doc_id: uuid.UUID,
    body: DocumentPatch,
    user: CurrentUser,
    db: DbSession,
) -> DocumentOut:
    check(db, user, "record.documents.edit", "Dokumente bearbeiten")
    client = _client(db, user, client_id)
    doc = _get_doc(db, client, doc_id)
    if doc.status != "active":
        raise HTTPException(409, detail="Archivierte Dokumente können nicht geändert werden.")
    sent = body.model_dump(exclude_unset=True)
    if sent.get("doc_type_id"):
        _active_type(db, sent["doc_type_id"], doc.doc_type_id)
    for key, value in sent.items():
        if key == "title" and value is None:
            continue
        setattr(doc, key, value.strip() if isinstance(value, str) else value)
    audit.record(
        db,
        "client_document.updated",
        actor_id=user.id,
        entity="client",
        entity_id=client.id,
        details={"document": str(doc.id), "fields": sorted(sent)},
    )
    db.commit()
    db.refresh(doc)
    return _doc_out(doc, _names(db, {doc.uploaded_by}), berlin_today())


@router.post(
    "/clients/{client_id}/documents/{doc_id}/archive",
    response_model=DocumentOut,
    summary="Dokument archivieren (Leitung)",
)
def archive_document(
    client_id: uuid.UUID, doc_id: uuid.UUID, body: ArchiveIn, user: CurrentUser, db: DbSession
) -> DocumentOut:
    check(db, user, "record.documents.archive", "Dokumente archivieren")
    client = _client(db, user, client_id)
    doc = _get_doc(db, client, doc_id)
    doc.status, doc.archived_at, doc.archived_by = "archived", utcnow(), user.id
    doc.archive_reason = body.reason.strip()
    audit.record(
        db,
        "client_document.archived",
        actor_id=user.id,
        entity="client",
        entity_id=client.id,
        details={"document": str(doc.id)},
    )
    db.commit()
    db.refresh(doc)
    return _doc_out(doc, _names(db, {doc.uploaded_by}), berlin_today())


@router.post(
    "/clients/{client_id}/documents/{doc_id}/restore",
    response_model=DocumentOut,
    summary="Archiviertes Dokument wiederherstellen (Leitung)",
)
def restore_document(
    client_id: uuid.UUID, doc_id: uuid.UUID, user: CurrentUser, db: DbSession
) -> DocumentOut:
    check(db, user, "record.documents.archive", "Dokumente wiederherstellen")
    client = _client(db, user, client_id)
    doc = _get_doc(db, client, doc_id)
    doc.status, doc.archived_at, doc.archived_by, doc.archive_reason = "active", None, None, None
    audit.record(
        db,
        "client_document.restored",
        actor_id=user.id,
        entity="client",
        entity_id=client.id,
        details={"document": str(doc.id)},
    )
    db.commit()
    db.refresh(doc)
    return _doc_out(doc, _names(db, {doc.uploaded_by}), berlin_today())


@router.get("/clients/{client_id}/documents/{doc_id}/file", summary="Dokument herunterladen")
def download_document(
    client_id: uuid.UUID, doc_id: uuid.UUID, user: CurrentUser, db: DbSession
) -> FileResponse:
    client = _client(db, user, client_id)
    doc = _get_doc(db, client, doc_id)
    path = FILES.path(doc.storage_name)
    if path is None:
        raise _not_found()
    audit.record(
        db,
        "client_document.downloaded",
        actor_id=user.id,
        entity="client",
        entity_id=client.id,
        details={"document": str(doc.id)},
    )
    db.commit()
    return FileResponse(
        path,
        media_type=doc.content_type,
        filename=doc.filename,
        headers={
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "sandbox; default-src 'none'",
        },
    )


# =========================================================================== Hinweise


class NoteOut(BaseModel):
    id: uuid.UUID
    text: str
    valid_until: date | None
    created_at: datetime
    created_by_name: str | None
    updated_at: datetime
    status: str
    expired: bool


class NoteIn(BaseModel):
    text: str = Field(min_length=1, max_length=500)
    valid_until: date | None = None


def _note_out(note: ClientNote, names: dict, today: date) -> NoteOut:
    return NoteOut(
        id=note.id,
        text=note.text,
        valid_until=note.valid_until,
        created_at=note.created_at,
        created_by_name=names.get(note.created_by),
        updated_at=note.updated_at,
        status=note.status,
        expired=bool(note.valid_until and note.valid_until < today),
    )


@router.get("/clients/{client_id}/notes", response_model=list[NoteOut], summary="Wichtige Hinweise")
def list_notes(
    client_id: uuid.UUID, user: CurrentUser, db: DbSession, include_inactive: bool = False
) -> list[NoteOut]:
    client = _client(db, user, client_id)
    today = berlin_today()
    notes = (
        db.execute(
            select(ClientNote)
            .where(ClientNote.client_id == client.id)
            .order_by(ClientNote.created_at.desc())
        )
        .scalars()
        .all()
    )
    if not include_inactive:
        notes = [
            n
            for n in notes
            if n.status == "active" and not (n.valid_until and n.valid_until < today)
        ]
    names = _names(db, {n.created_by for n in notes})
    return [_note_out(n, names, today) for n in notes]


@router.post(
    "/clients/{client_id}/notes", response_model=NoteOut, status_code=201, summary="Hinweis anlegen"
)
def create_note(client_id: uuid.UUID, body: NoteIn, user: CurrentUser, db: DbSession) -> NoteOut:
    check(db, user, "record.notes.edit", "Hinweise pflegen")
    client = _client(db, user, client_id)
    note = ClientNote(
        client_id=client.id,
        text=body.text.strip(),
        valid_until=body.valid_until,
        created_by=user.id,
        updated_by=user.id,
    )
    db.add(note)
    db.flush()
    audit.record(
        db,
        "client_note.created",
        actor_id=user.id,
        entity="client",
        entity_id=client.id,
        details={"note": str(note.id)},
    )
    db.commit()
    db.refresh(note)
    return _note_out(note, _names(db, {user.id}), berlin_today())


def _get_note(db: Session, client: Client, note_id: uuid.UUID) -> ClientNote:
    note = db.get(ClientNote, note_id)
    if note is None or note.client_id != client.id:
        raise _not_found()
    return note


@router.put(
    "/clients/{client_id}/notes/{note_id}", response_model=NoteOut, summary="Hinweis ändern"
)
def update_note(
    client_id: uuid.UUID, note_id: uuid.UUID, body: NoteIn, user: CurrentUser, db: DbSession
) -> NoteOut:
    check(db, user, "record.notes.edit", "Hinweise pflegen")
    client = _client(db, user, client_id)
    note = _get_note(db, client, note_id)
    if note.status != "active":
        raise HTTPException(409, detail="Archivierte Hinweise können nicht geändert werden.")
    note.text, note.valid_until, note.updated_by = body.text.strip(), body.valid_until, user.id
    audit.record(
        db,
        "client_note.updated",
        actor_id=user.id,
        entity="client",
        entity_id=client.id,
        details={"note": str(note.id)},
    )
    db.commit()
    db.refresh(note)
    return _note_out(note, _names(db, {note.created_by}), berlin_today())


@router.post(
    "/clients/{client_id}/notes/{note_id}/archive",
    response_model=NoteOut,
    summary="Hinweis archivieren",
)
def archive_note(
    client_id: uuid.UUID, note_id: uuid.UUID, user: CurrentUser, db: DbSession
) -> NoteOut:
    check(db, user, "record.notes.edit", "Hinweise pflegen")
    client = _client(db, user, client_id)
    note = _get_note(db, client, note_id)
    note.status, note.archived_at, note.archived_by = "archived", utcnow(), user.id
    audit.record(
        db,
        "client_note.archived",
        actor_id=user.id,
        entity="client",
        entity_id=client.id,
        details={"note": str(note.id)},
    )
    db.commit()
    db.refresh(note)
    return _note_out(note, _names(db, {note.created_by}), berlin_today())


# =========================================================================== Einwilligungen

ConsentState = Literal["granted", "refused", "revoked", "expired", "missing"]


class ConsentOut(BaseModel):
    id: uuid.UUID
    purpose: CatalogItem
    decision: str
    state: ConsentState
    declared_on: date
    given_by: str
    valid_until: date | None
    note: str | None
    document_id: uuid.UUID | None
    created_at: datetime
    created_by_name: str | None
    revoked_on: date | None
    revoke_note: str | None


class ConsentSummary(BaseModel):
    purpose: CatalogItem
    state: ConsentState
    current: ConsentOut | None


class ConsentOverview(BaseModel):
    summary: list[ConsentSummary]
    history: list[ConsentOut]


class ConsentIn(BaseModel):
    purpose_id: uuid.UUID
    decision: Literal["granted", "refused"]
    declared_on: date
    given_by: str = Field(min_length=1, max_length=200)
    valid_until: date | None = None
    note: str | None = Field(default=None, max_length=500)
    document_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def _period(self) -> "ConsentIn":
        if self.valid_until and self.valid_until < self.declared_on:
            raise ValueError("„Gültig bis“ darf nicht vor dem Datum der Erklärung liegen.")
        return self


class RevokeIn(BaseModel):
    revoked_on: date
    note: str | None = Field(default=None, max_length=500)


def consent_state(consent: ClientConsent, today: date) -> ConsentState:
    if consent.revoked_on and consent.revoked_on <= today:
        return "revoked"
    if consent.valid_until and consent.valid_until < today:
        return "expired"
    return consent.decision  # type: ignore[return-value]


def _current(consents: list[ClientConsent], today: date) -> ClientConsent | None:
    """Maßgeblich ist die zuletzt abgegebene, bereits wirksame Erklärung."""
    effective = [c for c in consents if c.declared_on <= today]
    return max(effective, key=lambda c: (c.declared_on, c.created_at), default=None)


def has_consent(db: Session, client_id: uuid.UUID, key: str) -> bool:
    """True, wenn für den Zweck mit `key` aktuell eine erteilte Einwilligung vorliegt."""
    consents = (
        db.execute(
            select(ClientConsent)
            .join(ConsentPurpose)
            .where(ClientConsent.client_id == client_id, ConsentPurpose.key == key)
        )
        .scalars()
        .all()
    )
    current = _current(consents, berlin_today())
    return current is not None and consent_state(current, berlin_today()) == "granted"


def _consent_out(c: ClientConsent, names: dict, today: date) -> ConsentOut:
    return ConsentOut(
        id=c.id,
        purpose=CatalogItem(
            id=c.purpose.id, name=c.purpose.name, is_active=c.purpose.is_active, key=c.purpose.key
        ),
        decision=c.decision,
        state=consent_state(c, today),
        declared_on=c.declared_on,
        given_by=c.given_by,
        valid_until=c.valid_until,
        note=c.note,
        document_id=c.document_id,
        created_at=c.created_at,
        created_by_name=names.get(c.created_by),
        revoked_on=c.revoked_on,
        revoke_note=c.revoke_note,
    )


@router.get(
    "/clients/{client_id}/consents",
    response_model=ConsentOverview,
    summary="Einwilligungen (Übersicht und Verlauf)",
)
def consents(client_id: uuid.UUID, user: CurrentUser, db: DbSession) -> ConsentOverview:
    client = _client(db, user, client_id)
    today = berlin_today()
    rows = (
        db.execute(
            select(ClientConsent)
            .where(ClientConsent.client_id == client.id)
            .order_by(ClientConsent.declared_on.desc(), ClientConsent.created_at.desc())
        )
        .scalars()
        .all()
    )
    names = _names(db, {c.created_by for c in rows})
    history = [_consent_out(c, names, today) for c in rows]
    by_id = {h.id: h for h in history}
    purposes = db.execute(select(ConsentPurpose).order_by(ConsentPurpose.name)).scalars().all()
    summary = []
    for purpose in purposes:
        current = _current([c for c in rows if c.purpose_id == purpose.id], today)
        if not purpose.is_active and current is None:
            continue
        summary.append(
            ConsentSummary(
                purpose=CatalogItem(
                    id=purpose.id, name=purpose.name, is_active=purpose.is_active, key=purpose.key
                ),
                state=consent_state(current, today) if current else "missing",
                current=by_id.get(current.id) if current else None,
            )
        )
    return ConsentOverview(summary=summary, history=history)


@router.post(
    "/clients/{client_id}/consents",
    response_model=ConsentOverview,
    status_code=201,
    summary="Einwilligung erfassen (alle mit Zugriff auf den Klienten)",
)
def add_consent(
    client_id: uuid.UUID, body: ConsentIn, user: CurrentUser, db: DbSession
) -> ConsentOverview:
    check(db, user, "record.consents.edit", "Einwilligungen erfassen")
    client = _client(db, user, client_id)
    purpose = db.get(ConsentPurpose, body.purpose_id)
    if purpose is None or not purpose.is_active:
        raise HTTPException(422, detail="Der Einwilligungszweck ist nicht verfügbar.")
    if body.declared_on > berlin_today():
        raise HTTPException(422, detail="Das Datum der Erklärung darf nicht in der Zukunft liegen.")
    if body.document_id:
        doc = db.get(ClientDocument, body.document_id)
        if doc is None or doc.client_id != client.id:
            raise HTTPException(
                422, detail="Das verknüpfte Dokument gehört nicht zu diesem Klienten."
            )
    db.add(
        ClientConsent(
            client_id=client.id,
            purpose_id=purpose.id,
            decision=body.decision,
            declared_on=body.declared_on,
            given_by=body.given_by.strip(),
            valid_until=body.valid_until,
            note=(body.note or "").strip() or None,
            document_id=body.document_id,
            created_by=user.id,
        )
    )
    audit.record(
        db,
        "client_consent.recorded",
        actor_id=user.id,
        entity="client",
        entity_id=client.id,
        details={"purpose": purpose.key or str(purpose.id), "decision": body.decision},
    )
    db.commit()
    return consents(client_id, user, db)


@router.post(
    "/clients/{client_id}/consents/{consent_id}/revoke",
    response_model=ConsentOverview,
    summary="Einwilligung widerrufen (alle mit Zugriff auf den Klienten)",
)
def revoke_consent(
    client_id: uuid.UUID,
    consent_id: uuid.UUID,
    body: RevokeIn,
    user: CurrentUser,
    db: DbSession,
) -> ConsentOverview:
    check(db, user, "record.consents.edit", "Widerruf erfassen")
    client = _client(db, user, client_id)
    consent = db.get(ClientConsent, consent_id)
    if consent is None or consent.client_id != client.id:
        raise _not_found()
    if consent.revoked_on:
        raise HTTPException(409, detail="Der Widerruf ist bereits erfasst.")
    if consent.decision != "granted":
        raise HTTPException(409, detail="Nur erteilte Einwilligungen können widerrufen werden.")
    if body.revoked_on < consent.declared_on:
        raise HTTPException(422, detail="Der Widerruf darf nicht vor der Erklärung liegen.")
    consent.revoked_on, consent.revoked_by = body.revoked_on, user.id
    consent.revoke_note = (body.note or "").strip() or None
    audit.record(
        db,
        "client_consent.revoked",
        actor_id=user.id,
        entity="client",
        entity_id=client.id,
        details={"consent": str(consent.id)},
    )
    db.commit()
    return consents(client_id, user, db)
