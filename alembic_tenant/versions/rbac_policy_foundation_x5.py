"""RBAC policy foundation.

Revision ID: rbac_policy_foundation_x5
Revises: dispatch_cp3_trip_movement_route_x5

Retired FMP sibling: rbac_policy_foundation_fmp (single tenant line).
"""

from __future__ import annotations

from alembic_tenant.rbac_policy_foundation_ddl import (
    downgrade_rbac_policy_foundation,
    upgrade_rbac_policy_foundation,
)

revision = "rbac_policy_foundation_x5"
down_revision = "dispatch_cp3_trip_movement_route_x5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    upgrade_rbac_policy_foundation()


def downgrade() -> None:
    downgrade_rbac_policy_foundation()
