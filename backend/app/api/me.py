"""Angaben zum angemeldeten Benutzer, z. B. eigene Gruppen für die Gruppenauswahl (DOK-004/005)."""

import uuid

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import or_, select

from app.auth.deps import CurrentUser, DbSession, DokuUser
from app.models import CareGroup, User, UserGroupMembership, utcnow

router = APIRouter(prefix="/me", tags=["Anmeldung"])


class MyGroup(BaseModel):
    id: uuid.UUID
    name: str
    department: str


@router.get("/groups", response_model=list[MyGroup], summary="Meine aktiven Gruppen")
def my_groups(user: CurrentUser, db: DbSession) -> list[MyGroup]:
    now = utcnow()
    rows = db.execute(
        select(CareGroup)
        .join(UserGroupMembership, UserGroupMembership.group_id == CareGroup.id)
        .where(
            UserGroupMembership.user_id == user.id,
            UserGroupMembership.valid_from <= now,
            or_(UserGroupMembership.valid_until.is_(None), UserGroupMembership.valid_until > now),
            CareGroup.is_active.is_(True),
        )
        .order_by(CareGroup.name)
        .distinct()
    ).scalars()
    return [MyGroup(id=g.id, name=g.name, department=g.department) for g in rows]


class Colleague(BaseModel):
    id: uuid.UUID
    display_name: str


@router.get("/colleagues", response_model=list[Colleague], summary="Aktive Mitarbeitende (Auswahl)")
def colleagues(user: DokuUser, db: DbSession) -> list[Colleague]:
    """Für „Beteiligte Mitarbeiter“ – nur Anzeigenamen, keine Rollen oder Kontodaten."""
    rows = db.execute(
        select(User.id, User.display_name)
        .where(User.is_active.is_(True), User.id != user.id)
        .order_by(User.display_name)
    ).all()
    return [Colleague(id=r[0], display_name=r[1]) for r in rows]
