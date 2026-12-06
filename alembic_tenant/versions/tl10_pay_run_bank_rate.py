"""Bank rate typed on a pay run (owner 2026-12-06, Payroll MASTER 3H; schema approved 2026-12-06).

CAD per 1 USD, typed by payroll when the run is created and never recalculated. NULL = no rate typed: nothing is converted.

Revision ID: tl10_pay_run_bank_rate
Revises: tl09_load_currency
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "tl10_pay_run_bank_rate"
down_revision = "tl09_load_currency"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("pay_runs", sa.Column("bank_rate_usd_cad", sa.Numeric(10, 6), nullable=True))
    op.create_check_constraint("ck_pay_runs_bank_rate_positive", "pay_runs", "bank_rate_usd_cad IS NULL OR bank_rate_usd_cad > 0")


def downgrade() -> None:
    op.drop_constraint("ck_pay_runs_bank_rate_positive", "pay_runs", type_="check")
    op.drop_column("pay_runs", "bank_rate_usd_cad")
