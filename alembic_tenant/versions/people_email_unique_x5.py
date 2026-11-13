"""People: unique email per tenant (x5 lineage).

Revision ID: people_email_unique_x5
Revises: drop_drivers_contact_columns_x5

Retired FMP sibling: people_email_unique_fmp (single tenant line).
"""

from __future__ import annotations

from alembic_tenant.people_email_unique_ddl import (
    downgrade_people_email_unique,
    upgrade_people_email_unique,
)

revision = "people_email_unique_x5"
down_revision = "drop_drivers_contact_columns_x5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    upgrade_people_email_unique()


def downgrade() -> None:
    downgrade_people_email_unique()
