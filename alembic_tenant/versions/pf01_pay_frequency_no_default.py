"""Pay frequency is always chosen by a person: no database default (AGY P1-06).

Revision ID: pf01_pay_frequency_no_default
Revises: pr01_person_role_once
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "pf01_pay_frequency_no_default"
down_revision = "pr01_person_role_once"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column("compensation_profiles", "settlement_frequency", server_default=None)


def downgrade() -> None:
    op.alter_column(
        "compensation_profiles",
        "settlement_frequency",
        server_default=sa.text("'BIWEEKLY'::public.settlement_frequency"),
    )
