"""Dispatch CP3: trips movement route columns.

Revision ID: dispatch_cp3_trip_movement_route_x5
Revises: f02_trailer_placement_x5

Retired FMP sibling: dispatch_cp3_trip_movement_route_fmp (single tenant line).
"""

from __future__ import annotations

from alembic_tenant.trip_movement_route_ddl import (
    downgrade_trip_movement_route,
    upgrade_trip_movement_route,
)

revision = "dispatch_cp3_trip_movement_route_x5"
down_revision = "f02_trailer_placement_x5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    upgrade_trip_movement_route()


def downgrade() -> None:
    downgrade_trip_movement_route()
