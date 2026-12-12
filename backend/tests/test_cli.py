from app import cli
from app.core.config import Settings
from tests import factories as f


def test_seed_demo_refused_in_production(monkeypatch):
    prod = Settings(
        environment="production",
        secret_key="Xk3v9QzP2mL7tR8wY4nB6cJ1hF5dG0sA",
        cookie_secure=True,
        malware_scan="clamav",
    )
    monkeypatch.setattr(cli, "get_settings", lambda: prod)
    assert cli.main(["seed-demo"]) == 1


def test_seed_demo_permissions(client, make_client):
    assert cli.main(["seed-demo"]) == 0
    assert cli.main(["seed-demo"]) == 0  # zweimal ausführen ist harmlos

    expected = {
        "anna.beispiel": {"Meyer", "Schulz", "Wolf"},
        "bernd.muster": {"Schulz", "Lehmann"},  # abgelaufene AAP-Zuordnung zählt nicht
        "carla.leitung": {"Meyer", "Schulz", "Lehmann"},
        "demo.admin": set(),
    }
    for username, names in expected.items():
        http = make_client()
        f.login(http, username, cli.DEMO_PASSWORD)
        assert {c["last_name"] for c in http.get("/api/clients").json()} == names, username


def test_create_admin(monkeypatch, client):
    monkeypatch.setattr(cli.getpass, "getpass", lambda prompt="": "Admin-Passwort-123")
    assert cli.main(["create-admin", "Chef", "--name", "Chef Admin"]) == 0
    assert cli.main(["create-admin", "chef"]) == 1  # existiert schon
    me = f.login(client, "chef", "Admin-Passwort-123")
    assert me


def test_create_admin_rejects_short_password(monkeypatch):
    monkeypatch.setattr(cli.getpass, "getpass", lambda prompt="": "kurz")
    assert cli.main(["create-admin", "x"]) == 1


def test_grant_directory_admin(monkeypatch, client):
    """AUTH-006: die erste Verzeichnisadministration wird auf dem Server vergeben."""
    monkeypatch.setattr(cli.getpass, "getpass", lambda prompt="": "Admin-Passwort-123")
    assert cli.main(["create-admin", "chef"]) == 0
    assert cli.main(["grant-directory-admin", "Chef"]) == 0
    assert cli.main(["grant-directory-admin", "chef"]) == 0  # zweimal ist harmlos
    assert cli.main(["grant-directory-admin", "unbekannt"]) == 1
    f.login(client, "chef", "Admin-Passwort-123")
    assert "directory_admin" in client.get("/api/auth/me").json()["roles"]
