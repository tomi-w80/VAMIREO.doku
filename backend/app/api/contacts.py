"""Kontaktpersonen (Ärzte, gesetzliche Betreuung, Kostenträger …) und ihre Zuordnung zu Klienten.

Rechte (Entscheidung Projektleitung, 10.11.2026):
- Kontaktpersonen und Kontaktrollen anlegen/pflegen: Leitung und Organisationsadministration.
- Kontaktpersonen suchen (Name, Organisation, Rollen): alle angemeldeten Benutzer – nötig für die
  Zuordnung; Kontaktdaten sieht man im Zusammenhang mit einem berechtigten Klienten.
- Zuordnung zu Klienten lesen/pflegen: alle mit Zugriff auf den Klienten (AUTH-002/010) sowie
  die Organisationsadministration. Zuordnungen werden beendet, nie gelöscht.
"""

import uuid
from datetime import date, datetime
from typing import Literal

from fastapi import APIRouter, HTTPException, Query, status
from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import audit
from app.access import client_for_record
from app.auth.deps import CurrentUser, DbSession
from app.documentation.service import berlin_today
from app.messaging import phone as phone_numbers
from app.models import (
    Client,
    ClientContact,
    ContactPerson,
    ContactPersonRole,
    ContactRole,
    User,
)
from app.permissions import Perm, check

router = APIRouter(tags=["Kontakte"])

# Rechte aus „Rollen & Rechte“ (Entscheidung Nr. 26; Startwerte Nr. 22 und 25)
ContactRolesManage = Perm("contact_roles.manage")
ContactsRead = Perm("contacts.read", "contacts.edit")
ContactsEdit = Perm("contacts.edit")
ContactsArchive = Perm("contacts.archive")


def _not_found() -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, detail="Nicht gefunden.")


def _strip(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip()
    return value or None


# =========================================================================== Kontaktrollen


class RoleOut(BaseModel):
    id: uuid.UUID
    name: str
    is_active: bool
    person_count: int = 0


class RoleIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)


def _role_out(db: Session, role: ContactRole) -> RoleOut:
    count = db.execute(
        select(func.count())
        .select_from(ContactPersonRole)
        .where(ContactPersonRole.role_id == role.id)
    ).scalar_one()
    return RoleOut(id=role.id, name=role.name, is_active=role.is_active, person_count=count)


@router.get("/contact-roles", response_model=list[RoleOut], summary="Aktive Kontaktrollen")
def active_roles(_: CurrentUser, db: DbSession) -> list[RoleOut]:
    rows = db.execute(
        select(ContactRole).where(ContactRole.is_active.is_(True)).order_by(ContactRole.name)
    ).scalars()
    return [RoleOut(id=r.id, name=r.name, is_active=True) for r in rows]


@router.get("/admin/contact-roles", response_model=list[RoleOut], summary="Alle Kontaktrollen")
def all_roles(_: ContactRolesManage, db: DbSession) -> list[RoleOut]:
    rows = db.execute(select(ContactRole).order_by(ContactRole.name)).scalars()
    return [_role_out(db, r) for r in rows]


@router.post(
    "/admin/contact-roles", response_model=RoleOut, status_code=201, summary="Kontaktrolle anlegen"
)
def create_role(body: RoleIn, actor: ContactRolesManage, db: DbSession) -> RoleOut:
    role = ContactRole(name=body.name.strip())
    db.add(role)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, detail="Diese Rolle gibt es bereits.") from None
    audit.record(
        db, "contact_role.created", actor_id=actor.id, entity="contact_role", entity_id=role.id
    )
    db.commit()
    return _role_out(db, role)


@router.patch(
    "/admin/contact-roles/{role_id}", response_model=RoleOut, summary="Kontaktrolle umbenennen"
)
def rename_role(
    role_id: uuid.UUID, body: RoleIn, actor: ContactRolesManage, db: DbSession
) -> RoleOut:
    role = db.get(ContactRole, role_id)
    if role is None:
        raise _not_found()
    role.name = body.name.strip()
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, detail="Diese Rolle gibt es bereits.") from None
    audit.record(
        db, "contact_role.renamed", actor_id=actor.id, entity="contact_role", entity_id=role.id
    )
    db.commit()
    return _role_out(db, role)


@router.post(
    "/admin/contact-roles/{role_id}/{action}",
    response_model=RoleOut,
    summary="Kontaktrolle aktivieren/deaktivieren",
)
def toggle_role(
    role_id: uuid.UUID,
    action: Literal["activate", "deactivate"],
    actor: ContactRolesManage,
    db: DbSession,
) -> RoleOut:
    role = db.get(ContactRole, role_id)
    if role is None:
        raise _not_found()
    role.is_active = action == "activate"
    audit.record(
        db, f"contact_role.{action}d", actor_id=actor.id, entity="contact_role", entity_id=role.id
    )
    db.commit()
    return _role_out(db, role)


# =========================================================================== Kontaktpersonen


class RoleRef(BaseModel):
    id: uuid.UUID
    name: str


class PersonOut(BaseModel):
    id: uuid.UUID
    kind: str
    display_name: str
    title: str | None
    first_name: str | None
    last_name: str | None
    organization: str | None
    street: str | None
    postal_code: str | None
    city: str | None
    phone: str | None
    mobile: str | None
    email: str | None
    notes: str | None
    #: darf unter der Mobilnummer per WhatsApp informiert werden (Mitteilungen, ADR 0006)
    whatsapp_ok: bool = False
    is_active: bool
    roles: list[RoleRef]
    client_count: int = 0


class PersonBrief(BaseModel):
    """Für die Suche bei der Zuordnung – ohne Anschrift/Notizen."""

    id: uuid.UUID
    display_name: str
    organization: str | None
    city: str | None
    roles: list[RoleRef]


class PersonIn(BaseModel):
    kind: Literal["person", "organization"] = "person"
    title: str | None = Field(default=None, max_length=50)
    first_name: str | None = Field(default=None, max_length=100)
    last_name: str | None = Field(default=None, max_length=100)
    organization: str | None = Field(default=None, max_length=200)
    street: str | None = Field(default=None, max_length=200)
    postal_code: str | None = Field(default=None, max_length=10)
    city: str | None = Field(default=None, max_length=100)
    phone: str | None = Field(default=None, max_length=50)
    mobile: str | None = Field(default=None, max_length=50)
    email: EmailStr | None = None
    notes: str | None = Field(default=None, max_length=5000)
    whatsapp_ok: bool = False
    role_ids: list[uuid.UUID] = Field(min_length=1, max_length=20)
    # Bewusst trotz möglicher Dublette speichern
    confirm_duplicate: bool = False

    _clean = field_validator(
        "title",
        "first_name",
        "last_name",
        "organization",
        "street",
        "postal_code",
        "city",
        "phone",
        "mobile",
        "notes",
        mode="before",
    )(lambda v: _strip(v) if isinstance(v, str) else v)

    @field_validator("email", mode="before")
    @classmethod
    def _empty_email(cls, v):
        return None if isinstance(v, str) and not v.strip() else v

    @model_validator(mode="after")
    def _names(self) -> "PersonIn":
        if self.kind == "person" and not self.last_name:
            raise ValueError("Bitte einen Nachnamen angeben.")
        if self.kind == "organization" and not self.organization:
            raise ValueError("Bitte den Namen der Organisation angeben.")
        for value in (self.first_name, self.last_name, self.organization):
            if value and value.startswith(("=", "+", "@")):
                raise ValueError("Namen dürfen nicht mit = + oder @ beginnen.")
        if self.whatsapp_ok:
            # Für WhatsApp muss die Mobilnummer eindeutig sein – einheitlich als +49… speichern
            if not self.mobile:
                raise ValueError("Für WhatsApp bitte eine Mobilnummer angeben.")
            try:
                self.mobile = phone_numbers.normalize(self.mobile)
            except phone_numbers.PhoneError as exc:
                raise ValueError(str(exc)) from None
        return self


def _roles(person: ContactPerson) -> list[RoleRef]:
    return sorted(
        (RoleRef(id=r.role.id, name=r.role.name) for r in person.roles), key=lambda r: r.name
    )


def _person_out(db: Session, person: ContactPerson) -> PersonOut:
    count = db.execute(
        select(func.count(func.distinct(ClientContact.client_id))).where(
            ClientContact.person_id == person.id
        )
    ).scalar_one()
    return PersonOut(
        id=person.id,
        kind=person.kind,
        display_name=person.display_name,
        title=person.title,
        first_name=person.first_name,
        last_name=person.last_name,
        organization=person.organization,
        street=person.street,
        postal_code=person.postal_code,
        city=person.city,
        phone=person.phone,
        mobile=person.mobile,
        email=person.email,
        notes=person.notes,
        whatsapp_ok=person.whatsapp_ok,
        is_active=person.is_active,
        roles=_roles(person),
        client_count=count,
    )


def _apply_person(db: Session, person: ContactPerson, body: PersonIn) -> None:
    roles = db.execute(select(ContactRole).where(ContactRole.id.in_(body.role_ids))).scalars().all()
    if len(roles) != len(set(body.role_ids)):
        raise HTTPException(422, detail="Mindestens eine Rolle ist unbekannt.")
    existing = {r.role_id for r in person.roles}
    if any(not r.is_active and r.id not in existing for r in roles):
        raise HTTPException(422, detail="Deaktivierte Rollen können nicht neu vergeben werden.")
    for field in (
        "kind",
        "title",
        "first_name",
        "last_name",
        "organization",
        "street",
        "postal_code",
        "city",
        "phone",
        "mobile",
        "notes",
        "whatsapp_ok",
    ):
        setattr(person, field, getattr(body, field))
    person.email = str(body.email) if body.email else None
    keep = [r for r in person.roles if r.role_id in set(body.role_ids)]
    person.roles = keep + [
        ContactPersonRole(role_id=rid)
        for rid in dict.fromkeys(body.role_ids)
        if rid not in existing
    ]


def _norm(value: str | None) -> str:
    """Vergleichsform: klein, Umlaute ausgeschrieben, ohne Satzzeichen, einfache Leerzeichen."""
    text = (value or "").lower()
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        text = text.replace(a, b)
    text = "".join(ch if ch.isalnum() else " " for ch in text)
    return " ".join(text.split())


def _compatible(a: str | None, b: str | None) -> bool:
    """Gleich – oder mindestens eine Seite leer."""
    return not _norm(a) or not _norm(b) or _norm(a) == _norm(b)


def find_duplicates(
    db: Session, body: "PersonIn", exclude_id: uuid.UUID | None = None
) -> list[ContactPerson]:
    """Mögliche Dubletten (auch archivierte): Personen nach Nachname + Vorname + Ort,
    Organisationen nach Name + Ort."""
    candidates = db.execute(select(ContactPerson).where(ContactPerson.kind == body.kind)).scalars()
    found = []
    for p in candidates:
        if p.id == exclude_id or not _compatible(p.city, body.city):
            continue
        if body.kind == "person":
            if _norm(p.last_name) == _norm(body.last_name) and _compatible(
                p.first_name, body.first_name
            ):
                found.append(p)
        elif _norm(p.organization) == _norm(body.organization):
            found.append(p)
    return found


def _guard_duplicates(db: Session, body: "PersonIn", exclude_id: uuid.UUID | None = None) -> None:
    if body.confirm_duplicate:
        return
    duplicates = find_duplicates(db, body, exclude_id)
    if duplicates:
        raise HTTPException(
            409,
            detail={
                "message": "Möglicherweise gibt es diese Kontaktperson bereits.",
                "duplicates": [
                    {
                        "id": str(p.id),
                        "display_name": p.display_name,
                        "organization": p.organization,
                        "city": p.city,
                        "is_active": p.is_active,
                        "roles": [r.role.name for r in p.roles],
                    }
                    for p in duplicates
                ],
            },
        )


def _search(stmt, q: str | None):
    if q and q.strip():
        term = q.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        pattern = f"%{term}%"
        stmt = stmt.where(
            or_(
                ContactPerson.last_name.ilike(pattern, escape="\\"),
                ContactPerson.first_name.ilike(pattern, escape="\\"),
                ContactPerson.organization.ilike(pattern, escape="\\"),
                ContactPerson.city.ilike(pattern, escape="\\"),
            )
        )
    return stmt


_ORDER = (
    func.coalesce(ContactPerson.last_name, ContactPerson.organization),
    ContactPerson.first_name,
)


@router.get(
    "/contact-persons",
    response_model=list[PersonBrief],
    summary="Kontaktpersonen suchen (für Zuordnungen)",
)
def search_persons(
    _: CurrentUser,
    db: DbSession,
    q: str | None = Query(default=None, max_length=100),
    role_id: uuid.UUID | None = None,
) -> list[PersonBrief]:
    stmt = _search(select(ContactPerson).where(ContactPerson.is_active.is_(True)), q)
    if role_id:
        stmt = stmt.where(ContactPerson.roles.any(ContactPersonRole.role_id == role_id))
    rows = db.execute(stmt.order_by(*_ORDER).limit(50)).scalars().all()
    return [
        PersonBrief(
            id=p.id,
            display_name=p.display_name,
            organization=p.organization,
            city=p.city,
            roles=_roles(p),
        )
        for p in rows
    ]


@router.get(
    "/admin/contact-persons", response_model=list[PersonOut], summary="Kontaktpersonen (Stammdaten)"
)
def list_persons(
    _: ContactsRead,
    db: DbSession,
    q: str | None = Query(default=None, max_length=100),
    include_archived: bool = False,
) -> list[PersonOut]:
    stmt = select(ContactPerson)
    if not include_archived:
        stmt = stmt.where(ContactPerson.is_active.is_(True))
    rows = db.execute(_search(stmt, q).order_by(*_ORDER).limit(500)).scalars().all()
    return [_person_out(db, p) for p in rows]


@router.post(
    "/admin/contact-persons",
    response_model=PersonOut,
    status_code=201,
    summary="Kontaktperson anlegen",
)
def create_person(body: PersonIn, actor: ContactsEdit, db: DbSession) -> PersonOut:
    _guard_duplicates(db, body)
    person = ContactPerson()
    _apply_person(db, person, body)
    db.add(person)
    db.flush()
    audit.record(
        db,
        "contact_person.created",
        actor_id=actor.id,
        entity="contact_person",
        entity_id=person.id,
    )
    db.commit()
    return _person_out(db, person)


@router.put(
    "/admin/contact-persons/{person_id}",
    response_model=PersonOut,
    summary="Kontaktperson bearbeiten",
)
def update_person(
    person_id: uuid.UUID, body: PersonIn, actor: ContactsEdit, db: DbSession
) -> PersonOut:
    person = db.get(ContactPerson, person_id)
    if person is None:
        raise _not_found()
    _guard_duplicates(db, body, exclude_id=person.id)
    _apply_person(db, person, body)
    audit.record(
        db,
        "contact_person.updated",
        actor_id=actor.id,
        entity="contact_person",
        entity_id=person.id,
    )
    db.commit()
    db.refresh(person)
    return _person_out(db, person)


@router.post(
    "/admin/contact-persons/{person_id}/{action}",
    response_model=PersonOut,
    summary="Kontaktperson archivieren/reaktivieren",
)
def toggle_person(
    person_id: uuid.UUID,
    action: Literal["archive", "restore"],
    actor: ContactsArchive,
    db: DbSession,
) -> PersonOut:
    person = db.get(ContactPerson, person_id)
    if person is None:
        raise _not_found()
    person.is_active = action == "restore"
    audit.record(
        db,
        f"contact_person.{action}d",
        actor_id=actor.id,
        entity="contact_person",
        entity_id=person.id,
    )
    db.commit()
    return _person_out(db, person)


# =========================================================================== Zuordnung zum Klienten


class ClientContactOut(BaseModel):
    id: uuid.UUID
    person_id: uuid.UUID
    person: PersonOut
    role: RoleRef
    valid_from: date
    valid_until: date | None
    status: Literal["active", "future", "ended"]
    is_emergency: bool
    note: str | None
    created_at: datetime
    updated_at: datetime


class ClientContactIn(BaseModel):
    person_id: uuid.UUID
    role_id: uuid.UUID
    valid_from: date
    valid_until: date | None = None
    is_emergency: bool = False
    note: str | None = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def _period(self) -> "ClientContactIn":
        if self.valid_until and self.valid_until < self.valid_from:
            raise ValueError("Das Ende darf nicht vor dem Beginn liegen.")
        return self


class ClientContactPatch(BaseModel):
    role_id: uuid.UUID | None = None
    valid_from: date | None = None
    valid_until: date | None = None
    is_emergency: bool | None = None
    note: str | None = Field(default=None, max_length=500)


class EndIn(BaseModel):
    valid_until: date | None = None  # Standard: heute


def _client_for_contacts(db: Session, user: User, client_id: uuid.UUID) -> Client:
    client = client_for_record(db, user, client_id)
    if client is None:
        raise _not_found()
    return client


def _status(contact: ClientContact, today: date) -> str:
    if contact.valid_from > today:
        return "future"
    if contact.valid_until is not None and contact.valid_until < today:
        return "ended"
    return "active"


def _contact_out(db: Session, contact: ClientContact, today: date) -> ClientContactOut:
    return ClientContactOut(
        id=contact.id,
        person_id=contact.person_id,
        person=_person_out(db, contact.person),
        role=RoleRef(id=contact.role.id, name=contact.role.name),
        valid_from=contact.valid_from,
        valid_until=contact.valid_until,
        status=_status(contact, today),
        is_emergency=contact.is_emergency,
        note=contact.note,
        created_at=contact.created_at,
        updated_at=contact.updated_at,
    )


def _check_overlap(db: Session, contact: ClientContact) -> None:
    """Gleiche Person, gleicher Klient, gleiche Rolle: Zeiträume dürfen sich nicht überschneiden."""
    others = db.execute(
        select(ClientContact).where(
            ClientContact.client_id == contact.client_id,
            ClientContact.person_id == contact.person_id,
            ClientContact.role_id == contact.role_id,
            ClientContact.id != contact.id,
        )
    ).scalars()
    end = contact.valid_until or date.max
    for other in others:
        other_end = other.valid_until or date.max
        if contact.valid_from <= other_end and other.valid_from <= end:
            raise HTTPException(
                409,
                detail="Diese Person ist dem Klienten in dieser Rolle im Zeitraum bereits "
                "zugeordnet.",
            )


def _validate_role(
    db: Session, person: ContactPerson, role_id: uuid.UUID, current: uuid.UUID | None
):
    role = db.get(ContactRole, role_id)
    if role is None or (not role.is_active and role_id != current):
        raise HTTPException(422, detail="Die gewählte Rolle ist nicht verfügbar.")
    if role_id not in {r.role_id for r in person.roles} and role_id != current:
        raise HTTPException(422, detail="Die Kontaktperson hat diese Rolle nicht.")
    return role


@router.get(
    "/clients/{client_id}/contacts",
    response_model=list[ClientContactOut],
    summary="Kontakte eines Klienten",
)
def client_contacts(
    client_id: uuid.UUID, user: CurrentUser, db: DbSession, include_ended: bool = False
) -> list[ClientContactOut]:
    client = _client_for_contacts(db, user, client_id)
    today = berlin_today()
    stmt = select(ClientContact).where(ClientContact.client_id == client.id)
    if not include_ended:
        stmt = stmt.where(
            or_(ClientContact.valid_until.is_(None), ClientContact.valid_until >= today)
        )
    rows = db.execute(stmt).scalars().all()
    result = [_contact_out(db, c, today) for c in rows]
    order = {"active": 0, "future": 1, "ended": 2}
    return sorted(
        result,
        key=lambda c: (order[c.status], not c.is_emergency, c.role.name, c.person.display_name),
    )


@router.post(
    "/clients/{client_id}/contacts",
    response_model=ClientContactOut,
    status_code=201,
    summary="Kontaktperson zuordnen",
)
def add_client_contact(
    client_id: uuid.UUID, body: ClientContactIn, user: CurrentUser, db: DbSession
) -> ClientContactOut:
    check(db, user, "record.contacts.assign", "Kontakte zuordnen")
    client = _client_for_contacts(db, user, client_id)
    person = db.get(ContactPerson, body.person_id)
    if person is None or not person.is_active:
        raise HTTPException(422, detail="Die Kontaktperson ist nicht verfügbar.")
    _validate_role(db, person, body.role_id, None)
    contact = ClientContact(
        client_id=client.id,
        person_id=person.id,
        role_id=body.role_id,
        valid_from=body.valid_from,
        valid_until=body.valid_until,
        is_emergency=body.is_emergency,
        note=_strip(body.note),
        created_by=user.id,
        updated_by=user.id,
    )
    db.add(contact)
    db.flush()
    _check_overlap(db, contact)
    audit.record(
        db,
        "client_contact.created",
        actor_id=user.id,
        entity="client",
        entity_id=client.id,
        details={"contact": str(contact.id)},
    )
    db.commit()
    db.refresh(contact)
    return _contact_out(db, contact, berlin_today())


def _get_contact(db: Session, client: Client, contact_id: uuid.UUID) -> ClientContact:
    contact = db.get(ClientContact, contact_id)
    if contact is None or contact.client_id != client.id:
        raise _not_found()
    return contact


@router.patch(
    "/clients/{client_id}/contacts/{contact_id}",
    response_model=ClientContactOut,
    summary="Zuordnung ändern (Zeitraum, Rolle, Notfallkontakt, Notiz)",
)
def update_client_contact(
    client_id: uuid.UUID,
    contact_id: uuid.UUID,
    body: ClientContactPatch,
    user: CurrentUser,
    db: DbSession,
) -> ClientContactOut:
    check(db, user, "record.contacts.assign", "Kontakte zuordnen")
    client = _client_for_contacts(db, user, client_id)
    contact = _get_contact(db, client, contact_id)
    sent = body.model_dump(exclude_unset=True)
    if "role_id" in sent and sent["role_id"] is not None:
        _validate_role(db, contact.person, sent["role_id"], contact.role_id)
        contact.role_id = sent["role_id"]
    if sent.get("valid_from"):
        contact.valid_from = sent["valid_from"]
    if "valid_until" in sent:
        contact.valid_until = sent["valid_until"]
    if contact.valid_until and contact.valid_until < contact.valid_from:
        raise HTTPException(422, detail="Das Ende darf nicht vor dem Beginn liegen.")
    if sent.get("is_emergency") is not None:
        contact.is_emergency = sent["is_emergency"]
    if "note" in sent:
        contact.note = _strip(sent["note"])
    contact.updated_by = user.id
    db.flush()
    _check_overlap(db, contact)
    audit.record(
        db,
        "client_contact.updated",
        actor_id=user.id,
        entity="client",
        entity_id=client.id,
        details={"contact": str(contact.id), "fields": sorted(sent)},
    )
    db.commit()
    db.refresh(contact)
    return _contact_out(db, contact, berlin_today())


@router.post(
    "/clients/{client_id}/contacts/{contact_id}/end",
    response_model=ClientContactOut,
    summary="Zuordnung beenden",
)
def end_client_contact(
    client_id: uuid.UUID, contact_id: uuid.UUID, body: EndIn, user: CurrentUser, db: DbSession
) -> ClientContactOut:
    check(db, user, "record.contacts.assign", "Kontakte zuordnen")
    client = _client_for_contacts(db, user, client_id)
    contact = _get_contact(db, client, contact_id)
    end = body.valid_until or berlin_today()
    if end < contact.valid_from:
        raise HTTPException(422, detail="Das Ende darf nicht vor dem Beginn liegen.")
    contact.valid_until, contact.updated_by = end, user.id
    audit.record(
        db,
        "client_contact.ended",
        actor_id=user.id,
        entity="client",
        entity_id=client.id,
        details={"contact": str(contact.id)},
    )
    db.commit()
    db.refresh(contact)
    return _contact_out(db, contact, berlin_today())
