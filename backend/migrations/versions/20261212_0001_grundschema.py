"""Grundschema von VAMIREO.doku (HL-201): Stand der Dokumentation aus VAMIREO 0.37.5.

Das Schema steht in ``migrations/grundschema_0_37_5.sql`` (pg_dump aus VAMIREO 0.37.5 ohne
erp_*/prj_*). Startwerte wie in den damaligen Migrationen 0008, 0009, 0010, 0011 und 0014:
Kontaktrollen, Dokumentarten, Einwilligungszwecke, Rufnummernzwecke und die Rechte je Rolle.

Neu gegenüber 0.37.5 ist nur die Tabelle ``mail_jobs``: die allgemeine E-Mail-Warteschlange der
Grundausstattung (HL-103), hervorgegangen aus ``prj_mail_jobs`` von VAMIREO.project.

Revision ID: 0001
Revises:
Create Date: 2026-12-12
"""

import uuid
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

import sqlalchemy as sa
from alembic import op

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SCHEMA = Path(__file__).resolve().parents[1] / "grundschema_0_37_5.sql"

CONTACT_ROLES = (
    "Arzt/Ärztin",
    "Gesetzliche Betreuung",
    "Kostenträger",
    "Pflegeperson",
    "Sorgeberechtigte/r",
    "Verhinderungsvertretung",
)
DOC_TYPES = ("Gesamtplan/Teilhabeplan", "Bescheid", "Vertrag", "Einwilligung", "Schriftverkehr", "Sonstiges")
CONSENT_PURPOSES = (
    ("photo", "Profilfoto"),
    ("e_signature", "Elektronisch erfasste Unterschrift"),
    ("third_party", "Weitergabe von Daten an Dritte"),
)
PHONE_PURPOSES = (
    ("contact", "Kontakt"),
    ("emergency", "Notfallinfo"),
    ("appointment", "Terminmitteilung"),
    ("marketing", "Marketing"),
)
#: Rechte je Rolle beim Start – muss app.permissions.default_grants() entsprechen
DEFAULTS = {
    'client_doc_types.manage': ('lead', 'org_admin'),
    'clients.csv': ('org_admin',),
    'clients.manage': ('org_admin',),
    'consent_purposes.manage': ('lead', 'org_admin'),
    'contact_roles.manage': ('lead', 'org_admin'),
    'contacts.archive': ('lead', 'org_admin'),
    'contacts.edit': ('lead', 'org_admin', 'staff'),
    'contacts.read': ('lead', 'org_admin', 'staff'),
    'departments.manage': ('org_admin',),
    'doc_categories.manage': ('org_admin',),
    'groups.manage': ('org_admin',),
    'messages.send': ('lead', 'org_admin', 'staff'),
    'messages.templates.manage': ('lead', 'org_admin'),
    'organization.manage': ('org_admin',),
    'phone_purposes.manage': ('lead', 'org_admin'),
    'record.consents.edit': ('lead', 'org_admin', 'staff'),
    'record.contacts.assign': ('lead', 'org_admin', 'staff'),
    'record.documents.archive': ('lead', 'org_admin'),
    'record.documents.edit': ('lead', 'org_admin', 'staff'),
    'record.notes.edit': ('lead', 'org_admin', 'staff'),
    'record.phones.edit': ('lead', 'org_admin', 'staff'),
    'speech.use': ('lead', 'org_admin', 'staff'),
}

#: in umgekehrter Reihenfolge der Abhängigkeiten
TABLES = (
    "mail_jobs",
    "message_recipients", "message_batches", "message_templates", "signatures",
    "documentation_addenda", "documentation_participants", "documentation_staff",
    "attachments", "documentation_versions", "documentations", "doc_categories",
    "csv_import_rows", "csv_import_jobs", "client_phone_purposes", "client_phones",
    "phone_purposes", "client_consents", "consent_purposes", "client_documents",
    "client_doc_types", "client_notes", "client_contacts", "contact_person_roles",
    "contact_persons", "contact_roles", "client_favorites", "client_history",
    "client_assignments", "client_group_memberships", "user_group_memberships", "clients",
    "care_groups", "departments", "role_permissions", "auth_sessions", "audit_events",
    "user_roles", "app_settings", "users",
)
FUNCTIONS = ("audit_events_append_only", "client_history_append_only", "forbid_update_delete")


def _catalog(name: str, with_key: bool) -> sa.Table:
    columns = [sa.column("id", sa.Uuid), sa.column("name", sa.String)]
    if with_key:
        columns.append(sa.column("key", sa.String))
    columns += [
        sa.column("is_active", sa.Boolean),
        sa.column("created_at", sa.DateTime(timezone=True)),
        sa.column("updated_at", sa.DateTime(timezone=True)),
    ]
    return sa.table(name, *columns)


def upgrade() -> None:
    op.execute(SCHEMA.read_text(encoding="utf-8"))
    op.create_table('mail_jobs',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('kind', sa.String(length=20), nullable=False),
    sa.Column('recipient_id', sa.Uuid(), nullable=False),
    sa.Column('meta', sa.JSON(), nullable=False),
    sa.Column('status', sa.String(length=12), nullable=False),
    sa.Column('reason', sa.String(length=30), nullable=True),
    sa.Column('attempts', sa.Integer(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('next_attempt_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('claimed_until', sa.DateTime(timezone=True), nullable=True),
    sa.Column('last_error_category', sa.String(length=30), nullable=True),
    sa.Column('last_error_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('sent_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('finished_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('dedupe_key', sa.String(length=160), nullable=False),
    sa.CheckConstraint("kind IN ('version_notice')", name=op.f('ck_mail_jobs_kind')),
    sa.CheckConstraint("status IN ('pending', 'sending', 'sent', 'suppressed', 'skipped', 'failed', 'review', 'discarded')", name=op.f('ck_mail_jobs_status')),
    sa.ForeignKeyConstraint(['recipient_id'], ['users.id'], name=op.f('fk_mail_jobs_recipient_id_users')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_mail_jobs')),
    sa.UniqueConstraint('dedupe_key', name=op.f('uq_mail_jobs_dedupe_key'))
    )
    op.create_index('ix_mail_jobs_due', 'mail_jobs', ['status', 'next_attempt_at'], unique=False)
    now = datetime.now(UTC)
    common = {"is_active": True, "created_at": now, "updated_at": now}
    for table, names in (("contact_roles", CONTACT_ROLES), ("client_doc_types", DOC_TYPES)):
        op.bulk_insert(
            _catalog(table, with_key=False),
            [{"id": uuid.uuid4(), "name": n, **common} for n in names],
        )
    for table, rows in (("consent_purposes", CONSENT_PURPOSES), ("phone_purposes", PHONE_PURPOSES)):
        op.bulk_insert(
            _catalog(table, with_key=True),
            [{"id": uuid.uuid4(), "key": k, "name": n, **common} for k, n in rows],
        )
    grants = sa.table(
        "role_permissions",
        sa.column("role", sa.String),
        sa.column("permission", sa.String),
        sa.column("granted_at", sa.DateTime(timezone=True)),
    )
    op.bulk_insert(
        grants,
        [{"role": r, "permission": k, "granted_at": now} for k, roles in DEFAULTS.items() for r in roles],
    )


def downgrade() -> None:
    for table in TABLES:
        op.execute(f"DROP TABLE IF EXISTS {table} CASCADE")
    for function in FUNCTIONS:
        op.execute(f"DROP FUNCTION IF EXISTS {function}()")
