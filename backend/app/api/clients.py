"""Klienten aus Sicht der Mitarbeitenden – nur berechtigte Klienten (AUTH-002, AUTH-010, GR-001)."""

import uuid
from datetime import date, timedelta
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Response, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict
from sqlalchemy import exists, func, or_, select

from app.access import accessible_clients, get_accessible_client
from app.api.admin_clients import photo_response
from app.auth.deps import CurrentUser, DbSession
from app.documentation.service import berlin_today
from app.models import (
    CareGroup,
    Client,
    ClientAssignment,
    ClientDocument,
    ClientFavorite,
    ClientGroupMembership,
    DocStatus,
    Documentation,
    DocumentationParticipant,
    User,
    utcnow,
)

router = APIRouter(prefix="/clients", tags=["Klienten"])


class ClientOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    customer_number: str
    first_name: str
    last_name: str
    birth_date: date | None
    department: str | None


class ClientDetail(ClientOut):
    birth_place: str | None
    entry_date: date | None
    salutation: str | None = None
    street: str | None = None
    house_number: str | None = None
    postal_code: str | None = None
    city: str | None = None
    district: str | None = None
    contract_start: date | None = None
    personnel_number: str | None = None
    has_photo: bool = False
    groups: list[str] = []
    # Direkt zugeordnete Mitarbeitende (Bezugsbetreuung) – nur Anzeigenamen
    assigned_staff: list[str] = []


def _escape_like(term: str) -> str:
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


@router.get("", response_model=list[ClientOut], summary="Meine Klienten (mit Suche)")
def list_clients(
    user: CurrentUser,
    db: DbSession,
    q: str | None = Query(default=None, max_length=100, description="Name oder Kundennummer"),
    group_id: Annotated[uuid.UUID | None, Query(description="Nur Klienten dieser Gruppe")] = None,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> list[Client]:
    stmt = accessible_clients(user)
    if group_id:
        now = utcnow()
        stmt = stmt.where(
            exists().where(
                ClientGroupMembership.client_id == Client.id,
                ClientGroupMembership.group_id == group_id,
                ClientGroupMembership.valid_from <= now,
                or_(
                    ClientGroupMembership.valid_until.is_(None),
                    ClientGroupMembership.valid_until > now,
                ),
            )
        )
    if q and q.strip():
        pattern = f"%{_escape_like(q.strip())}%"
        stmt = stmt.where(
            or_(
                Client.last_name.ilike(pattern, escape="\\"),
                Client.first_name.ilike(pattern, escape="\\"),
                Client.customer_number.ilike(pattern, escape="\\"),
            )
        )
    stmt = stmt.order_by(Client.last_name, Client.first_name).limit(limit).offset(offset)
    return list(db.execute(stmt).scalars())


# ------------------------------------------------------------ Übersicht „Meine Klienten“

REVIEW_WINDOW_DAYS = 14  # wie in der Klientenakte: Wiedervorlage gilt 14 Tage vorher als fällig
BIRTHDAY_AHEAD_DAYS = 14
BIRTHDAY_BACK_DAYS = 7
OVERVIEW_LIMIT = 2000


class GroupRef(BaseModel):
    id: uuid.UUID
    name: str


class Birthday(BaseModel):
    #: Datum des Geburtstags in diesem Zeitraum
    date: date
    #: Tage bis dahin; 0 = heute, negativ = liegt zurück
    days: int
    #: Alter, das an diesem Tag erreicht wird bzw. wurde
    age: int


class ClientCard(ClientOut):
    #: Kennung des Profilfotos für die Bildadresse; None = kein Foto
    photo_version: str | None
    favorite: bool
    groups: list[GroupRef]
    #: Datum der letzten abgeschlossenen Dokumentation zu diesem Klienten
    last_documentation: date | None
    #: Dokumente der Akte mit fälliger Wiedervorlage oder abgelaufener Gültigkeit
    due_documents: int
    #: eigene, noch nicht abgeschlossene Dokumentationen zu diesem Klienten
    open_drafts: int
    birthday: Birthday | None


class ClientOverview(BaseModel):
    clients: list[ClientCard]
    groups: list[GroupRef]


def birthday_window(birth: date | None, today: date) -> Birthday | None:
    """Geburtstag in den nächsten 14 oder den vergangenen 7 Tagen (29.2. → 28.2. außer im
    Schaltjahr)."""
    if birth is None:
        return None
    for year in (today.year - 1, today.year, today.year + 1):
        try:
            occurrence = birth.replace(year=year)
        except ValueError:  # 29. Februar in einem Jahr ohne Schalttag
            occurrence = date(year, 2, 28)
        days = (occurrence - today).days
        if -BIRTHDAY_BACK_DAYS <= days <= BIRTHDAY_AHEAD_DAYS and year > birth.year:
            return Birthday(date=occurrence, days=days, age=year - birth.year)
    return None


@router.get(
    "/overview",
    response_model=ClientOverview,
    summary="Meine Klienten mit Favoriten, Fälligkeiten und Geburtstagen",
)
def overview(user: CurrentUser, db: DbSession) -> ClientOverview:
    """Alle Angaben für die Seite „Meine Klienten“ in wenigen Abfragen – ausschließlich für
    Klienten, auf die der Benutzer Zugriff hat (AUTH-002, AUTH-010)."""
    clients = list(
        db.execute(
            accessible_clients(user)
            .order_by(Client.last_name, Client.first_name)
            .limit(OVERVIEW_LIMIT)
        ).scalars()
    )
    ids = [c.id for c in clients]
    if not ids:
        return ClientOverview(clients=[], groups=[])
    now, today = utcnow(), berlin_today()

    favorites = set(
        db.execute(
            select(ClientFavorite.client_id).where(
                ClientFavorite.user_id == user.id, ClientFavorite.client_id.in_(ids)
            )
        ).scalars()
    )
    groups: dict[uuid.UUID, list[GroupRef]] = {}
    for client_id, group_id, name in db.execute(
        select(ClientGroupMembership.client_id, CareGroup.id, CareGroup.name)
        .join(CareGroup, CareGroup.id == ClientGroupMembership.group_id)
        .where(
            ClientGroupMembership.client_id.in_(ids),
            CareGroup.is_active.is_(True),
            ClientGroupMembership.valid_from <= now,
            or_(
                ClientGroupMembership.valid_until.is_(None),
                ClientGroupMembership.valid_until > now,
            ),
        )
        .order_by(CareGroup.name)
    ):
        refs = groups.setdefault(client_id, [])
        if all(r.id != group_id for r in refs):
            refs.append(GroupRef(id=group_id, name=name))

    last_doc = dict(
        db.execute(
            select(DocumentationParticipant.client_id, func.max(Documentation.service_date))
            .join(Documentation, Documentation.id == DocumentationParticipant.documentation_id)
            .where(
                DocumentationParticipant.client_id.in_(ids),
                Documentation.status != DocStatus.DRAFT,
            )
            .group_by(DocumentationParticipant.client_id)
        ).all()
    )
    drafts = dict(
        db.execute(
            select(DocumentationParticipant.client_id, func.count(Documentation.id.distinct()))
            .join(Documentation, Documentation.id == DocumentationParticipant.documentation_id)
            .where(
                DocumentationParticipant.client_id.in_(ids),
                Documentation.status == DocStatus.DRAFT,
                Documentation.author_id == user.id,
            )
            .group_by(DocumentationParticipant.client_id)
        ).all()
    )
    due = dict(
        db.execute(
            select(ClientDocument.client_id, func.count(ClientDocument.id))
            .where(
                ClientDocument.client_id.in_(ids),
                ClientDocument.status == "active",
                or_(
                    ClientDocument.review_on <= today + timedelta(days=REVIEW_WINDOW_DAYS),
                    ClientDocument.valid_until < today,
                ),
            )
            .group_by(ClientDocument.client_id)
        ).all()
    )

    cards = [
        ClientCard(
            id=c.id,
            customer_number=c.customer_number,
            first_name=c.first_name,
            last_name=c.last_name,
            birth_date=c.birth_date,
            department=c.department,
            photo_version=(
                str(int(c.photo_updated_at.timestamp()))
                if c.photo_file and c.photo_updated_at
                else None
            ),
            favorite=c.id in favorites,
            groups=groups.get(c.id, []),
            last_documentation=last_doc.get(c.id),
            due_documents=due.get(c.id, 0),
            open_drafts=drafts.get(c.id, 0),
            birthday=birthday_window(c.birth_date, today),
        )
        for c in clients
    ]
    all_groups = {g.id: g for refs in groups.values() for g in refs}
    return ClientOverview(
        clients=cards, groups=sorted(all_groups.values(), key=lambda g: g.name.lower())
    )


def _accessible_or_404(db: DbSession, user: CurrentUser, client_id: uuid.UUID) -> Client:
    client = get_accessible_client(db, user, client_id)
    if client is None:
        # 404 statt 403: verrät nicht, ob die ID existiert (AT-01)
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Nicht gefunden.")
    return client


@router.get("/{client_id}", response_model=ClientDetail, summary="Klient anzeigen (KL-003)")
def get_client(client_id: uuid.UUID, user: CurrentUser, db: DbSession) -> ClientDetail:
    client = _accessible_or_404(db, user, client_id)
    now = utcnow()
    out = ClientDetail.model_validate(client)
    out.has_photo = client.photo_file is not None
    out.groups = list(
        db.execute(
            select(CareGroup.name)
            .join(ClientGroupMembership, ClientGroupMembership.group_id == CareGroup.id)
            .where(
                ClientGroupMembership.client_id == client.id,
                CareGroup.is_active.is_(True),
                ClientGroupMembership.valid_from <= now,
                or_(
                    ClientGroupMembership.valid_until.is_(None),
                    ClientGroupMembership.valid_until > now,
                ),
            )
            .order_by(CareGroup.name)
        ).scalars()
    )
    out.assigned_staff = list(
        db.execute(
            select(User.display_name)
            .join(ClientAssignment, ClientAssignment.user_id == User.id)
            .where(
                ClientAssignment.client_id == client.id,
                User.is_active.is_(True),
                ClientAssignment.valid_from <= now,
                or_(ClientAssignment.valid_until.is_(None), ClientAssignment.valid_until > now),
            )
            .order_by(User.display_name)
        ).scalars()
    )
    return out


@router.get("/{client_id}/photo", summary="Profilfoto (nur für berechtigte Mitarbeitende)")
def get_photo(client_id: uuid.UUID, user: CurrentUser, db: DbSession) -> FileResponse:
    # AUTH-010: gleiche Zugriffsprüfung wie für die Detailansicht
    return photo_response(_accessible_or_404(db, user, client_id))


@router.put("/{client_id}/favorite", status_code=204, summary="Als Favorit merken")
def add_favorite(client_id: uuid.UUID, user: CurrentUser, db: DbSession) -> Response:
    client = _accessible_or_404(db, user, client_id)
    if db.get(ClientFavorite, (user.id, client.id)) is None:
        db.add(ClientFavorite(user_id=user.id, client_id=client.id))
        db.commit()
    return Response(status_code=204)


@router.delete("/{client_id}/favorite", status_code=204, summary="Favorit entfernen")
def remove_favorite(client_id: uuid.UUID, user: CurrentUser, db: DbSession) -> Response:
    # Entfernen geht auch ohne aktuellen Zugriff – es betrifft nur die eigene Merkliste.
    favorite = db.get(ClientFavorite, (user.id, client_id))
    if favorite is not None:
        db.delete(favorite)
        db.commit()
    return Response(status_code=204)
