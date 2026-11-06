"""D1 drop drivers contact columns — FMP tenant lineage only.

Revision ID: drop_drivers_contact_columns_fmp
Revises: drop_driver_onboarding_submissions_fmp

STOP: sibling is drop_drivers_contact_columns_x5 — never apply both.
"""

from __future__ import annotations

from alembic_tenant.drop_drivers_contact_columns_ddl import (
    downgrade_drop_drivers_contact_columns,
    upgrade_drop_drivers_contact_columns,
)

revision = "drop_drivers_contact_columns_fmp"
down_revision = "drop_driver_onboarding_submissions_fmp"
branch_labels = None
depends_on = None


def upgrade() -> None:
    upgrade_drop_drivers_contact_columns()


def downgrade() -> None:
    downgrade_drop_drivers_contact_columns()
