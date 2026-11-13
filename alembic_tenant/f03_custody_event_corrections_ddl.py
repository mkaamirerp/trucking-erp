"""Shared DDL: F-03 load custody event corrections. Used by the FMP and x5 tenant lineage revisions."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op


def upgrade_ddl() -> None:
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


def downgrade_ddl() -> None:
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
