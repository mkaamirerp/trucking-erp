"""Drop legacy driver_onboarding_submissions — x5 lineage only.

Revision ID: drop_driver_onboarding_submissions_x5
Revises: people_lifecycle_status_x5

STOP: sibling is drop_driver_onboarding_submissions_fmp — never apply both.
"""

from __future__ import annotations

from alembic_tenant.drop_driver_onboarding_submissions_ddl import (
    downgrade_drop_driver_onboarding_submissions,
    upgrade_drop_driver_onboarding_submissions,
)

revision = "drop_driver_onboarding_submissions_x5"
down_revision = "people_lifecycle_status_x5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    upgrade_drop_driver_onboarding_submissions()


def downgrade() -> None:
    downgrade_drop_driver_onboarding_submissions()
