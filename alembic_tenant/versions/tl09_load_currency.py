"""Load currency (owner 2026-12-05): one CAD / USD currency per load for both rates.

Existing loads keep NULL: no currency was recorded on them and none is guessed or back-filled.

Revision ID: tl09_load_currency
Revises: tl08_drop_is_sample
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "tl09_load_currency"
down_revision = "tl08_drop_is_sample"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("loads", sa.Column("currency", sa.String(3), nullable=True))
    op.create_check_constraint("ck_loads_currency_iso", "loads", "currency IN ('CAD', 'USD')")


def downgrade() -> None:
    op.drop_constraint("ck_loads_currency_iso", "loads", type_="check")
    op.drop_column("loads", "currency")
