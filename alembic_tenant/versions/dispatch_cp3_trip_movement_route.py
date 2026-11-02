"""Dispatch CP3: trips movement route columns; merge f02 x5 + f03 tenant heads.

Revision ID: dispatch_cp3_trip_movement_route
Revises: f02_trailer_placement_x5, f03_custody_event_corrections
Create Date: 2026-11-02
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "dispatch_cp3_trip_movement_route"
down_revision: Union[str, Sequence[str], None] = (
    "f02_trailer_placement_x5",
    "f03_custody_event_corrections",
)
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("trips", sa.Column("movement_origin", sa.String(length=256), nullable=True))
    op.add_column(
        "trips", sa.Column("movement_destination", sa.String(length=256), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("trips", "movement_destination")
    op.drop_column("trips", "movement_origin")
