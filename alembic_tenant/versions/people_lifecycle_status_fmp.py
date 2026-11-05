"""People lifecycle status — FMP tenant lineage only.

Revision ID: people_lifecycle_status_fmp
Revises: rbac_policy_foundation_fmp

STOP: sibling is people_lifecycle_status_x5 — never apply both.
"""

from __future__ import annotations

from alembic_tenant.people_lifecycle_status_ddl import (
    downgrade_people_lifecycle_status,
    upgrade_people_lifecycle_status,
)

revision = "people_lifecycle_status_fmp"
down_revision = "rbac_policy_foundation_fmp"
branch_labels = None
depends_on = None


def upgrade() -> None:
    upgrade_people_lifecycle_status()


def downgrade() -> None:
    downgrade_people_lifecycle_status()
