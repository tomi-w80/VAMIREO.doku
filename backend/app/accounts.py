"""Zuordnungen eines Benutzers auf andere übertragen („wie Benutzer X einrichten“, Nr. 46).

Kopiert wird nur, was der handelnden Person selbst zusteht, und immer ergänzend – vorhandene
Rollen und Zuordnungen bleiben unverändert. Nicht kopiert werden:
- Administrationsrollen (System-, Organisations-, Verzeichnisadministration) – nur einzeln,
- direkte Klientenzuordnungen (Mitarbeiter/Klient) – meist persönlich (Entscheidung Nr. 46).
"""

import uuid
from dataclasses import dataclass, field

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models import SYS_ROLES, Role, User, UserGroupMembership, UserRole, utcnow
from app.permissions import has_permission

#: Rollen, die nie per Kopie vergeben werden
NOT_COPIED = frozenset({Role.SYSTEM_ADMIN.value, Role.ORG_ADMIN.value, Role.DIRECTORY_ADMIN.value})
PARTS = ("roles", "doku_groups")


@dataclass
class CopyResult:
    user_id: uuid.UUID
    roles: list[str] = field(default_factory=list)
    doku_groups: list[uuid.UUID] = field(default_factory=list)

    @property
    def count(self) -> int:
        return len(self.roles) + len(self.doku_groups)


def allowed_parts(db: Session, actor: User) -> dict[str, bool]:
    """Welche Teile die handelnde Person übertragen darf (AUTH-009: getrennte Zuständigkeiten)."""
    return {
        "roles": Role.SYSTEM_ADMIN.value in actor.role_names,
        "doku_groups": has_permission(db, actor, "groups.manage"),
    }


def _active_groups(db: Session, user_id: uuid.UUID) -> set[uuid.UUID]:
    now = utcnow()
    stmt = select(UserGroupMembership.group_id).where(
        UserGroupMembership.user_id == user_id,
        UserGroupMembership.valid_from <= now,
        or_(UserGroupMembership.valid_until.is_(None), UserGroupMembership.valid_until > now),
    )
    return set(db.execute(stmt).scalars())


def _future_or_active_groups(db: Session, user_id: uuid.UUID) -> set[uuid.UUID]:
    now = utcnow()
    stmt = select(UserGroupMembership.group_id).where(
        UserGroupMembership.user_id == user_id,
        or_(UserGroupMembership.valid_until.is_(None), UserGroupMembership.valid_until > now),
    )
    return set(db.execute(stmt).scalars())


def copy_assignments(
    db: Session,
    actor: User,
    source: User,
    target: User,
    parts: set[str],
    *,
    apply: bool,
) -> CopyResult:
    """Ermittelt (und mit `apply` legt an), was das Ziel zusätzlich bekommt."""
    result = CopyResult(target.id)
    if "roles" in parts and not target.assigned_role_names & SYS_ROLES:
        # Kein fachliches Recht an Administrationskonten (HL-402, TA-A04)
        result.roles = sorted((source.role_names - NOT_COPIED) - target.role_names)
        if apply and result.roles:
            target.roles = list(target.roles) + [
                UserRole(role=r, granted_by=actor.id) for r in result.roles
            ]
    if "doku_groups" in parts:
        result.doku_groups = sorted(
            _active_groups(db, source.id) - _future_or_active_groups(db, target.id), key=str
        )
        if apply:
            now = utcnow()
            db.add_all(
                UserGroupMembership(
                    user_id=target.id, group_id=g, valid_from=now, created_by=actor.id
                )
                for g in result.doku_groups
            )
    return result


# ------------------------------------------------------------ Konto löschen (Nr. 47)

#: Zuordnungen des Kontos selbst – werden beim Löschen mit entfernt
OWN_ROWS = {
    "mail_jobs": "recipient_id",
    "auth_sessions": "user_id",
    "user_roles": "user_id",
    "client_favorites": "user_id",
    "user_group_memberships": "user_id",
    "client_assignments": "user_id",
}
#: Lesbare Gründe, warum ein Konto nicht gelöscht werden kann
WORK_LABELS = {
    "documentations": "Dokumentationen",
    "documentation_versions": "Dokumentationsversionen",
    "documentation_addenda": "Nachträge",
    "documentation_staff": "Teilnahme an Dokumentationen",
    "signatures": "Unterschriften",
    "attachments": "Anhänge",
    "client_notes": "Notizen in Klientenakten",
    "client_documents": "Dokumente in Klientenakten",
    "client_consents": "Einwilligungen",
    "client_contacts": "Kontaktzuordnungen",
    "client_phones": "Rufnummern",
    "client_history": "Änderungen an Klienten",
    "clients": "archivierte Klienten",
    "csv_import_jobs": "CSV-Importe",
    "message_batches": "Mitteilungen",
    "role_permissions": "Rechtevergabe",
    "user_roles": "an andere vergebene Rollen",
    "user_group_memberships": "für andere angelegte Zuordnungen",
    "client_group_memberships": "für andere angelegte Zuordnungen",
    "client_assignments": "für andere angelegte Zuordnungen",
    "app_settings": "Einstellungen der Organisation",
}


def _user_references():  # noqa: ANN202
    """Alle Spalten, die per Fremdschlüssel auf users.id zeigen (auch künftige Tabellen)."""
    from app.db.base import Base

    for table in Base.metadata.sorted_tables:
        for column in table.columns:
            if any(fk.column.table.name == "users" for fk in column.foreign_keys):
                yield table, column


def deletion_blockers(db: Session, user: User) -> dict[str, int]:
    """Was das Konto im Betrieb hinterlassen hat. Leer = darf gelöscht werden.

    Nicht blockierend: die eigenen Rollen, Gruppen- und Klientenzuordnungen, Mail-Aufträge sowie
    Sitzungen und Favoriten; das Prüfprotokoll bleibt ohnehin erhalten.
    """
    from sqlalchemy import func

    found: dict[str, int] = {}
    for table, column in _user_references():
        if table.name == "users":
            continue
        own = OWN_ROWS.get(table.name)
        if own == column.name:
            continue  # die eigene Zuordnung selbst
        stmt = select(func.count()).select_from(table).where(column == user.id)
        if own:
            stmt = stmt.where(table.c[own] != user.id)
        count = db.execute(stmt).scalar_one()
        if count:
            label = WORK_LABELS.get(table.name, table.name)
            found[label] = found.get(label, 0) + count
    return found


def delete_user(db: Session, user: User) -> None:
    """Löscht Konto und eigene Zuordnungen. Vorher `deletion_blockers` prüfen."""
    from sqlalchemy import delete as sql_delete

    for table, column in _user_references():
        # Rollen entfernt die ORM-Kaskade (Beziehung User.roles)
        if OWN_ROWS.get(table.name) == column.name and table.name != "user_roles":
            db.execute(sql_delete(table).where(column == user.id))
    db.flush()
    db.delete(user)
