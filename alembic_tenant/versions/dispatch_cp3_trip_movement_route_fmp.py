"""Dispatch CP3: trips movement route columns — FMP tenant lineage only.

Revision ID: dispatch_cp3_trip_movement_route_fmp
Revises: f03_custody_event_corrections

STOP: sibling is dispatch_cp3_trip_movement_route_x5 — never apply both.
"""

from __future__ import annotations

from alembic_tenant.trip_movement_route_ddl import (
    downgrade_trip_movement_route,
    upgrade_trip_movement_route,
)

revision = "dispatch_cp3_trip_movement_route_fmp"
down_revision = "f03_custody_event_corrections"
branch_labels = None
depends_on = None


def upgrade() -> None:
    upgrade_trip_movement_route()


def downgrade() -> None:
    downgrade_trip_movement_route()
