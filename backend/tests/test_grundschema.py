"""Schemavergleich mit der Quelle VAMIREO 0.37.5 (HL-202, HL-203).

``fixtures/schema_0_37_5.json`` enthält Name, Datentyp, Länge und Nullbarkeit aller Spalten der
übernommenen Tabellen, ausgelesen aus einer Datenbank mit allen Migrationen von 0.37.5 (ohne
``erp_*`` und ``prj_*``). Zulässige Abweichungen sind nur die neue Warteschlange ``mail_jobs``
(HL-103), die Wiederholungssperre der Windows-Anmeldung ``kerberos_replay`` (HL-403, Migration
0003) und die neuen Spalten der Zwei-Faktor-Anmeldung (HL-401, Migration 0002).
"""

import json
from pathlib import Path

import pytest
from sqlalchemy import inspect, text

from app.db.base import Base
from tests.conftest import IS_POSTGRES

SOURCE = json.loads((Path(__file__).parent / "fixtures" / "schema_0_37_5.json").read_text("utf-8"))
TABLES = SOURCE["tabellen"]
#: Tabellen, die es in der Quelle nicht gab – mit der Anforderung, die sie verlangt
NEW_TABLES = {"mail_jobs": "HL-103", "kerberos_replay": "HL-403"}
#: Spalten, die es in der Quelle nicht gab: (Tabelle, Spalte) → (Datentyp, Länge, nullbar, Anf.)
NEW_COLUMNS = {
    ("users", "mfa_secret_enc"): ("bytea", None, "YES", "HL-401"),
    ("users", "mfa_pending_secret_enc"): ("bytea", None, "YES", "HL-401"),
    ("users", "mfa_enabled_at"): ("timestamp with time zone", None, "YES", "HL-401"),
    ("users", "mfa_last_step"): ("bigint", None, "YES", "HL-401"),
    ("users", "mfa_recovery_hashes"): ("json", None, "YES", "HL-401"),
    ("auth_sessions", "mfa_passed"): ("boolean", None, "NO", "HL-401"),
}


def expected_columns(table: str) -> list[list]:
    """Spalten der Quelle plus die neuen Spalten dieser Anwendung."""
    columns = [list(c) for c in TABLES[table]]
    for (t, name), (type_, length, nullable, _req) in NEW_COLUMNS.items():
        if t == table:
            columns.append([name, type_, length, nullable])
    return columns


def test_models_cover_exactly_the_source_tables():
    models = set(Base.metadata.tables)
    assert models - set(TABLES) == set(NEW_TABLES)
    assert set(TABLES) - models == set()
    assert not [t for t in models if t.startswith(("erp_", "prj_"))]


def test_model_columns_and_nullability_match_source():
    """Läuft auch ohne PostgreSQL: Spaltennamen und Nullbarkeit der Modelle."""
    for table in TABLES:
        model = Base.metadata.tables[table]
        assert {c.name: c.nullable for c in model.columns} == {
            name: nullable == "YES" for name, _type, _length, nullable in expected_columns(table)
        }, table


def test_customer_numbers_stay_text():
    """HL-204, DB-001: Kundennummern bleiben Text."""
    number = {c[0]: c for c in TABLES["clients"]}["customer_number"]
    assert number[1] == "character varying"
    assert str(Base.metadata.tables["clients"].c.customer_number.type).startswith("VARCHAR")


@pytest.mark.skipif(not IS_POSTGRES, reason="nur gegen PostgreSQL (CI)")
def test_migrated_schema_matches_source(engine):
    """Nach ``alembic upgrade head``: Spalten mit Typ, Länge und Nullbarkeit wie in 0.37.5."""
    with engine.connect() as conn:
        rows = conn.execute(
            text(
                "SELECT table_name, column_name, data_type, character_maximum_length, is_nullable "
                "FROM information_schema.columns WHERE table_schema = 'public' "
                "AND table_name <> 'alembic_version'"
            )
        ).all()
        version = conn.execute(text("SHOW server_version")).scalar_one()
    actual: dict[str, list] = {}
    for table, *column in rows:
        actual.setdefault(table, []).append(list(column))
    assert set(actual) - set(TABLES) == set(NEW_TABLES)
    for table in TABLES:
        assert sorted(actual[table]) == sorted(expected_columns(table)), table
    assert int(version.split(".")[0]) >= 17  # HL-201


@pytest.mark.skipif(not IS_POSTGRES, reason="nur gegen PostgreSQL (CI)")
def test_append_only_triggers_survive(engine):
    """Unveränderliche Tabellen bleiben durch Trigger geschützt (DB-001)."""
    with engine.connect() as conn:
        triggers = set(
            conn.execute(text("SELECT tgname FROM pg_trigger WHERE NOT tgisinternal")).scalars()
        )
    assert {
        "audit_events_append_only",
        "client_history_append_only",
        "documentation_addenda_append_only",
        "documentation_versions_append_only",
        "signatures_append_only",
    } <= triggers
    assert inspect(engine).has_table("mail_jobs")
