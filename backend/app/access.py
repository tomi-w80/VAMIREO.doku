"""Zentrale objektbezogene Zugriffsprüfung (AUTH-001, AUTH-002, AUTH-003, AUTH-010).

Grundsatz **default deny**: Ein Benutzer sieht einen Klienten nur, wenn JETZT
  (a) eine aktive direkte Zuordnung besteht, oder
  (b) Benutzer und Klient JETZT aktiv derselben aktiven Gruppe angehören.

Diese Funktionen sind die einzige Stelle, an der Klientenzugriff entschieden wird.
Listen, Suche, Detail, Export und Dateien müssen sie verwenden.
"""

import uuid
from datetime import datetime

from sqlalchemy import Select, and_, exists, false, or_, select
from sqlalchemy.orm import Session

from app.models import (
    CareGroup,
    Client,
    ClientAssignment,
    ClientGroupMembership,
    User,
    UserGroupMembership,
    utcnow,
)


def _active(model, now: datetime):
    return and_(
        model.valid_from <= now,
        or_(model.valid_until.is_(None), model.valid_until > now),
    )


def accessible_client_condition(user: User, now: datetime | None = None):
    """SQL-Bedingung „Benutzer darf Klient sehen“ – für beliebige Abfragen auf Client."""
    now = now or utcnow()
    if not user.is_active:
        return false()

    direct = exists().where(
        ClientAssignment.client_id == Client.id,
        ClientAssignment.user_id == user.id,
        _active(ClientAssignment, now),
    )
    via_group = exists().where(
        ClientGroupMembership.client_id == Client.id,
        _active(ClientGroupMembership, now),
        CareGroup.id == ClientGroupMembership.group_id,
        CareGroup.is_active.is_(True),
        UserGroupMembership.group_id == ClientGroupMembership.group_id,
        UserGroupMembership.user_id == user.id,
        _active(UserGroupMembership, now),
    )
    return or_(direct, via_group)


def accessible_clients(user: User, now: datetime | None = None) -> Select[tuple[Client]]:
    return select(Client).where(Client.is_active.is_(True), accessible_client_condition(user, now))


def get_accessible_client(db: Session, user: User, client_id: uuid.UUID) -> Client | None:
    """Liefert den Klienten oder None. Aufrufer antworten bei None mit 404 –
    so ist nicht unterscheidbar, ob die ID existiert (AT-01, Enumerationsschutz)."""
    stmt = accessible_clients(user).where(Client.id == client_id)
    return db.execute(stmt).scalar_one_or_none()


def client_for_record(db: Session, user: User, client_id: uuid.UUID) -> Client | None:
    """Klientenakte: Zugriff wie Klientenansicht; die Organisationsadministration darf die
    Akten aller Klienten pflegen (Entscheidung offene Frage Nr. 10)."""
    if "org_admin" in user.role_names:
        return db.get(Client, client_id)
    return get_accessible_client(db, user, client_id)
