"""Windows-Anmeldung über Kerberos (HL-403, TA-SSO22).

- ``kerberos_replay``: Hashes bereits verwendeter Tickets (Wiederholungssperre).
- Ein/aus, Bereich und automatische Anmeldung stehen in ``app_settings`` (Schlüssel
  ``kerberos``); ohne Eintrag ist die Windows-Anmeldung aus.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-13
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "kerberos_replay",
        sa.Column("token_hash", sa.String(length=64), primary_key=True),
        sa.Column("seen_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_kerberos_replay_seen_at", "kerberos_replay", ["seen_at"])


def downgrade() -> None:
    op.drop_index("ix_kerberos_replay_seen_at", table_name="kerberos_replay")
    op.drop_table("kerberos_replay")
    op.execute("DELETE FROM app_settings WHERE key = 'kerberos'")
