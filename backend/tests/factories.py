"""Synthetische Testdaten – niemals echte Personen (CLAUDE.md)."""

from datetime import timedelta
from itertools import count

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models import (
    AuthSource,
    CareGroup,
    Client,
    ClientAssignment,
    ClientGroupMembership,
    Role,
    User,
    UserGroupMembership,
    UserRole,
    utcnow,
)

PASSWORD = "Test-Passwort-123!"  # noqa: S105
_seq = count(1)

# Hashing einmal vorab – Argon2 ist absichtlich langsam.
_PASSWORD_HASH = hash_password(PASSWORD)


def user(db: Session, username: str | None = None, *roles: Role, active: bool = True) -> User:
    u = User(
        username=username or f"user{next(_seq)}",
        display_name="Test Person",
        auth_source=AuthSource.LOCAL,
        password_hash=_PASSWORD_HASH,
        is_active=active,
        roles=[UserRole(role=r) for r in roles],
    )
    db.add(u)
    db.commit()
    return u


def department(db: Session, name: str = "Werkstatt", active: bool = True):
    from sqlalchemy import select

    from app.models import Department

    existing = db.execute(select(Department).where(Department.name == name)).scalar_one_or_none()
    if existing:
        return existing
    d = Department(name=name, is_active=active)
    db.add(d)
    db.commit()
    return d


def group(db: Session, name: str | None = None, active: bool = True) -> CareGroup:
    g = CareGroup(
        name=name or f"Gruppe {next(_seq)}", department_ref=department(db), is_active=active
    )
    db.add(g)
    db.commit()
    return g


def client(
    db: Session, customer_number: str | None = None, last_name: str = "Meyer", active: bool = True
) -> Client:
    c = Client(
        customer_number=customer_number or f"{next(_seq):05d}",
        first_name="Monika",
        last_name=last_name,
        is_active=active,
    )
    db.add(c)
    db.commit()
    return c


def _validity(expired: bool, future: bool) -> dict:
    now = utcnow()
    if expired:
        return {"valid_from": now - timedelta(days=60), "valid_until": now - timedelta(days=1)}
    if future:
        return {"valid_from": now + timedelta(days=1)}
    return {"valid_from": now - timedelta(minutes=1)}


def user_in_group(db: Session, u: User, g: CareGroup, *, expired=False, future=False) -> None:
    db.add(UserGroupMembership(user_id=u.id, group_id=g.id, **_validity(expired, future)))
    db.commit()


def client_in_group(db: Session, c: Client, g: CareGroup, *, expired=False, future=False) -> None:
    db.add(ClientGroupMembership(client_id=c.id, group_id=g.id, **_validity(expired, future)))
    db.commit()


def assign(db: Session, u: User, c: Client, *, expired=False, future=False) -> None:
    db.add(ClientAssignment(user_id=u.id, client_id=c.id, **_validity(expired, future)))
    db.commit()


def login(http: TestClient, username: str, password: str = PASSWORD) -> str:
    """Meldet an und setzt den CSRF-Header für Folgeanfragen. Gibt das CSRF-Token zurück."""
    response = http.post("/api/auth/login", json={"username": username, "password": password})
    assert response.status_code == 200, response.text
    csrf = response.json()["csrf_token"]
    http.headers["X-CSRF-Token"] = csrf
    return csrf


def category(db: Session, name: str | None = None, active: bool = True):
    from app.models import DocCategory

    c = DocCategory(name=name or f"Kategorie {next(_seq)}", is_active=active)
    db.add(c)
    db.commit()
    return c
