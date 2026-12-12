"""Klientenverwaltung für die Organisationsadministration (KL-001 … KL-004, CSV-009, DAT-005).

Hinweis: Die Organisationsadministration verwaltet Stammdaten aller Fachbereiche
(Entscheidung offene Frage Nr. 10). Dokumentationsinhalte sieht sie dadurch NICHT.
"""

import csv
import io
import uuid
from datetime import date, datetime
from typing import Annotated, Any

from fastapi import APIRouter, File, HTTPException, Query, Response, UploadFile, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError

from app import audit
from app.auth.deps import DbSession
from app.core.config import get_settings
from app.models import (
    CareGroup,
    Client,
    ClientAssignment,
    ClientGroupMembership,
    ClientHistory,
    User,
    utcnow,
)
from app.permissions import Perm
from app.stammdaten import fields as F
from app.stammdaten import photos
from app.stammdaten.csv_parser import CUSTOMER_NUMBER_RE

ClientsManage = Perm("clients.manage")
ClientsCsv = Perm("clients.csv")
# Klientenliste brauchen auch „Gruppen & Zuordnungen“ (beide Rechte nur Org.-Administration)
ClientsList = Perm("clients.manage", "groups.manage")

router = APIRouter(prefix="/admin/clients", tags=["Verwaltung – Klienten"])

CUSTOMER_NUMBER_PATTERN = CUSTOMER_NUMBER_RE.pattern


def _not_found() -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, detail="Nicht gefunden.")


def _conflict(msg: str) -> HTTPException:
    return HTTPException(status.HTTP_409_CONFLICT, detail=msg)


def _get(db: DbSession, client_id: uuid.UUID) -> Client:
    client = db.get(Client, client_id)
    if client is None:
        raise _not_found()
    return client


def _clean_text(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip()
    if value.startswith(("=", "+", "@")):
        raise ValueError("Darf nicht mit = + oder @ beginnen.")
    return value or None


# --------------------------------------------------------------------------- Schemas


class ClientIn(BaseModel):
    # Kundennummer bleibt Text – führende Nullen bleiben erhalten (CSV-002)
    customer_number: str = Field(min_length=1, max_length=50, pattern=CUSTOMER_NUMBER_PATTERN)
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    birth_date: date | None = None
    birth_place: str | None = Field(default=None, max_length=100)
    entry_date: date | None = None
    department: str | None = Field(default=None, max_length=100)
    salutation: str | None = Field(default=None, max_length=30)
    street: str | None = Field(default=None, max_length=100)
    house_number: str | None = Field(default=None, max_length=20)
    postal_code: str | None = Field(default=None, max_length=10)
    city: str | None = Field(default=None, max_length=100)
    district: str | None = Field(default=None, max_length=100)
    contract_start: date | None = None
    personnel_number: str | None = Field(default=None, max_length=50)

    _clean = field_validator(
        "first_name",
        "last_name",
        "birth_place",
        "department",
        "salutation",
        "street",
        "house_number",
        "postal_code",
        "city",
        "district",
        "personnel_number",
    )(_clean_text)


class ClientPatch(BaseModel):
    """Nur übermittelte Felder werden geändert. `version` verhindert stilles Überschreiben."""

    version: int
    first_name: str | None = Field(default=None, min_length=1, max_length=100)
    last_name: str | None = Field(default=None, min_length=1, max_length=100)
    birth_date: date | None = None
    birth_place: str | None = Field(default=None, max_length=100)
    entry_date: date | None = None
    department: str | None = Field(default=None, max_length=100)
    salutation: str | None = Field(default=None, max_length=30)
    street: str | None = Field(default=None, max_length=100)
    house_number: str | None = Field(default=None, max_length=20)
    postal_code: str | None = Field(default=None, max_length=10)
    city: str | None = Field(default=None, max_length=100)
    district: str | None = Field(default=None, max_length=100)
    contract_start: date | None = None
    personnel_number: str | None = Field(default=None, max_length=50)

    _clean = field_validator(
        "first_name",
        "last_name",
        "birth_place",
        "department",
        "salutation",
        "street",
        "house_number",
        "postal_code",
        "city",
        "district",
        "personnel_number",
    )(_clean_text)


class CustomerNumberCorrection(BaseModel):
    customer_number: str = Field(min_length=1, max_length=50, pattern=CUSTOMER_NUMBER_PATTERN)
    reason: str = Field(min_length=10, max_length=500)


class ArchiveIn(BaseModel):
    reason: str | None = Field(default=None, max_length=500)


class AdminClientOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    customer_number: str
    first_name: str
    last_name: str
    birth_date: date | None
    department: str | None
    is_active: bool
    has_photo: bool = False
    version: int

    @classmethod
    def of(cls, client: Client) -> "AdminClientOut":
        out = cls.model_validate(client)
        out.has_photo = client.photo_file is not None
        return out


class GroupLink(BaseModel):
    membership_id: uuid.UUID
    group_id: uuid.UUID
    name: str
    valid_from: datetime
    valid_until: datetime | None


class StaffLink(BaseModel):
    assignment_id: uuid.UUID
    user_id: uuid.UUID
    display_name: str


class AdminClientDetail(AdminClientOut):
    birth_place: str | None
    entry_date: date | None
    salutation: str | None
    street: str | None
    house_number: str | None
    postal_code: str | None
    city: str | None
    district: str | None
    contract_start: date | None
    personnel_number: str | None
    archived_at: datetime | None
    created_at: datetime
    updated_at: datetime
    groups: list[GroupLink] = []
    staff: list[StaffLink] = []


class HistoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    changed_at: datetime
    changed_by_name: str | None = None
    source: str
    reason: str | None
    import_job_id: uuid.UUID | None
    changes: dict[str, Any]


def _detail(db: DbSession, client: Client) -> AdminClientDetail:
    now = utcnow()
    out = AdminClientDetail.model_validate(client)
    out.has_photo = client.photo_file is not None
    memberships = db.execute(
        select(ClientGroupMembership, CareGroup)
        .join(CareGroup, CareGroup.id == ClientGroupMembership.group_id)
        .where(
            ClientGroupMembership.client_id == client.id,
            or_(
                ClientGroupMembership.valid_until.is_(None), ClientGroupMembership.valid_until > now
            ),
        )
        .order_by(CareGroup.name)
    ).all()
    out.groups = [
        GroupLink(
            membership_id=m.id,
            group_id=g.id,
            name=g.name,
            valid_from=m.valid_from,
            valid_until=m.valid_until,
        )
        for m, g in memberships
    ]
    assignments = db.execute(
        select(ClientAssignment, User)
        .join(User, User.id == ClientAssignment.user_id)
        .where(
            ClientAssignment.client_id == client.id,
            or_(ClientAssignment.valid_until.is_(None), ClientAssignment.valid_until > now),
        )
        .order_by(User.display_name)
    ).all()
    out.staff = [
        StaffLink(assignment_id=a.id, user_id=u.id, display_name=u.display_name)
        for a, u in assignments
    ]
    return out


# --------------------------------------------------------------------------- Liste / Export


@router.get("", response_model=list[AdminClientOut], summary="Klienten suchen (Verwaltung)")
def list_clients(
    _: ClientsList,
    db: DbSession,
    q: str | None = Query(default=None, max_length=100),
    include_archived: bool = False,
    limit: int = Query(default=200, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
) -> list[AdminClientOut]:
    stmt = select(Client)
    if not include_archived:
        stmt = stmt.where(Client.is_active.is_(True))
    if q and q.strip():
        term = q.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        pattern = f"%{term}%"
        stmt = stmt.where(
            or_(
                Client.last_name.ilike(pattern, escape="\\"),
                Client.first_name.ilike(pattern, escape="\\"),
                Client.customer_number.ilike(pattern, escape="\\"),
            )
        )
    stmt = stmt.order_by(Client.last_name, Client.first_name).limit(limit).offset(offset)
    return [AdminClientOut.of(c) for c in db.execute(stmt).scalars()]


def neutralize_formula(value: Any) -> str:
    """CSV-009: Formel-Injektion in Excel/LibreOffice verhindern."""
    if value is None:
        return ""
    if isinstance(value, date):
        return value.strftime("%d.%m.%Y")
    text = str(value)
    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + text
    return text


@router.get("/export", summary="Klientenstammdaten als CSV exportieren")
def export_clients(actor: ClientsCsv, db: DbSession, include_archived: bool = False) -> Response:
    stmt = select(Client).order_by(Client.customer_number)
    if not include_archived:
        stmt = stmt.where(Client.is_active.is_(True))
    clients = db.execute(stmt).scalars().all()

    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";", lineterminator="\r\n")
    writer.writerow(
        [
            "Kundennummer",
            "Vorname",
            "Nachname",
            "Geburtsdatum",
            "Geburtsort",
            "Eintrittsdatum",
            "Anrede",
            "Straße",
            "Hausnummer",
            "PLZ",
            "Ort",
            "Ortsteil",
            "Vertragsbeginn",
            "Personalnummer",
            "Fachbereich",
            "Status",
        ]
    )
    for c in clients:
        writer.writerow(
            [
                neutralize_formula(v)
                for v in (
                    c.customer_number,
                    c.first_name,
                    c.last_name,
                    c.birth_date,
                    c.birth_place,
                    c.entry_date,
                    c.salutation,
                    c.street,
                    c.house_number,
                    c.postal_code,
                    c.city,
                    c.district,
                    c.contract_start,
                    c.personnel_number,
                    c.department,
                    "aktiv" if c.is_active else "archiviert",
                )
            ]
        )
    audit.record(
        db,
        "client.exported",
        actor_id=actor.id,
        entity="client",
        details={"count": len(clients), "include_archived": include_archived},
    )
    db.commit()
    filename = f"klienten_{utcnow().strftime('%Y%m%d')}.csv"
    return Response(
        content=("﻿" + buffer.getvalue()).encode("utf-8"),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# --------------------------------------------------------------------------- Anlegen / Bearbeiten


@router.post("", response_model=AdminClientOut, status_code=201, summary="Klient anlegen")
def create_client(body: ClientIn, actor: ClientsManage, db: DbSession) -> AdminClientOut:
    if db.execute(select(Client.id).where(Client.customer_number == body.customer_number)).first():
        raise _conflict("Diese Kundennummer existiert bereits.")
    values = body.model_dump(exclude={"customer_number"})
    try:
        client = F.create_client(
            db, body.customer_number, values, actor_id=actor.id, source="manual"
        )
    except IntegrityError:
        db.rollback()
        raise _conflict("Diese Kundennummer existiert bereits.") from None
    audit.record(
        db,
        "client.created",
        actor_id=actor.id,
        entity="client",
        entity_id=client.id,
        details={"via": "manual"},
    )
    db.commit()
    return AdminClientOut.of(client)


@router.get("/{client_id}", response_model=AdminClientDetail, summary="Klient (Verwaltung)")
def get_client(client_id: uuid.UUID, _: ClientsManage, db: DbSession) -> AdminClientDetail:
    return _detail(db, _get(db, client_id))


@router.patch("/{client_id}", response_model=AdminClientDetail, summary="Stammdaten bearbeiten")
def patch_client(
    client_id: uuid.UUID, body: ClientPatch, actor: ClientsManage, db: DbSession
) -> AdminClientDetail:
    client = _get(db, client_id)
    if body.version != client.version:
        raise _conflict(
            "Der Datensatz wurde zwischenzeitlich geändert. Bitte neu laden und erneut bearbeiten."
        )
    sent = body.model_dump(exclude={"version"}, exclude_unset=True)
    for required in ("first_name", "last_name"):
        if required in sent and sent[required] is None:
            raise HTTPException(422, detail="Vorname und Nachname dürfen nicht leer sein.")
    fields = (*F.IMPORT_FIELDS, "department")
    changes = F.compute_changes(client, sent, clear_empty=True, fields=fields)
    if "department" in sent and sent["department"] is None and client.department is not None:
        changes["department"] = (client.department, None)
    if changes:
        F.apply_changes(db, client, changes, actor_id=actor.id, source="manual")
        audit.record(
            db,
            "client.updated",
            actor_id=actor.id,
            entity="client",
            entity_id=client.id,
            details={"via": "manual", "fields": sorted(changes)},
        )
        db.commit()
    return _detail(db, client)


@router.post(
    "/{client_id}/customer-number",
    response_model=AdminClientDetail,
    summary="Kundennummer korrigieren (privilegierter Korrekturprozess mit Begründung)",
)
def correct_customer_number(
    client_id: uuid.UUID, body: CustomerNumberCorrection, actor: ClientsManage, db: DbSession
) -> AdminClientDetail:
    client = _get(db, client_id)
    if body.customer_number == client.customer_number:
        raise _conflict("Die neue Kundennummer ist identisch mit der bisherigen.")
    taken = db.execute(
        select(Client.id).where(Client.customer_number == body.customer_number)
    ).first()
    if taken:
        raise _conflict("Diese Kundennummer ist bereits einem anderen Klienten zugeordnet.")
    changes = {"customer_number": (client.customer_number, body.customer_number)}
    F.apply_changes(
        db, client, changes, actor_id=actor.id, source="correction", reason=body.reason.strip()
    )
    audit.record(
        db,
        "client.customer_number_corrected",
        actor_id=actor.id,
        entity="client",
        entity_id=client.id,
    )
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise _conflict("Diese Kundennummer ist bereits vergeben.") from None
    return _detail(db, client)


@router.post("/{client_id}/archive", response_model=AdminClientDetail, summary="Archivieren")
def archive_client(
    client_id: uuid.UUID, body: ArchiveIn, actor: ClientsManage, db: DbSession
) -> AdminClientDetail:
    """KL-004: Archivieren statt Löschen. Daten bleiben vollständig erhalten."""
    client = _get(db, client_id)
    if client.is_active:
        F.apply_changes(
            db,
            client,
            {"is_active": (True, False)},
            actor_id=actor.id,
            source="archive",
            reason=body.reason,
        )
        client.archived_at, client.archived_by = utcnow(), actor.id
        audit.record(db, "client.archived", actor_id=actor.id, entity="client", entity_id=client.id)
        db.commit()
    return _detail(db, client)


@router.post("/{client_id}/restore", response_model=AdminClientDetail, summary="Reaktivieren")
def restore_client(client_id: uuid.UUID, actor: ClientsManage, db: DbSession) -> AdminClientDetail:
    client = _get(db, client_id)
    if not client.is_active:
        F.apply_changes(
            db, client, {"is_active": (False, True)}, actor_id=actor.id, source="restore"
        )
        client.archived_at, client.archived_by = None, None
        audit.record(db, "client.restored", actor_id=actor.id, entity="client", entity_id=client.id)
        db.commit()
    return _detail(db, client)


@router.get("/{client_id}/history", response_model=list[HistoryOut], summary="Änderungsverlauf")
def client_history(client_id: uuid.UUID, _: ClientsManage, db: DbSession) -> list[HistoryOut]:
    _get(db, client_id)
    rows = db.execute(
        select(ClientHistory, User.display_name)
        .outerjoin(User, User.id == ClientHistory.changed_by)
        .where(ClientHistory.client_id == client_id)
        .order_by(ClientHistory.changed_at.desc())
    ).all()
    result = []
    for entry, name in rows:
        out = HistoryOut.model_validate(entry)
        out.changed_by_name = name
        result.append(out)
    return result


# --------------------------------------------------------------------------- Profilfoto


def read_upload(file: UploadFile, limit: int, what: str) -> bytes:
    data = file.file.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(
            status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"{what} ist zu groß (höchstens {limit // (1024 * 1024)} MiB).",
        )
    return data


@router.put("/{client_id}/photo", response_model=AdminClientDetail, summary="Profilfoto setzen")
def upload_photo(
    client_id: uuid.UUID,
    file: Annotated[UploadFile, File(description="JPG, PNG oder WebP")],
    actor: ClientsManage,
    db: DbSession,
) -> AdminClientDetail:
    client = _get(db, client_id)
    # KL-002 + Datenschutz: Profilfoto nur mit erteilter Einwilligung (Klientenakte)
    from app.api.client_record import has_consent

    if not has_consent(db, client.id, "photo"):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail="Für ein Profilfoto liegt keine gültige Einwilligung vor. Bitte zuerst in der "
            "Klientenakte unter „Einwilligungen“ erfassen (Leitung).",
        )
    raw = read_upload(file, get_settings().photo_max_bytes, "Das Bild")
    try:
        processed = photos.process_photo(raw)
    except photos.PhotoError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from None
    new_name = photos.store_photo(processed)
    old_name = client.photo_file
    client.photo_file, client.photo_updated_at = new_name, utcnow()
    F.record_history(
        db,
        client,
        {"photo": ("vorhanden" if old_name else None, "neu")},
        actor_id=actor.id,
        source="photo",
    )
    audit.record(db, "client.photo_set", actor_id=actor.id, entity="client", entity_id=client.id)
    db.commit()
    photos.delete_photo(old_name)
    return _detail(db, client)


@router.delete("/{client_id}/photo", response_model=AdminClientDetail, summary="Profilfoto löschen")
def delete_photo(client_id: uuid.UUID, actor: ClientsManage, db: DbSession) -> AdminClientDetail:
    client = _get(db, client_id)
    if client.photo_file:
        old_name = client.photo_file
        client.photo_file, client.photo_updated_at = None, utcnow()
        F.record_history(
            db, client, {"photo": ("vorhanden", None)}, actor_id=actor.id, source="photo"
        )
        audit.record(
            db, "client.photo_deleted", actor_id=actor.id, entity="client", entity_id=client.id
        )
        db.commit()
        photos.delete_photo(old_name)
    return _detail(db, client)


def photo_response(client: Client) -> FileResponse:
    path = photos.photo_path(client.photo_file)
    if path is None:
        raise _not_found()
    return FileResponse(
        path,
        media_type="image/jpeg",
        headers={
            "Cache-Control": "private, no-store",
            "Content-Disposition": 'inline; filename="foto.jpg"',
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get("/{client_id}/photo", summary="Profilfoto (Verwaltung)")
def get_photo(client_id: uuid.UUID, _: ClientsManage, db: DbSession) -> FileResponse:
    return photo_response(_get(db, client_id))
