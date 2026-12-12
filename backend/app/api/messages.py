"""Mitteilungen per WhatsApp an Klienten und ihre Notfallkontakte (ADR 0006, Nr. 31).

- Versand nur für Klienten, auf die der Absender Zugriff hat (AUTH-002), mit Recht `messages.send`.
- Empfänger sind Rufnummern des Klienten, die für den gewählten Zweck und für WhatsApp
  freigegeben sind; beim Zweck „Notfallinfo“ zusätzlich die als Notfallkontakt gekennzeichneten
  Kontaktpersonen (Angehörige, gesetzliche Betreuung) mit WhatsApp-Freigabe.
- Verschickt werden nur bei Meta freigegebene Vorlagen; der Text ist allgemein gehalten und
  enthält keine Angaben über einzelne Klienten.
- Logs und Prüfprotokoll enthalten weder Rufnummern noch Texte (SEC-003).
"""

import hmac
import json
import re
import uuid
from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, BackgroundTasks, HTTPException, Query, Request, Response
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import exists, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import audit
from app.access import accessible_clients, get_accessible_client
from app.auth.deps import DbSession
from app.core.config import get_settings
from app.db.session import get_sessionmaker
from app.documentation.service import berlin_today
from app.messaging import phone as phone_numbers
from app.messaging import whatsapp
from app.models import (
    CareGroup,
    Client,
    ClientContact,
    ClientGroupMembership,
    ClientPhone,
    ClientPhonePurpose,
    ContactPerson,
    ContactRole,
    MessageBatch,
    MessageRecipient,
    MessageTemplate,
    PhonePurpose,
    User,
    utcnow,
)
from app.permissions import Perm

router = APIRouter(tags=["Mitteilungen"])

Sender = Perm("messages.send")
TemplateManager = Perm("messages.templates.manage")

EMERGENCY_KEY = "emergency"
PLACEHOLDER = re.compile(r"\{\{(\d+)\}\}")
STATUS_RANK = {"queued": 0, "sent": 1, "delivered": 2, "read": 3, "failed": 4}


def _not_found() -> HTTPException:
    return HTTPException(404, detail="Nicht gefunden.")


# ============================================================================ Vorlagen


def param_count(body: str) -> int:
    """Anzahl der Platzhalter {{1}} … {{n}}; sie müssen lückenlos ab 1 nummeriert sein."""
    numbers = sorted({int(n) for n in PLACEHOLDER.findall(body)})
    if numbers != list(range(1, len(numbers) + 1)):
        raise ValueError("Platzhalter müssen lückenlos nummeriert sein: {{1}}, {{2}} …")
    return len(numbers)


class PurposeRef(BaseModel):
    id: uuid.UUID
    name: str
    key: str | None


class TemplateOut(BaseModel):
    id: uuid.UUID
    name: str
    purpose: PurposeRef
    whatsapp_name: str
    language: str
    body: str
    param_count: int
    is_active: bool


class TemplateIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    purpose_id: uuid.UUID
    #: Name der bei Meta freigegebenen Vorlage
    whatsapp_name: str = Field(min_length=1, max_length=100, pattern=r"^[a-z0-9_]+$")
    language: str = Field(default="de", pattern=r"^[a-z]{2}(_[A-Z]{2})?$")
    body: str = Field(min_length=1, max_length=1024)

    @model_validator(mode="after")
    def _check(self) -> "TemplateIn":
        self.name, self.body = self.name.strip(), self.body.strip()
        if not self.name or not self.body:
            raise ValueError("Name und Text dürfen nicht leer sein.")
        param_count(self.body)
        return self


def _template_out(db: Session, t: MessageTemplate) -> TemplateOut:
    purpose = db.get(PhonePurpose, t.purpose_id)
    return TemplateOut(
        id=t.id,
        name=t.name,
        purpose=PurposeRef(id=purpose.id, name=purpose.name, key=purpose.key),
        whatsapp_name=t.whatsapp_name,
        language=t.language,
        body=t.body,
        param_count=param_count(t.body),
        is_active=t.is_active,
    )


@router.get(
    "/message-templates", response_model=list[TemplateOut], summary="Aktive Nachrichtenvorlagen"
)
def active_templates(_: Sender, db: DbSession) -> list[TemplateOut]:
    rows = db.execute(
        select(MessageTemplate)
        .join(PhonePurpose, PhonePurpose.id == MessageTemplate.purpose_id)
        .where(MessageTemplate.is_active.is_(True), PhonePurpose.is_active.is_(True))
        .order_by(MessageTemplate.name)
    ).scalars()
    return [_template_out(db, t) for t in rows]


@router.get("/admin/message-templates", response_model=list[TemplateOut], summary="Alle Vorlagen")
def all_templates(_: TemplateManager, db: DbSession) -> list[TemplateOut]:
    rows = db.execute(select(MessageTemplate).order_by(MessageTemplate.name)).scalars()
    return [_template_out(db, t) for t in rows]


def _apply_template(db: Session, template: MessageTemplate, body: TemplateIn) -> None:
    purpose = db.get(PhonePurpose, body.purpose_id)
    if purpose is None or not purpose.is_active:
        raise HTTPException(422, detail="Der Zweck ist nicht verfügbar.")
    template.name, template.purpose_id = body.name, purpose.id
    template.whatsapp_name, template.language, template.body = (
        body.whatsapp_name,
        body.language,
        body.body,
    )


def _save_template(db: Session, template: MessageTemplate, actor: User, action: str) -> TemplateOut:
    db.add(template)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, detail="Eine Vorlage mit diesem Namen gibt es bereits.") from None
    audit.record(db, action, actor_id=actor.id, entity="message_template", entity_id=template.id)
    db.commit()
    return _template_out(db, template)


@router.post(
    "/admin/message-templates",
    response_model=TemplateOut,
    status_code=201,
    summary="Vorlage anlegen",
)
def create_template(body: TemplateIn, actor: TemplateManager, db: DbSession) -> TemplateOut:
    template = MessageTemplate()
    _apply_template(db, template, body)
    return _save_template(db, template, actor, "message_template.created")


@router.put(
    "/admin/message-templates/{template_id}", response_model=TemplateOut, summary="Vorlage ändern"
)
def update_template(
    template_id: uuid.UUID, body: TemplateIn, actor: TemplateManager, db: DbSession
) -> TemplateOut:
    template = db.get(MessageTemplate, template_id)
    if template is None:
        raise _not_found()
    _apply_template(db, template, body)
    return _save_template(db, template, actor, "message_template.updated")


@router.post(
    "/admin/message-templates/{template_id}/{action}",
    response_model=TemplateOut,
    summary="Vorlage aktivieren/deaktivieren",
)
def toggle_template(
    template_id: uuid.UUID,
    action: Literal["activate", "deactivate"],
    actor: TemplateManager,
    db: DbSession,
) -> TemplateOut:
    template = db.get(MessageTemplate, template_id)
    if template is None:
        raise _not_found()
    template.is_active = action == "activate"
    return _save_template(db, template, actor, f"message_template.{action}d")


# ============================================================================ Empfänger


class Target(BaseModel):
    kind: Literal["client", "group"]
    client_id: uuid.UUID | None = None
    group_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def _one(self) -> "Target":
        if (self.kind == "client") != (self.client_id is not None) or (self.kind == "group") != (
            self.group_id is not None
        ):
            raise ValueError("Bitte genau einen Klienten oder eine Gruppe angeben.")
        return self


class RecipientOut(BaseModel):
    #: Kennung für die Auswahl beim Versand
    key: str
    client_id: uuid.UUID
    client_name: str
    name: str
    #: „Klient“ oder die Rolle der Kontaktperson (z. B. Gesetzliche Betreuung)
    relation: str
    number: str
    contact_person_id: uuid.UUID | None = None


class PreviewOut(BaseModel):
    target_label: str
    clients: int
    recipients: list[RecipientOut]
    #: Klienten, für die es bei diesem Zweck keinen WhatsApp-Empfänger gibt
    without: list[str]


class PreviewIn(BaseModel):
    purpose_id: uuid.UUID
    target: Target


def _target_clients(db: Session, user: User, target: Target) -> tuple[list[Client], str]:
    """Klienten des Ziels – ausschließlich solche, auf die der Benutzer Zugriff hat."""
    if target.kind == "client":
        client = get_accessible_client(db, user, target.client_id)
        if client is None:
            raise _not_found()
        return [client], f"{client.first_name} {client.last_name}"
    group = db.get(CareGroup, target.group_id)
    now = utcnow()
    clients = (
        list(
            db.execute(
                accessible_clients(user)
                .where(
                    exists().where(
                        ClientGroupMembership.client_id == Client.id,
                        ClientGroupMembership.group_id == target.group_id,
                        ClientGroupMembership.valid_from <= now,
                        or_(
                            ClientGroupMembership.valid_until.is_(None),
                            ClientGroupMembership.valid_until > now,
                        ),
                    )
                )
                .order_by(Client.last_name, Client.first_name)
            ).scalars()
        )
        if group is not None
        else []
    )
    if not clients:  # unbekannte Gruppe und „keine zugänglichen Klienten“ sind nicht unterscheidbar
        raise _not_found()
    return clients, f"Gruppe {group.name}"


def resolve(
    db: Session, purpose: PhonePurpose, clients: list[Client]
) -> tuple[list[RecipientOut], list[str]]:
    by_id = {c.id: c for c in clients}
    label = {c.id: f"{c.first_name} {c.last_name}" for c in clients}
    found: list[RecipientOut] = []

    phones = db.execute(
        select(ClientPhone)
        .join(ClientPhonePurpose, ClientPhonePurpose.phone_id == ClientPhone.id)
        .where(
            ClientPhone.client_id.in_(by_id),
            ClientPhone.status == "active",
            ClientPhone.whatsapp_ok.is_(True),
            ClientPhonePurpose.purpose_id == purpose.id,
        )
        .order_by(ClientPhone.created_at)
    ).scalars()
    for phone in phones:
        found.append(
            RecipientOut(
                key=f"{phone.client_id}||{phone.number}",
                client_id=phone.client_id,
                client_name=label[phone.client_id],
                name=label[phone.client_id],
                relation="Klient",
                number=phone.number,
            )
        )

    if purpose.key == EMERGENCY_KEY:
        today = berlin_today()
        rows = db.execute(
            select(ClientContact, ContactPerson, ContactRole.name)
            .join(ContactPerson, ContactPerson.id == ClientContact.person_id)
            .join(ContactRole, ContactRole.id == ClientContact.role_id)
            .where(
                ClientContact.client_id.in_(by_id),
                ClientContact.is_emergency.is_(True),
                ClientContact.valid_from <= today,
                or_(ClientContact.valid_until.is_(None), ClientContact.valid_until >= today),
                ContactPerson.is_active.is_(True),
                ContactPerson.whatsapp_ok.is_(True),
                ContactPerson.mobile.is_not(None),
            )
            .order_by(ContactPerson.last_name, ContactPerson.first_name)
        ).all()
        for contact, person, role in rows:
            try:
                number = phone_numbers.normalize(person.mobile)
            except phone_numbers.PhoneError:
                continue
            found.append(
                RecipientOut(
                    key=f"{contact.client_id}|{person.id}|{number}",
                    client_id=contact.client_id,
                    client_name=label[contact.client_id],
                    name=person.display_name,
                    relation=role,
                    number=number,
                    contact_person_id=person.id,
                )
            )

    # Jede Rufnummer nur einmal (z. B. Angehörige zweier Klienten derselben Gruppe)
    unique: dict[str, RecipientOut] = {}
    for r in found:
        unique.setdefault(r.number, r)
    recipients = sorted(unique.values(), key=lambda r: (r.client_name, r.relation != "Klient"))
    reached = {r.client_id for r in found}
    without = [label[c.id] for c in clients if c.id not in reached]
    return recipients, without


def _purpose(db: Session, purpose_id: uuid.UUID) -> PhonePurpose:
    purpose = db.get(PhonePurpose, purpose_id)
    if purpose is None or not purpose.is_active:
        raise HTTPException(422, detail="Der Zweck ist nicht verfügbar.")
    return purpose


@router.post(
    "/messages/preview", response_model=PreviewOut, summary="Empfänger einer Mitteilung ermitteln"
)
def preview(body: PreviewIn, user: Sender, db: DbSession) -> PreviewOut:
    clients, label = _target_clients(db, user, body.target)
    recipients, without = resolve(db, _purpose(db, body.purpose_id), clients)
    return PreviewOut(
        target_label=label, clients=len(clients), recipients=recipients, without=without
    )


# ============================================================================== Versand


class SendIn(BaseModel):
    template_id: uuid.UUID
    params: list[str] = Field(default_factory=list, max_length=10)
    target: Target
    #: Kennungen aus der Vorschau; None = alle ermittelten Empfänger
    selected: list[str] | None = Field(default=None, max_length=5000)


class BatchRecipient(BaseModel):
    client_name: str
    name: str
    number: str
    status: str
    error_code: str | None


class BatchOut(BaseModel):
    id: uuid.UUID
    created_at: datetime
    purpose: str
    template_name: str
    body: str
    target_label: str
    total: int
    counts: dict[str, int]
    recipients: list[BatchRecipient] = []


def _clean_params(template: MessageTemplate, params: list[str]) -> list[str]:
    expected = param_count(template.body)
    cleaned = [p.strip() for p in params]
    if len(cleaned) != expected:
        raise HTTPException(422, detail=f"Die Vorlage braucht {expected} Angabe(n).")
    for value in cleaned:
        # Vorgaben von WhatsApp für Platzhalter: nicht leer, einzeilig, keine langen Leerräume
        if not value or len(value) > 500:
            raise HTTPException(422, detail="Bitte alle Angaben ausfüllen (höchstens 500 Zeichen).")
        if "\n" in value or "\t" in value or "     " in value:
            raise HTTPException(
                422, detail="Angaben dürfen keine Zeilenumbrüche oder langen Leerräume enthalten."
            )
    return cleaned


def render(body: str, params: list[str]) -> str:
    return PLACEHOLDER.sub(lambda m: params[int(m.group(1)) - 1], body)


def _batch_out(db: Session, batch: MessageBatch, with_recipients: bool) -> BatchOut:
    purpose = db.get(PhonePurpose, batch.purpose_id)
    if batch.target_kind == "client":
        client = db.get(Client, batch.target_client_id)
        label = f"{client.first_name} {client.last_name}" if client else "–"
    else:
        group = db.get(CareGroup, batch.target_group_id)
        label = f"Gruppe {group.name}" if group else "–"
    counts = dict.fromkeys(STATUS_RANK, 0)
    for r in batch.recipients:
        counts[r.status] += 1
    recipients: list[BatchRecipient] = []
    if with_recipients:
        names = {
            c.id: f"{c.first_name} {c.last_name}"
            for c in db.execute(
                select(Client).where(Client.id.in_({r.client_id for r in batch.recipients}))
            ).scalars()
        }
        recipients = sorted(
            (
                BatchRecipient(
                    client_name=names.get(r.client_id, "–"),
                    name=r.recipient_name,
                    number=r.number,
                    status=r.status,
                    error_code=r.error_code,
                )
                for r in batch.recipients
            ),
            key=lambda r: (r.client_name, r.name),
        )
    return BatchOut(
        id=batch.id,
        created_at=batch.created_at,
        purpose=purpose.name if purpose else "–",
        template_name=batch.template_name,
        body=batch.body,
        target_label=label,
        total=len(batch.recipients),
        counts=counts,
        recipients=recipients,
    )


def deliver(batch_id: uuid.UUID) -> None:
    """Verschickt die Nachrichten eines Vorgangs nacheinander (läuft nach der Antwort)."""
    with get_sessionmaker()() as db:
        batch = db.get(MessageBatch, batch_id)
        if batch is None:
            return
        template = db.get(MessageTemplate, batch.template_id)
        for recipient in batch.recipients:
            if recipient.status != "queued":
                continue
            try:
                recipient.provider_message_id = whatsapp.send_template(
                    recipient.number, template.whatsapp_name, template.language, list(batch.params)
                )
                recipient.status = "sent"
            except whatsapp.ProviderError as exc:
                recipient.status, recipient.error_code = "failed", exc.code[:100]
            db.commit()


@router.post("/messages", response_model=BatchOut, status_code=201, summary="Mitteilung senden")
def send(body: SendIn, tasks: BackgroundTasks, user: Sender, db: DbSession) -> BatchOut:
    if not whatsapp.enabled():
        raise HTTPException(
            503, detail="Der WhatsApp-Versand ist auf diesem Server nicht eingerichtet."
        )
    template = db.get(MessageTemplate, body.template_id)
    if template is None or not template.is_active:
        raise HTTPException(422, detail="Die Vorlage ist nicht verfügbar.")
    purpose = _purpose(db, template.purpose_id)
    params = _clean_params(template, body.params)
    clients, _label = _target_clients(db, user, body.target)
    recipients, _without = resolve(db, purpose, clients)
    if body.selected is not None:
        wanted = set(body.selected)
        recipients = [r for r in recipients if r.key in wanted]
    if not recipients:
        raise HTTPException(422, detail="Es gibt keine Empfänger für diese Mitteilung.")
    limit = get_settings().message_max_recipients
    if len(recipients) > limit:
        raise HTTPException(422, detail=f"Höchstens {limit} Empfänger je Mitteilung.")

    batch = MessageBatch(
        created_by=user.id,
        purpose_id=purpose.id,
        template_id=template.id,
        template_name=template.name,
        body=render(template.body, params),
        params=params,
        target_kind=body.target.kind,
        target_client_id=body.target.client_id,
        target_group_id=body.target.group_id,
        recipients=[
            MessageRecipient(
                client_id=r.client_id,
                contact_person_id=r.contact_person_id,
                recipient_name=r.name,
                number=r.number,
            )
            for r in recipients
        ],
    )
    db.add(batch)
    db.flush()
    audit.record(
        db,
        "message.sent",
        actor_id=user.id,
        entity="message_batch",
        entity_id=batch.id,
        details={
            "purpose": purpose.key or str(purpose.id),
            "target": body.target.kind,
            "recipients": len(recipients),
        },
    )
    db.commit()
    tasks.add_task(deliver, batch.id)
    return _batch_out(db, batch, with_recipients=True)


@router.get("/messages", response_model=list[BatchOut], summary="Meine gesendeten Mitteilungen")
def my_batches(
    user: Sender, db: DbSession, limit: int = Query(default=30, ge=1, le=100)
) -> list[BatchOut]:
    rows = db.execute(
        select(MessageBatch)
        .where(MessageBatch.created_by == user.id)
        .order_by(MessageBatch.created_at.desc())
        .limit(limit)
    ).scalars()
    return [_batch_out(db, b, with_recipients=False) for b in rows]


@router.get("/messages/{batch_id}", response_model=BatchOut, summary="Mitteilung mit Empfängern")
def get_batch(batch_id: uuid.UUID, user: Sender, db: DbSession) -> BatchOut:
    batch = db.get(MessageBatch, batch_id)
    if batch is None or batch.created_by != user.id:
        raise _not_found()
    return _batch_out(db, batch, with_recipients=True)


# ====================================================================== Rückmeldungen (Meta)


@router.get("/webhooks/whatsapp", summary="Einrichtung der Rückmeldungen durch Meta")
def verify_webhook(
    mode: Annotated[str, Query(alias="hub.mode")] = "",
    token: Annotated[str, Query(alias="hub.verify_token")] = "",
    challenge: Annotated[str, Query(alias="hub.challenge")] = "",
) -> Response:
    expected = get_settings().whatsapp_verify_token
    if not expected or mode != "subscribe" or not hmac.compare_digest(token, expected):
        raise HTTPException(403, detail="Nicht erlaubt.")
    return Response(content=challenge[:200], media_type="text/plain")


@router.post("/webhooks/whatsapp", summary="Zustellstatus von Meta")
async def webhook(request: Request, db: DbSession) -> dict[str, str]:
    """Nimmt nur signierte Meldungen an und wertet ausschließlich den Zustellstatus aus.
    Eingehende Antworten werden nicht gespeichert (Entscheidung dazu steht aus, Nr. 31)."""
    raw = await request.body()
    if len(raw) > 1024 * 1024 or not whatsapp.valid_signature(
        raw, request.headers.get("X-Hub-Signature-256")
    ):
        raise HTTPException(403, detail="Nicht erlaubt.")
    try:
        payload = json.loads(raw)
        statuses = [
            s
            for entry in payload.get("entry", [])
            for change in entry.get("changes", [])
            for s in change.get("value", {}).get("statuses", [])
        ]
    except (ValueError, AttributeError, TypeError):
        raise HTTPException(422, detail="Ungültige Meldung.") from None
    for item in statuses:
        message_id, status = item.get("id"), item.get("status")
        if not isinstance(message_id, str) or status not in STATUS_RANK or status == "queued":
            continue
        recipient = db.execute(
            select(MessageRecipient).where(MessageRecipient.provider_message_id == message_id)
        ).scalar_one_or_none()
        if recipient is None or STATUS_RANK[status] <= STATUS_RANK[recipient.status]:
            continue
        recipient.status = status
        if status == "failed":
            errors = item.get("errors") or [{}]
            code = errors[0].get("code") if isinstance(errors[0], dict) else None
            recipient.error_code = f"meta_{code}" if isinstance(code, int) else "meta_failed"
    db.commit()
    return {"status": "ok"}
