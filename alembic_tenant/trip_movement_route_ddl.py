"""Shared DDL for Dispatch CP3 trip movement route columns (FMP and x5 sibling revisions)."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy import inspect

_MOVEMENT_COLUMNS = ("movement_origin", "movement_destination")


def _assert_movement_column_compatible(name: str, col: dict) -> None:
    col_type = col["type"]
    if not isinstance(col_type, sa.String):
        raise RuntimeError(
            f"trips.{name} exists but type is {col_type!r}; expected VARCHAR(256)"
        )
    if col_type.length != 256:
        raise RuntimeError(
            f"trips.{name} exists with length {col_type.length}; expected 256"
        )
    if col.get("nullable") is False:
        raise RuntimeError(f"trips.{name} exists but is NOT NULL; expected nullable")


def upgrade_trip_movement_route() -> None:
    bind = op.get_bind()
    insp = inspect(bind)
    existing = {c["name"]: c for c in insp.get_columns("trips")}
    for name in _MOVEMENT_COLUMNS:
        if name in existing:
            _assert_movement_column_compatible(name, existing[name])
            continue
        op.add_column("trips", sa.Column(name, sa.String(length=256), nullable=True))


def downgrade_trip_movement_route() -> None:
    bind = op.get_bind()
    insp = inspect(bind)
    existing = {c["name"] for c in insp.get_columns("trips")}
    if "movement_destination" in existing:
        op.drop_column("trips", "movement_destination")
    if "movement_origin" in existing:
        op.drop_column("trips", "movement_origin")
