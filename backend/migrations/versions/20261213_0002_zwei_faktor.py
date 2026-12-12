"""Zwei-Faktor-Anmeldung und Sys-Rechte (HL-401, HL-402).

- ``users``: TOTP-Geheimnis (verschlüsselt), ausstehendes Geheimnis während der Einrichtung,
  Zeitpunkt der Einrichtung, zuletzt verwendeter Zeitschritt, Hashes der Wiederherstellungscodes.
- ``auth_sessions.mfa_passed``: zweiter Faktor in dieser Sitzung bestätigt.
- „Organisation und Logo“ ist ab 0.3.0 ein Sys-Punkt der Systemadministration und kein
  vergebbares Recht mehr (Nr. 26, geändert 12.12.2026): Einträge ``organization.manage`` in
  ``role_permissions`` entfallen.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-13
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("users") as batch:
        batch.add_column(sa.Column("mfa_secret_enc", sa.LargeBinary(), nullable=True))
        batch.add_column(sa.Column("mfa_pending_secret_enc", sa.LargeBinary(), nullable=True))
        batch.add_column(sa.Column("mfa_enabled_at", sa.DateTime(timezone=True), nullable=True))
        batch.add_column(sa.Column("mfa_last_step", sa.BigInteger(), nullable=True))
        batch.add_column(sa.Column("mfa_recovery_hashes", sa.JSON(), nullable=True))
    with op.batch_alter_table("auth_sessions") as batch:
        batch.add_column(
            sa.Column("mfa_passed", sa.Boolean(), nullable=False, server_default=sa.false())
        )
    op.execute("DELETE FROM role_permissions WHERE permission = 'organization.manage'")


def downgrade() -> None:
    op.execute(
        "INSERT INTO role_permissions (role, permission, granted_at) "
        "VALUES ('org_admin', 'organization.manage', CURRENT_TIMESTAMP)"
    )
    with op.batch_alter_table("auth_sessions") as batch:
        batch.drop_column("mfa_passed")
    with op.batch_alter_table("users") as batch:
        batch.drop_column("mfa_recovery_hashes")
        batch.drop_column("mfa_last_step")
        batch.drop_column("mfa_enabled_at")
        batch.drop_column("mfa_pending_secret_enc")
        batch.drop_column("mfa_secret_enc")
