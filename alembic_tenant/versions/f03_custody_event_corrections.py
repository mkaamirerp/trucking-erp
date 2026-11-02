"""F-03 load custody event corrections (append-only linkage).

Revision ID: f03_custody_event_corrections
Revises: f02_trailer_placement_fmp
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "f03_custody_event_corrections"
down_revision: Union[str, Sequence[str], None] = "f02_trailer_placement_fmp"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "load_custody_events",
        sa.Column("corrects_event_id", sa.BigInteger(), nullable=True),
    )
    op.add_column(
        "load_custody_events",
        sa.Column("correction_reason", sa.Text(), nullable=True),
    )
    op.add_column(
        "load_custody_events",
        sa.Column("reconciliation_status", sa.String(length=32), nullable=True),
    )
    op.create_foreign_key(
        "fk_load_custody_events_corrects_event",
        "load_custody_events",
        "load_custody_events",
        ["corrects_event_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_index(
        "ix_load_custody_events_tenant_load_corrects",
        "load_custody_events",
        ["tenant_id", "load_id", "corrects_event_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_load_custody_events_tenant_load_corrects",
        table_name="load_custody_events",
    )
    op.drop_constraint(
        "fk_load_custody_events_corrects_event",
        "load_custody_events",
        type_="foreignkey",
    )
    op.drop_column("load_custody_events", "reconciliation_status")
    op.drop_column("load_custody_events", "correction_reason")
    op.drop_column("load_custody_events", "corrects_event_id")
