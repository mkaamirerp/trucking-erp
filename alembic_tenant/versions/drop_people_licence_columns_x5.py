"""Drop people licence columns.

Revision ID: drop_people_licence_columns_x5
Revises: person_credentials_x5

Retired FMP sibling: drop_people_licence_columns_fmp (single tenant line).
"""

from __future__ import annotations

from alembic_tenant.drop_people_licence_columns_ddl import (
    downgrade_drop_people_licence_columns,
    upgrade_drop_people_licence_columns,
)

revision = "drop_people_licence_columns_x5"
down_revision = "person_credentials_x5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    upgrade_drop_people_licence_columns()


def downgrade() -> None:
    downgrade_drop_people_licence_columns()
