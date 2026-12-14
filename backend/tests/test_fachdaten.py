"""0.5.5: Fachdaten entfernen, Einstellungen behalten (Nr. 77).

Ausgangslage wie auf dem Server nach der Probeinstallation: Demodaten, echte Konten mit Rollen
und Gruppen, Einstellungen in sys. Alle Namen sind synthetisch.
"""

from pathlib import Path

import pytest
from sqlalchemy import func, select, text

from app import cli, fachdaten
from app.core.config import get_settings
from app.models import (
    AppSetting,
    AuditEvent,
    CareGroup,
    Client,
    Department,
    Documentation,
    Role,
    User,
    UserGroupMembership,
    UserRole,
)
from tests import factories as f


def _files() -> Path:
    return Path(get_settings().files_dir)


def _put(folder: str, name: str) -> Path:
    path = _files() / folder / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"synthetisch")
    return path


def _probeinstallation(db):  # noqa: ANN001, ANN202
    assert cli.seed_demo() == 0
    db.expire_all()
    demo_admin = db.execute(select(User).where(User.username == "demo.admin")).scalar_one()
    # Echtes Konto, dessen Rolle die Demo-Administration vergeben hat
    echt = f.user(db, "echt.leitung", Role.LEAD)
    echt.roles[0].granted_by = demo_admin.id
    tischlerei = db.execute(select(CareGroup).where(CareGroup.name == "Tischlerei")).scalar_one()
    f.user_in_group(db, echt, tischlerei)
    echt.avatar_file = "avatar-echt.jpg"
    db.add(AppSetting(key="org_name", value="Musterhilfe gGmbH", updated_by=demo_admin.id))
    meyer = db.execute(select(Client).where(Client.last_name == "Meyer")).scalar_one()
    meyer.photo_file = "foto-meyer.jpg"
    db.commit()
    files = {
        "anhang": _put("attachments", "a" * 32 + ".bin"),
        "unterschrift": _put("signatures", "s" * 32 + ".png"),
        "foto": _put("photos", "foto-meyer.jpg"),
        "avatar": _put("photos", "avatar-echt.jpg"),
        "logo": _put("organization", "logo.png"),
    }
    return echt, files


def test_preview_changes_nothing(db, capsys):
    _probeinstallation(db)
    before = db.execute(select(func.count()).select_from(Client)).scalar_one()
    assert cli.main(["fachdaten-entfernen"]) == 0
    out = capsys.readouterr().out
    assert "nichts geändert" in out and "demo.admin" in out
    db.expire_all()
    assert db.execute(select(func.count()).select_from(Client)).scalar_one() == before > 0
    assert db.execute(select(User).where(User.username == "anna.beispiel")).first() is not None


def test_removes_client_data_and_demo_accounts_keeps_settings(db, client, capsys):
    echt, files = _probeinstallation(db)
    groups = db.execute(select(func.count()).select_from(CareGroup)).scalar_one()
    departments = db.execute(select(func.count()).select_from(Department)).scalar_one()
    db.commit()  # Lesetransaktion beenden, sonst wartet TRUNCATE auf PostgreSQL

    assert cli.main(["fachdaten-entfernen", "--ja"]) == 0
    out = capsys.readouterr().out
    assert (
        "Demokonten gelöscht: anna.beispiel, bernd.muster, carla.leitung, demo.admin, olga.orga"
        in out
    )
    db.expire_all()

    # Fachdaten weg – in allen Tabellen
    for table in fachdaten._ordered_tables():
        assert db.execute(select(func.count()).select_from(table)).scalar_one() == 0, table.name
    assert not files["anhang"].exists() and not files["unterschrift"].exists()
    assert not files["foto"].exists()
    # Demokonten mit bekanntem Passwort weg, Anmeldung nicht mehr möglich
    left = db.execute(select(User.username).where(User.username.in_(fachdaten.DEMO_USERNAMES)))
    assert left.scalars().all() == []
    response = client.post(
        "/api/auth/login", json={"username": "anna.beispiel", "password": cli.DEMO_PASSWORD}
    )
    assert response.status_code == 401

    # Erhalten: echtes Konto mit Rolle, Gruppe und Profilbild, Einstellungen, Kataloge, Logo
    user = db.execute(select(User).where(User.username == "echt.leitung")).scalar_one()
    assert user.role_names == {Role.LEAD.value}
    assert (
        db.execute(select(UserRole.granted_by).where(UserRole.user_id == user.id)).scalar_one()
        is None
    )
    assert (
        db.execute(
            select(func.count())
            .select_from(UserGroupMembership)
            .where(UserGroupMembership.user_id == user.id)
        ).scalar_one()
        == 1
    )
    setting = db.get(AppSetting, "org_name")
    assert setting.value == "Musterhilfe gGmbH" and setting.updated_by is None
    assert db.execute(select(func.count()).select_from(CareGroup)).scalar_one() == groups
    assert db.execute(select(func.count()).select_from(Department)).scalar_one() == departments
    assert files["avatar"].exists() and files["logo"].exists()

    # Protokoll: ein Eintrag mit Zahlen, ohne Namen
    event = db.execute(
        select(AuditEvent).where(AuditEvent.action == "fachdaten.removed")
    ).scalar_one()
    assert event.details["rows"]["clients"] > 0 and event.details["demo_deleted"] == 5
    assert "Meyer" not in str(event.details) and "anna" not in str(event.details)
    # frühere Protokolleinträge bleiben
    assert (
        db.execute(
            select(func.count()).select_from(AuditEvent).where(AuditEvent.action == "demo.seeded")
        ).scalar_one()
        == 1
    )

    # Zweiter Lauf ist harmlos
    db.commit()
    assert cli.main(["fachdaten-entfernen", "--ja"]) == 0


def test_demo_account_with_remaining_reference_is_locked_not_deleted(db, capsys, monkeypatch):
    """Bleibt ein zwingender Verweis auf ein Demokonto (künftige Tabelle), wird das Konto
    unbrauchbar gemacht statt gelöscht."""
    _probeinstallation(db)
    olga_id = db.execute(select(User.id).where(User.username == "olga.orga")).scalar_one()
    original = fachdaten.accounts.deletion_blockers
    monkeypatch.setattr(
        fachdaten.accounts,
        "deletion_blockers",
        lambda db_, u: {"Test": 1} if u.id == olga_id else original(db_, u),
    )
    db.commit()
    assert cli.main(["fachdaten-entfernen", "--ja"]) == 0
    assert "gesperrt (Verweise vorhanden): olga.orga" in capsys.readouterr().out
    db.expire_all()
    olga = db.get(User, olga_id)
    assert olga is not None and not olga.is_active and olga.password_hash is None
    assert olga.roles == [] and olga.mfa_secret_enc is None


def test_demo_usernames_match_seed(db):
    assert cli.seed_demo() == 0
    names = db.execute(select(User.username)).scalars().all()
    assert set(fachdaten.DEMO_USERNAMES) <= set(names)
    assert db.execute(select(func.count()).select_from(Documentation)).scalar_one() > 0


def test_busy_database_aborts_without_changes(db, capsys):
    """Hält eine laufende Anfrage eine Sperre länger als die Wartezeit, bricht der Befehl ab
    und ändert nichts (nur PostgreSQL; SQLite kennt kein TRUNCATE)."""
    if db.get_bind().dialect.name != "postgresql":
        pytest.skip("nur PostgreSQL")
    _probeinstallation(db)
    before = db.execute(select(func.count()).select_from(Client)).scalar_one()
    # Diese Sitzung bleibt mit einer Lesesperre auf clients offen, wie eine laufende Anfrage.
    db.execute(text("LOCK TABLE clients IN ACCESS SHARE MODE"))
    fachdaten.LOCK_TIMEOUT_S, saved = 1, fachdaten.LOCK_TIMEOUT_S
    try:
        assert cli.main(["fachdaten-entfernen", "--ja"]) == 1
    finally:
        fachdaten.LOCK_TIMEOUT_S = saved
    assert "nichts geändert" in capsys.readouterr().err
    db.rollback()
    assert db.execute(select(func.count()).select_from(Client)).scalar_one() == before > 0
    assert db.execute(select(User).where(User.username == "anna.beispiel")).first() is not None
