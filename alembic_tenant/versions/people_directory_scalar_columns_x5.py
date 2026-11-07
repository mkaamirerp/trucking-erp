"""People Directory scalar columns on people — x5 tenant lineage only.

Revision ID: people_directory_scalar_columns_x5
Revises: drop_drivers_license_columns_x5

STOP: sibling is people_directory_scalar_columns_fmp — never apply both.
"""

from __future__ import annotations

from alembic_tenant.people_directory_scalar_columns_ddl import (
    downgrade_people_directory_scalar_columns,
    upgrade_people_directory_scalar_columns,
)

revision = "people_directory_scalar_columns_x5"
down_revision = "drop_drivers_license_columns_x5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    upgrade_people_directory_scalar_columns()


def downgrade() -> None:
    downgrade_people_directory_scalar_columns()
