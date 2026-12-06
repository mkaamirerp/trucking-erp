"""Pay currency on the approved pay terms (night run 2026-12-05, finding 3).

ISO CAD / USD. Existing agreements keep NULL: no currency was agreed on them and none is guessed.

Revision ID: tl06_compensation_currency
Revises: tl05_approved_type_names
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "tl06_compensation_currency"
down_revision = "tl05_approved_type_names"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("compensation_profiles", sa.Column("currency", sa.String(3), nullable=True))
    op.create_check_constraint(
        "ck_compensation_profiles_currency_iso", "compensation_profiles", "currency IN ('CAD', 'USD')")


def downgrade() -> None:
    op.drop_constraint("ck_compensation_profiles_currency_iso", "compensation_profiles", type_="check")
    op.drop_column("compensation_profiles", "currency")
