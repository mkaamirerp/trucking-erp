"""D2 drop drivers licence columns — FMP tenant lineage only.

Revision ID: drop_drivers_license_columns_fmp
Revises: people_email_unique_fmp

STOP: sibling is drop_drivers_license_columns_x5 — never apply both.
"""

from __future__ import annotations

from alembic_tenant.drop_drivers_license_columns_ddl import (
    downgrade_drop_drivers_license_columns,
    upgrade_drop_drivers_license_columns,
)

revision = "drop_drivers_license_columns_fmp"
down_revision = "people_email_unique_fmp"
branch_labels = None
depends_on = None


def upgrade() -> None:
    upgrade_drop_drivers_license_columns()


def downgrade() -> None:
    downgrade_drop_drivers_license_columns()
