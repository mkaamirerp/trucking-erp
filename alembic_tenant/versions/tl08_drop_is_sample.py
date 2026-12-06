"""Remove the Demo-sample flag from payroll records (owner 2026-12-06).

Scenario-specific marking belongs in test tooling, not the application. ``provenance`` (where a figure came from) and
``source`` stay; no row is deleted and no other column is touched.

Revision ID: tl08_drop_is_sample
Revises: tl07_payee_business
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "tl08_drop_is_sample"
down_revision = "tl07_payee_business"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_column("trip_miles", "is_sample")
    op.drop_column("work_hours", "is_sample")
    op.drop_column("pay_statement_lines", "is_sample")


def downgrade() -> None:
    op.add_column("trip_miles", sa.Column("is_sample", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("work_hours", sa.Column("is_sample", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("pay_statement_lines", sa.Column("is_sample", sa.Boolean(), nullable=True))
    op.alter_column("trip_miles", "is_sample", server_default=None)
    op.alter_column("work_hours", "is_sample", server_default=None)
