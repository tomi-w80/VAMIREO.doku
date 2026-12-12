"""Übernahme der Testdaten aus VAMIREO 0.37.5 (HL-301, HL-303–HL-306).

Die Tests bauen aus synthetischen Demodaten ein Paket wie ``scripts/export-from-vamireo`` (COPY-
Blöcke im Format von ``pg_dump --data-only``, Dateiordner, manifest.json), setzen die Datenbank auf
den Stand einer Neuinstallation zurück und spielen das Paket ein. Den Weg mit dem echten
``pg_dump`` prüft der Probelauf in der CI (HL-307).
"""

import io
import json
import shutil
import tarfile
from pathlib import Path

import pytest
from sqlalchemy import text

from app import cli, uebernahme
from app.core.config import get_settings
from app.permissions import PERMISSIONS, seed_defaults
from tests import factories as f
from tests.conftest import BACKEND_DIR, IS_POSTGRES

pg = pytest.mark.skipif(not IS_POSTGRES, reason="COPY und Transaktion nur mit PostgreSQL")

ERP_ROLE = "erp_admin"
NEW_PERMISSION = PERMISSIONS[-1].key  # gilt im Test als „neu seit 0.37.5“


def files_dir() -> Path:
    return Path(get_settings().files_dir)


def _seed_source(engine) -> None:
    """Demodaten wie im Handbuch plus Reste von erp/project, wie sie in der Quelle liegen."""
    # Dateiablage ist für alle Tests gemeinsam: Reste anderer Tests nicht mit ausführen
    for folder in uebernahme.FILE_DIRS:
        shutil.rmtree(files_dir() / folder, ignore_errors=True)
    assert cli.seed_demo() == 0
    with engine.begin() as conn:
        uid = conn.execute(text("SELECT id FROM users ORDER BY username LIMIT 1")).scalar_one()
        conn.execute(
            text("INSERT INTO user_roles (user_id, role, granted_at) VALUES (:u, :r, now())"),
            {"u": uid, "r": ERP_ROLE},
        )
        conn.execute(
            text(
                "INSERT INTO role_permissions (role, permission, granted_at) VALUES "
                "(:r, 'erp.items.read', now()), ('staff', 'project.read', now())"
            ),
            {"r": ERP_ROLE},
        )
        for action in ("erp.stock.posted", "project.task.created", "client.created"):
            conn.execute(
                text(
                    "INSERT INTO audit_events (id, occurred_at, action) "
                    "VALUES (gen_random_uuid(), now(), :a)"
                ),
                {"a": action},
            )
        conn.execute(
            text(
                "INSERT INTO app_settings (key, value, updated_at) VALUES "
                "('org_name', 'Beispiel-Werkstatt (synthetisch)', now()), "
                "('announced_version', '0.37.5', now()), ('worker_seen', '2026-12-01', now())"
            )
        )
    for folder, name, data in (
        ("photos", "a1.jpg", b"foto"),
        ("attachments", "2026/b2.pdf", b"%PDF-anhang"),
        ("signatures", "c3.png", b"unterschrift"),
    ):
        path = files_dir() / folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


def _dump(engine, package: Path, *, revision: str = "0042", skip_permission: str = "") -> None:
    """Paket aus der aktuellen Datenbank, im Aufbau wie die Ausfuhr der Quelle."""
    package.mkdir()
    counts = {}
    raw = engine.raw_connection()
    try:
        cur = raw.driver_connection.cursor()
        with (package / "daten.sql").open("w", encoding="utf-8") as out:
            out.write("-- PostgreSQL database dump\n\\restrict abc\nSET statement_timeout = 0;\n")
            for name in (*uebernahme.TABLES, "alembic_version"):
                cols = [
                    r[0]
                    for r in cur.execute(
                        "SELECT column_name FROM information_schema.columns WHERE "
                        "table_schema = 'public' AND table_name = %s ORDER BY ordinal_position",
                        (name,),
                    )
                ]
                where = (
                    f"WHERE permission <> '{skip_permission}'"
                    if (name == "role_permissions" and skip_permission)
                    else ""
                )
                query = f"SELECT {', '.join(cols)} FROM public.{name} {where}"
                if name == "alembic_version":
                    query = f"SELECT '{revision}'::varchar"
                buf = io.BytesIO()
                with cur.copy(f"COPY ({query}) TO STDOUT") as cp:
                    for chunk in cp:
                        buf.write(bytes(chunk))
                rows = buf.getvalue().decode()
                counts[name] = rows.count("\n")
                out.write(f"\nCOPY public.{name} ({', '.join(cols)}) FROM stdin;\n{rows}\\.\n")
    finally:
        raw.close()
    entries = {}
    for folder in uebernahme.FILE_DIRS:
        src = files_dir() / folder
        if src.is_dir():
            shutil.copytree(src, package / "dateien" / folder)
        entries[folder] = uebernahme.scan(package / "dateien" / folder)
    counts.pop("alembic_version")
    manifest = {
        "format": uebernahme.FORMAT,
        "alembic": revision,
        "tabellen": counts,
        "dateien": entries,
    }
    (package / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")


def _fresh_target(engine) -> None:
    """Zustand nach Installation: Kataloge und Standardrechte, Startereignis, keine doku-Daten."""
    with engine.begin() as conn:
        names = ", ".join(uebernahme.TABLES)
        conn.execute(text(f"TRUNCATE {names} CASCADE"))
        conn.execute(
            text(
                "INSERT INTO contact_roles (id, name, is_active, created_at, updated_at) "
                "VALUES (gen_random_uuid(), 'Neuinstallation', true, now(), now())"
            )
        )
        conn.execute(
            text(
                "INSERT INTO app_settings (key, value, updated_at) "
                "VALUES ('announced_version', '0.2.0', now())"
            )
        )
        conn.execute(
            text(
                "INSERT INTO audit_events (id, occurred_at, action) "
                "VALUES (gen_random_uuid(), now(), 'version.announced')"
            )
        )
    from app.db.session import get_sessionmaker

    session = get_sessionmaker()()
    seed_defaults(session)
    session.close()
    for folder in uebernahme.FILE_DIRS:
        shutil.rmtree(files_dir() / folder, ignore_errors=True)


@pytest.fixture
def package(engine, tmp_path):
    _seed_source(engine)
    pkg = tmp_path / "paket"
    _dump(engine, pkg)
    _fresh_target(engine)
    yield pkg
    for folder in uebernahme.FILE_DIRS:
        shutil.rmtree(files_dir() / folder, ignore_errors=True)


def scalar(engine, sql, **params):
    with engine.connect() as conn:
        return conn.execute(text(sql), params).scalar()


def test_table_list_matches_export_script():
    """Ausfuhr (scripts/) und Einspielen nutzen dieselbe Tabellenliste (HL-301, HL-302)."""
    path = BACKEND_DIR.parent / "scripts" / "uebernahme-tabellen.txt"
    listed = [ln for ln in path.read_text().splitlines() if ln and not ln.startswith("#")]
    assert sorted(listed) == sorted(uebernahme.TABLES)
    assert "auth_sessions" not in listed and "mail_jobs" not in listed
    assert set(uebernahme.DOKU_DATA) <= set(listed)


@pg
def test_import_transfers_everything_without_erp_and_project(engine, package, client):
    """HL-301, HL-303, HL-304: alles außer erp/project; Anmeldung mit übernommenem Passwort."""
    protocol = uebernahme.run(engine, package, files_dir())
    assert protocol.ok
    by_name = {t.name: t for t in protocol.tables}
    assert all(t.target == t.expected for t in protocol.tables)

    # Benutzer vollständig, ERP-Rolle und erp/project-Rechte und -Audit herausgefiltert (HL-303/304)
    assert by_name["users"].filtered == 0 and by_name["users"].target >= 4
    assert by_name["user_roles"].filtered == 1
    assert by_name["role_permissions"].filtered == 2
    assert by_name["audit_events"].filtered == 2
    assert scalar(engine, "SELECT count(*) FROM user_roles WHERE role = :r", r=ERP_ROLE) == 0
    assert scalar(engine, "SELECT count(*) FROM audit_events WHERE action LIKE 'erp.%'") == 0
    assert scalar(engine, "SELECT count(*) FROM audit_events WHERE action = 'client.created'") == 1
    # Ereignisse des Ziels bleiben (anfügbar), die Übernahme selbst ist protokolliert
    assert scalar(engine, "SELECT count(*) FROM audit_events WHERE action='version.announced'") == 1
    assert scalar(engine, "SELECT count(*) FROM audit_events WHERE action='transfer.imported'") == 1
    # Kataloge der Neuinstallation sind durch die der Quelle ersetzt
    assert scalar(engine, "SELECT count(*) FROM contact_roles WHERE name='Neuinstallation'") == 0
    # Einstellungen: Organisation aus der Quelle, Versionshinweis und Worker bleiben die des Ziels
    assert scalar(engine, "SELECT value FROM app_settings WHERE key='org_name'").startswith("Beisp")
    assert scalar(engine, "SELECT value FROM app_settings WHERE key='announced_version'") == "0.2.0"
    assert scalar(engine, "SELECT count(*) FROM app_settings WHERE key='worker_seen'") == 0
    assert scalar(engine, "SELECT count(*) FROM auth_sessions") == 0

    # Dateien mit gleicher Anzahl und Prüfsumme an ihrem Platz
    assert [(x.folder, x.target_count) for x in protocol.files] == [
        ("photos", 1),
        ("attachments", 1),
        ("signatures", 1),
        ("organization", 0),
    ]
    assert (files_dir() / "attachments" / "2026" / "b2.pdf").read_bytes() == b"%PDF-anhang"

    # Lokale Passwörter bleiben gültig (HL-303): Anmeldung mit dem Demo-Passwort
    f.login(client, "anna.beispiel", cli.DEMO_PASSWORD)
    assert client.get("/api/clients/overview").status_code == 200


@pg
def test_protocol_contains_only_numbers(engine, package):
    """HL-306/SEC-003: keine Namen, Kennungen oder Inhalte im Protokoll."""
    report = "\n".join(uebernahme.run(engine, package, files_dir()).lines())
    for secret in ("Meyer", "anna.beispiel", "Beispiel-Werkstatt", "a1.jpg", "2026/b2.pdf"):
        assert secret not in report
    assert "ohne Abweichung übernommen" in report
    assert "ABWEICHUNG" not in report


@pg
def test_permission_missing_in_source_gets_defaults(engine, tmp_path):
    _seed_source(engine)
    pkg = tmp_path / "paket"
    _dump(engine, pkg, skip_permission=NEW_PERMISSION)
    _fresh_target(engine)
    protocol = uebernahme.run(engine, pkg, files_dir())
    defaults = next(p for p in PERMISSIONS if p.key == NEW_PERMISSION).defaults
    rp = next(t for t in protocol.tables if t.name == "role_permissions")
    assert rp.added == len(defaults)
    got = scalar(
        engine, "SELECT count(*) FROM role_permissions WHERE permission = :p", p=NEW_PERMISSION
    )
    assert got == len(defaults)


def _assert_untouched(engine):
    assert scalar(engine, "SELECT count(*) FROM users") == 0
    assert scalar(engine, "SELECT count(*) FROM contact_roles WHERE name='Neuinstallation'") == 1
    for folder in uebernahme.FILE_DIRS:
        assert not uebernahme.scan(files_dir() / folder)


@pg
def test_wrong_source_revision_is_rejected(engine, tmp_path):
    _seed_source(engine)
    pkg = tmp_path / "paket"
    _dump(engine, pkg, revision="0041")
    _fresh_target(engine)
    with pytest.raises(uebernahme.TransferError, match="0042"):
        uebernahme.run(engine, pkg, files_dir())
    _assert_untouched(engine)


@pg
def test_target_with_doku_data_is_rejected(engine, package, db):
    f.user(db, "schon.da", "staff")
    with pytest.raises(uebernahme.TransferError, match="bereits doku-Daten"):
        uebernahme.run(engine, package, files_dir())
    assert scalar(engine, "SELECT count(*) FROM users") == 1


@pg
def test_target_with_files_is_rejected(engine, package):
    (files_dir() / "photos").mkdir(parents=True, exist_ok=True)
    (files_dir() / "photos" / "alt.jpg").write_bytes(b"alt")
    with pytest.raises(uebernahme.TransferError, match="Dateiablage"):
        uebernahme.run(engine, package, files_dir())
    assert scalar(engine, "SELECT count(*) FROM users") == 0


@pg
def test_row_count_mismatch_is_rejected(engine, package):
    manifest = json.loads((package / "manifest.json").read_text())
    manifest["tabellen"]["documentations"] += 1
    (package / "manifest.json").write_text(json.dumps(manifest))
    with pytest.raises(uebernahme.TransferError, match="documentations"):
        uebernahme.run(engine, package, files_dir())
    _assert_untouched(engine)


@pg
def test_changed_file_is_rejected(engine, package):
    (package / "dateien" / "photos" / "a1.jpg").write_bytes(b"verfaelscht")
    with pytest.raises(uebernahme.TransferError, match="photos"):
        uebernahme.run(engine, package, files_dir())
    _assert_untouched(engine)


@pg
def test_unknown_table_is_rejected(engine, package):
    with (package / "daten.sql").open("a", encoding="utf-8") as out:
        out.write("\nCOPY public.erp_items (id) FROM stdin;\n1\n\\.\n")
    with pytest.raises(uebernahme.TransferError, match="unerwartete Tabelle"):
        uebernahme.run(engine, package, files_dir())
    _assert_untouched(engine)


@pg
def test_deviation_after_loading_rolls_everything_back(engine, package, monkeypatch):
    """Eine Transaktion (HL-305): Abweichung am Ende – Datenbank und Dateien wie vorher."""
    real = uebernahme.scan

    def tampered(folder):
        result = real(folder)
        if folder == files_dir() / "photos" and result:
            return [*result, ("zusatz.jpg", "0" * 64)]
        return result

    monkeypatch.setattr(uebernahme, "scan", tampered)
    with pytest.raises(uebernahme.TransferError, match="Abweichung"):
        uebernahme.run(engine, package, files_dir())
    monkeypatch.undo()
    _assert_untouched(engine)
    assert scalar(engine, "SELECT count(*) FROM audit_events WHERE action='transfer.imported'") == 0


def _tar(package: Path) -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tar:
        for path in sorted(package.rglob("*")):
            tar.add(path, arcname=path.relative_to(package).as_posix(), recursive=False)
    return buf.getvalue()


class _Stdin:
    def __init__(self, data: bytes):
        self.buffer = io.BytesIO(data)


@pg
def test_cli_reads_package_from_stdin(engine, package, monkeypatch, tmp_path, capsys):
    monkeypatch.setattr("sys.stdin", _Stdin(_tar(package)))
    out = tmp_path / "protokoll.txt"
    assert cli.main(["import-vamireo", "--protokoll", str(out)]) == 0
    assert "ohne Abweichung übernommen" in out.read_text()
    assert "ohne Abweichung übernommen" in capsys.readouterr().out
    # Das Zwischenverzeichnis in der Dateiablage ist wieder weg
    assert not list(files_dir().glob(".uebernahme-*"))


@pg
def test_cli_rejects_links_in_package(engine, monkeypatch, capsys):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tar:
        link = tarfile.TarInfo("dateien/photos/x")
        link.type, link.linkname = tarfile.SYMTYPE, "/etc/passwd"
        tar.addfile(link)
    monkeypatch.setattr("sys.stdin", _Stdin(buf.getvalue()))
    assert cli.main(["import-vamireo"]) == 1
    assert "Verweise" in capsys.readouterr().err
    assert not list(files_dir().glob(".uebernahme-*"))
