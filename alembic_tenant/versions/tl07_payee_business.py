"""One payee per Person, Pay to Individual or Business (People MASTER §1A items 5, 9; night run 2026-12-05, finding 12).

Payee type DRIVER is INDIVIDUAL and CARRIER is BUSINESS; a business payee keeps its business and HST numbers.

Revision ID: tl07_payee_business
Revises: tl06_compensation_currency
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "tl07_payee_business"
down_revision = "tl06_compensation_currency"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TYPE payee_type RENAME VALUE 'DRIVER' TO 'INDIVIDUAL'")
    op.execute("ALTER TYPE payee_type RENAME VALUE 'CARRIER' TO 'BUSINESS'")
    op.add_column("payees", sa.Column("business_number", sa.Text(), nullable=True))
    op.add_column("payees", sa.Column("hst_number", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("payees", "hst_number")
    op.drop_column("payees", "business_number")
    op.execute("ALTER TYPE payee_type RENAME VALUE 'INDIVIDUAL' TO 'DRIVER'")
    op.execute("ALTER TYPE payee_type RENAME VALUE 'BUSINESS' TO 'CARRIER'")
