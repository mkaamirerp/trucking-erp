"""People: unique email per tenant (FMP lineage).

Revision ID: people_email_unique_fmp
Revises: drop_drivers_contact_columns_fmp

STOP: sibling is people_email_unique_x5 — never apply both.
"""

from __future__ import annotations

from alembic_tenant.people_email_unique_ddl import (
    downgrade_people_email_unique,
    upgrade_people_email_unique,
)

revision = "people_email_unique_fmp"
down_revision = "drop_drivers_contact_columns_fmp"
branch_labels = None
depends_on = None


def upgrade() -> None:
    upgrade_people_email_unique()


def downgrade() -> None:
    downgrade_people_email_unique()
