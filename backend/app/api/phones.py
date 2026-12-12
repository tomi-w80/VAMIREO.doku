"""Telefonnummern in der Klientenakte mit Zwecken (Kontakt, Notfallinfo, Terminmitteilung …).

Die Zwecke legen fest, für welche Mitteilungen eine Nummer verwendet werden darf (ADR 0006).
Lesen: alle mit Zugriff auf den Klienten. Pflegen: Recht `record.phones.edit`.
Prüfprotokoll und Logs enthalten keine Rufnummern (SEC-003).
"""

import uuid

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import audit
from app.access import client_for_record
from app.auth.deps import CurrentUser, DbSession
from app.messaging import phone as phone_numbers
from app.models import Client, ClientPhone, ClientPhonePurpose, PhonePurpose, User
from app.permissions import check

router = APIRouter(tags=["Klientenakte"])


class PurposeRef(BaseModel):
    id: uuid.UUID
    name: str
    key: str | None


class PhoneOut(BaseModel):
    id: uuid.UUID
    number: str
    label: str | None
    whatsapp_ok: bool
    note: str | None
    status: str
    purposes: list[PurposeRef]


class PhoneIn(BaseModel):
    number: str = Field(min_length=3, max_length=40)
    label: str | None = Field(default=None, max_length=100)
    whatsapp_ok: bool = False
    note: str | None = Field(default=None, max_length=300)
    purpose_ids: list[uuid.UUID] = Field(default_factory=list, max_length=20)

    @field_validator("number")
    @classmethod
    def _normalize(cls, value: str) -> str:
        try:
            return phone_numbers.normalize(value)
        except phone_numbers.PhoneError as exc:
            raise ValueError(str(exc)) from None

    @field_validator("label", "note", mode="before")
    @classmethod
    def _strip(cls, value):
        return (value.strip() or None) if isinstance(value, str) else value


def _client(db: Session, user: User, client_id: uuid.UUID) -> Client:
    client = client_for_record(db, user, client_id)
    if client is None:
        raise HTTPException(404, detail="Nicht gefunden.")
    return client


def _out(db: Session, phone: ClientPhone) -> PhoneOut:
    ids = [p.purpose_id for p in phone.purposes]
    purposes = (
        db.execute(select(PhonePurpose).where(PhonePurpose.id.in_(ids)).order_by(PhonePurpose.name))
        .scalars()
        .all()
        if ids
        else []
    )
    return PhoneOut(
        id=phone.id,
        number=phone.number,
        label=phone.label,
        whatsapp_ok=phone.whatsapp_ok,
        note=phone.note,
        status=phone.status,
        purposes=[PurposeRef(id=p.id, name=p.name, key=p.key) for p in purposes],
    )


def _apply(db: Session, phone: ClientPhone, body: PhoneIn) -> None:
    wanted = list(dict.fromkeys(body.purpose_ids))
    known = (
        db.execute(select(PhonePurpose).where(PhonePurpose.id.in_(wanted))).scalars().all()
        if wanted
        else []
    )
    if len(known) != len(wanted):
        raise HTTPException(422, detail="Mindestens ein Zweck ist unbekannt.")
    existing = {p.purpose_id for p in phone.purposes}
    if any(not p.is_active and p.id not in existing for p in known):
        raise HTTPException(422, detail="Deaktivierte Zwecke können nicht neu vergeben werden.")
    phone.number, phone.label = body.number, body.label
    phone.whatsapp_ok, phone.note = body.whatsapp_ok, body.note
    keep = [p for p in phone.purposes if p.purpose_id in set(wanted)]
    phone.purposes = keep + [
        ClientPhonePurpose(purpose_id=pid) for pid in wanted if pid not in existing
    ]


def _get(db: Session, client: Client, phone_id: uuid.UUID) -> ClientPhone:
    phone = db.get(ClientPhone, phone_id)
    if phone is None or phone.client_id != client.id:
        raise HTTPException(404, detail="Nicht gefunden.")
    return phone


@router.get("/clients/{client_id}/phones", response_model=list[PhoneOut], summary="Telefonnummern")
def list_phones(
    client_id: uuid.UUID, user: CurrentUser, db: DbSession, include_archived: bool = False
) -> list[PhoneOut]:
    client = _client(db, user, client_id)
    stmt = select(ClientPhone).where(ClientPhone.client_id == client.id)
    if not include_archived:
        stmt = stmt.where(ClientPhone.status == "active")
    rows = db.execute(stmt.order_by(ClientPhone.created_at)).scalars()
    return [_out(db, p) for p in rows]


@router.post(
    "/clients/{client_id}/phones",
    response_model=PhoneOut,
    status_code=201,
    summary="Telefonnummer hinzufügen",
)
def add_phone(client_id: uuid.UUID, body: PhoneIn, user: CurrentUser, db: DbSession) -> PhoneOut:
    check(db, user, "record.phones.edit", "Telefonnummern pflegen")
    client = _client(db, user, client_id)
    duplicate = db.execute(
        select(ClientPhone.id).where(
            ClientPhone.client_id == client.id,
            ClientPhone.number == body.number,
            ClientPhone.status == "active",
        )
    ).first()
    if duplicate:
        raise HTTPException(409, detail="Diese Rufnummer ist bei diesem Klienten schon hinterlegt.")
    phone = ClientPhone(client_id=client.id, created_by=user.id, number=body.number)
    _apply(db, phone, body)
    db.add(phone)
    audit.record(db, "client_phone.added", actor_id=user.id, entity="client", entity_id=client.id)
    db.commit()
    return _out(db, phone)


@router.put(
    "/clients/{client_id}/phones/{phone_id}",
    response_model=PhoneOut,
    summary="Telefonnummer ändern",
)
def update_phone(
    client_id: uuid.UUID, phone_id: uuid.UUID, body: PhoneIn, user: CurrentUser, db: DbSession
) -> PhoneOut:
    check(db, user, "record.phones.edit", "Telefonnummern pflegen")
    client = _client(db, user, client_id)
    phone = _get(db, client, phone_id)
    if phone.status != "active":
        raise HTTPException(409, detail="Archivierte Nummern können nicht geändert werden.")
    _apply(db, phone, body)
    audit.record(db, "client_phone.updated", actor_id=user.id, entity="client", entity_id=client.id)
    db.commit()
    return _out(db, phone)


@router.post(
    "/clients/{client_id}/phones/{phone_id}/archive",
    response_model=PhoneOut,
    summary="Telefonnummer archivieren (wird nicht mehr verwendet)",
)
def archive_phone(
    client_id: uuid.UUID, phone_id: uuid.UUID, user: CurrentUser, db: DbSession
) -> PhoneOut:
    check(db, user, "record.phones.edit", "Telefonnummern pflegen")
    client = _client(db, user, client_id)
    phone = _get(db, client, phone_id)
    phone.status = "archived"
    audit.record(
        db, "client_phone.archived", actor_id=user.id, entity="client", entity_id=client.id
    )
    db.commit()
    return _out(db, phone)
