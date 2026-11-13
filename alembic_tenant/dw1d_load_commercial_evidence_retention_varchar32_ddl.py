"""Shared DDL: DW-1 widen load_commercial_evidence.retention_class. Used by the FMP and x5 tenant lineage revisions."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op


def upgrade_ddl() -> None:
    op.alter_column(
        "load_commercial_evidence",
        "retention_class",
        existing_type=sa.String(length=16),
        type_=sa.String(length=32),
        existing_nullable=False,
        existing_server_default="commercial_permanent",
    )


def downgrade_ddl() -> None:
    op.alter_column(
        "load_commercial_evidence",
        "retention_class",
        existing_type=sa.String(length=32),
        type_=sa.String(length=16),
        existing_nullable=False,
        existing_server_default="commercial_permanent",
    )
