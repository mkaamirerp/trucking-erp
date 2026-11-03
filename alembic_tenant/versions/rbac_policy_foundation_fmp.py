"""RBAC policy foundation — FMP tenant lineage only.

Revision ID: rbac_policy_foundation_fmp
Revises: dispatch_cp3_trip_movement_route_fmp

STOP: sibling is rbac_policy_foundation_x5 — never apply both.
"""

from __future__ import annotations

from alembic_tenant.rbac_policy_foundation_ddl import (
    downgrade_rbac_policy_foundation,
    upgrade_rbac_policy_foundation,
)

revision = "rbac_policy_foundation_fmp"
down_revision = "dispatch_cp3_trip_movement_route_fmp"
branch_labels = None
depends_on = None


def upgrade() -> None:
    upgrade_rbac_policy_foundation()


def downgrade() -> None:
    downgrade_rbac_policy_foundation()
