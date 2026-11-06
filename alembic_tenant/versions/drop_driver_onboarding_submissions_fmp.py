"""Drop legacy driver_onboarding_submissions — FMP lineage only.

Revision ID: drop_driver_onboarding_submissions_fmp
Revises: people_lifecycle_status_fmp

STOP: sibling is drop_driver_onboarding_submissions_x5 — never apply both.
"""

from __future__ import annotations

from alembic_tenant.drop_driver_onboarding_submissions_ddl import (
    downgrade_drop_driver_onboarding_submissions,
    upgrade_drop_driver_onboarding_submissions,
)

revision = "drop_driver_onboarding_submissions_fmp"
down_revision = "people_lifecycle_status_fmp"
branch_labels = None
depends_on = None


def upgrade() -> None:
    upgrade_drop_driver_onboarding_submissions()


def downgrade() -> None:
    downgrade_drop_driver_onboarding_submissions()
