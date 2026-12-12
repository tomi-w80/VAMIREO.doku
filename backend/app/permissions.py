"""Konfigurierbare Rechte je Rolle (Entscheidung Nr. 26, AUTH-009).

Die Organisationsadministration vergibt unter sys → „Rollen & Rechte“ per Häkchen,
welche Rolle welche Aktion ausführen darf. Der Server prüft jede Aktion gegen die Tabelle
``role_permissions`` (default deny); die Oberfläche blendet nur passend ein und aus.

Bewusst **nicht** konfigurierbar:
- *welche* Klienten jemand sieht – das regeln allein Gruppen- und Direktzuordnungen (AUTH-002);
- die Sys-Punkte Benutzer, Rollen und Rechte, Organisation, Verzeichnisdienst, E-Mail-Versand,
  Einstellungen und Audit-Protokoll: fest Systemadministration, nur lokale Konten mit
  Zwei-Faktor (HL-402, Nr. 26 geändert am 12.12.2026);
- die Grundrechte der Dokumentation (Entscheidungen Nr. 16/17).

Vergeben werden nur fachliche Rechte an die doku-Rollen; die Systemadministration kann sich
damit selbst keine Rechte geben (TA-A04).

Neue Rechte: hier eintragen **und** per Alembic-Migration mit ihren Standardrollen befüllen.
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.deps import CurrentUser, DbSession
from app.models import Role, RolePermission, User

STAFF, LEAD, ORG = Role.STAFF.value, Role.LEAD.value, Role.ORG_ADMIN.value
#: Rollen, die in der Übersicht als Spalten erscheinen (feste Rollen, Entscheidung Nr. 26).
CONFIGURABLE_ROLES: tuple[str, ...] = (STAFF, LEAD, ORG)
ALL = frozenset({STAFF, LEAD, ORG})
ORG_ONLY = frozenset({ORG})


@dataclass(frozen=True)
class Permission:
    key: str
    area: str
    label: str
    defaults: frozenset[str]
    #: Rollen, denen das Recht überhaupt gegeben werden darf. Rechte mit Zugriff auf
    #: **alle** Klienten bleiben der Organisationsadministration vorbehalten (Nr. 11, AUTH-002).
    assignable: frozenset[str] = ALL
    hint: str | None = None


ORG_WIDE_HINT = "betrifft alle Klienten – nur Organisationsadministration"

PERMISSIONS: tuple[Permission, ...] = (
    # ---------------------------------------------------------- Dokumentation
    Permission(
        "speech.use",
        "Dokumentation",
        "Spracherfassung (Diktat) in Textfeldern nutzen",
        ALL,
        hint="Verarbeitung nur auf dem eigenen Server; Aufnahmen werden nicht gespeichert",
    ),
    # ----------------------------------------------------------- Mitteilungen
    Permission(
        "messages.send",
        "Mitteilungen",
        "Mitteilungen (WhatsApp) an Klienten und Notfallkontakte senden",
        ALL,
        hint="nur für Klienten mit Zugriff; Versand über Meta/WhatsApp (ADR 0006)",
    ),
    Permission(
        "messages.templates.manage",
        "Mitteilungen",
        "Nachrichtenvorlagen pflegen",
        frozenset({LEAD, ORG}),
    ),
    Permission(
        "phone_purposes.manage",
        "Mitteilungen",
        "Rufnummernzwecke pflegen",
        frozenset({LEAD, ORG}),
    ),
    # ----------------------------------------------------------- Klientenakte
    Permission("record.notes.edit", "Klientenakte", "Wichtige Hinweise pflegen", ALL),
    Permission("record.phones.edit", "Klientenakte", "Telefonnummern pflegen", ALL),
    Permission("record.contacts.assign", "Klientenakte", "Kontakte zuordnen und beenden", ALL),
    Permission("record.documents.edit", "Klientenakte", "Dokumente hochladen und bearbeiten", ALL),
    Permission(
        "record.documents.archive",
        "Klientenakte",
        "Dokumente archivieren und wiederherstellen",
        frozenset({LEAD, ORG}),
    ),
    Permission(
        "record.consents.edit", "Klientenakte", "Einwilligungen erfassen und widerrufen", ALL
    ),
    # ---------------------------------------------------------------- Kontakte
    Permission("contacts.read", "Kontakte", "Kontaktpersonen ansehen (mit Kontaktdaten)", ALL),
    Permission("contacts.edit", "Kontakte", "Kontaktpersonen anlegen und ändern", ALL),
    Permission(
        "contacts.archive",
        "Kontakte",
        "Kontaktpersonen archivieren und reaktivieren",
        frozenset({LEAD, ORG}),
    ),
    Permission("contact_roles.manage", "Kontakte", "Kontaktrollen pflegen", frozenset({LEAD, ORG})),
    # ---------------------------------------------------------------- Kataloge
    Permission(
        "client_doc_types.manage", "Kataloge", "Dokumentarten pflegen", frozenset({LEAD, ORG})
    ),
    Permission(
        "consent_purposes.manage",
        "Kataloge",
        "Einwilligungszwecke pflegen",
        frozenset({LEAD, ORG}),
    ),
    Permission("doc_categories.manage", "Kataloge", "Doku-Kategorien pflegen", ORG_ONLY),
    Permission("departments.manage", "Kataloge", "Fachbereiche pflegen", ORG_ONLY),
    # ---------------------------------------------------- Klienten & Gruppen
    Permission(
        "clients.manage",
        "Klienten & Gruppen",
        "Klientenstammdaten, Profilfotos, Archiv",
        ORG_ONLY,
        assignable=ORG_ONLY,
        hint=ORG_WIDE_HINT,
    ),
    Permission(
        "clients.csv",
        "Klienten & Gruppen",
        "CSV-Import und -Export",
        ORG_ONLY,
        assignable=ORG_ONLY,
        hint=ORG_WIDE_HINT,
    ),
    Permission(
        "groups.manage",
        "Klienten & Gruppen",
        "Gruppen und Zuordnungen",
        ORG_ONLY,
        assignable=ORG_ONLY,
        hint=ORG_WIDE_HINT,
    ),
)

BY_KEY: dict[str, Permission] = {p.key: p for p in PERMISSIONS}


def default_grants() -> set[tuple[str, str]]:
    """(Rolle, Recht) gemäß den bisherigen Entscheidungen Nr. 22–25."""
    return {(role, p.key) for p in PERMISSIONS for role in p.defaults}


def seed_defaults(db: Session) -> bool:
    """Standardrechte eintragen, falls die Tabelle leer ist (Tests, Neuinstallation)."""
    if db.execute(select(RolePermission.role).limit(1)).first():
        return False
    db.add_all(RolePermission(role=r, permission=k) for r, k in sorted(default_grants()))
    db.commit()
    return True


def current_grants(db: Session) -> set[tuple[str, str]]:
    rows = db.execute(select(RolePermission.role, RolePermission.permission)).all()
    return {(r, k) for r, k in rows if k in BY_KEY}


def permissions_of(db: Session, user: User) -> set[str]:
    roles = user.role_names
    if not roles:
        return set()
    rows = db.execute(
        select(RolePermission.permission).where(RolePermission.role.in_(roles))
    ).scalars()
    return {k for k in rows if k in BY_KEY}


def has_permission(db: Session, user: User, key: str) -> bool:
    if key not in BY_KEY:  # Tippfehler im Code dürfen nie Rechte gewähren
        raise ValueError(f"Unbekanntes Recht: {key}")
    return key in permissions_of(db, user)


def require_permission(*keys: str) -> Callable[..., User]:
    """Abhängigkeit: mindestens eines der Rechte ist nötig (default deny, 403)."""
    for key in keys:
        if key not in BY_KEY:
            raise ValueError(f"Unbekanntes Recht: {key}")

    def checker(user: CurrentUser, db: DbSession) -> User:
        if not permissions_of(db, user) & set(keys):
            raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Keine Berechtigung.")
        return user

    return checker


def Perm(*keys: str):  # noqa: N802 – liest sich an den Endpunkten wie ein Typ
    return Annotated[User, Depends(require_permission(*keys))]


def check(db: Session, user: User, key: str, what: str) -> None:
    """Prüfung innerhalb eines Endpunkts mit verständlicher Meldung."""
    if not has_permission(db, user, key):
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail=f"{what}: keine Berechtigung.")
