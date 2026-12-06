"""Keep the terms agreed on the compensation step with the approved compensation.

Owner instruction docs/owner_instructions/2026-12-05-hiring-stages-and-compensation-screen.md (item 6). The column
holds what was agreed (hire date, payday and hold, detention, stop pay, employee rules, escrow, deduction payers);
Payroll does not read it yet.

Revision ID: tl02_comp_agreed_terms
Revises: tl01_ny_tolls_profile
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "tl02_comp_agreed_terms"
down_revision = "tl01_ny_tolls_profile"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("compensation_profiles", sa.Column("agreed_terms", postgresql.JSONB(), nullable=True))


def downgrade() -> None:
    op.drop_column("compensation_profiles", "agreed_terms")
