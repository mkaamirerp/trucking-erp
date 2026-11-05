"""People lifecycle status — x5 tenant lineage only.

Revision ID: people_lifecycle_status_x5
Revises: rbac_policy_foundation_x5

STOP: sibling is people_lifecycle_status_fmp — never apply both.
"""

from __future__ import annotations

from alembic_tenant.people_lifecycle_status_ddl import (
    downgrade_people_lifecycle_status,
    upgrade_people_lifecycle_status,
)

revision = "people_lifecycle_status_x5"
down_revision = "rbac_policy_foundation_x5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    upgrade_people_lifecycle_status()


def downgrade() -> None:
    downgrade_people_lifecycle_status()
