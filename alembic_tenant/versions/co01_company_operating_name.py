"""Company operating (DBA) name, printed on agreements when set (owner 2026-12-11). Additive: one nullable column.

Revision ID: co01_company_operating_name
Revises: pc02_pay_charges
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "co01_company_operating_name"
down_revision = "pc02_pay_charges"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("company_profile", sa.Column("operating_name", sa.String(255), nullable=True))


def downgrade() -> None:
    op.drop_column("company_profile", "operating_name")
