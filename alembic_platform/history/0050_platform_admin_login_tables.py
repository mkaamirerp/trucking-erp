"""Add platform admin sign-in tables (email code challenges, failed-password streaks, auth events).

Revision ID: 0050_platform_admin_login_tables
Revises: 0049_drop_legacy_platform_login

Additive only: three new tables, no change to any existing table. Downgrade drops just these three.
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0050_platform_admin_login_tables"
down_revision: Union[str, Sequence[str], None] = "0049_drop_legacy_platform_login"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "platform_admin_login_challenges",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("admin_id", sa.Integer(), sa.ForeignKey("platform_admins.id", ondelete="CASCADE"), nullable=False),
        sa.Column("code_hash", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("superseded_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_platform_admin_login_challenges_admin_id", "platform_admin_login_challenges", ["admin_id"])

    op.create_table(
        "platform_admin_login_fail_streaks",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("email_fingerprint", sa.String(32), nullable=False, unique=True),
        sa.Column("streak_count", sa.Integer(), nullable=False),
        sa.Column("window_started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "platform_admin_auth_events",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("event", sa.String(32), nullable=False),
        sa.Column("admin_id", sa.Integer(), nullable=True),
        sa.Column("email_fingerprint", sa.String(32), nullable=False),
        sa.Column("ip", sa.String(45), nullable=True),
        sa.Column("user_agent", sa.Text(), nullable=True),
    )
    op.create_index("ix_platform_admin_auth_events_occurred_at", "platform_admin_auth_events", ["occurred_at"])
    op.create_index("ix_platform_admin_auth_events_event", "platform_admin_auth_events", ["event"])
    op.create_index("ix_platform_admin_auth_events_email_fingerprint", "platform_admin_auth_events", ["email_fingerprint"])


def downgrade() -> None:
    op.drop_table("platform_admin_auth_events")
    op.drop_table("platform_admin_login_fail_streaks")
    op.drop_table("platform_admin_login_challenges")
