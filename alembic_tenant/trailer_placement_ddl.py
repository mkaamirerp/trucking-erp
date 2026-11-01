"""Shared DDL for F-02 trailer confirmed-placement columns (sibling branch revisions)."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op


def upgrade_trailer_placement() -> None:
    op.add_column(
        "trailers",
        sa.Column(
            "placement_confidence",
            sa.String(length=32),
            nullable=False,
            server_default="unknown",
        ),
    )
    op.add_column(
        "trailers",
        sa.Column("placement_terminal_id", sa.Integer(), nullable=True),
    )
    op.add_column(
        "trailers",
        sa.Column("placement_confirmed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "trailers",
        sa.Column(
            "placement_version",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
    )
    op.create_foreign_key(
        "fk_trailers_placement_terminal_id",
        "trailers",
        "terminals",
        ["placement_terminal_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_check_constraint(
        "ck_trailers_placement_confidence",
        "trailers",
        "placement_confidence IN ('unknown', 'confirmed_at_terminal')",
    )
    op.create_check_constraint(
        "ck_trailers_placement_snapshot_consistency",
        "trailers",
        "(placement_confidence = 'unknown' AND placement_terminal_id IS NULL "
        "AND placement_confirmed_at IS NULL) OR "
        "(placement_confidence = 'confirmed_at_terminal' "
        "AND placement_terminal_id IS NOT NULL AND placement_confirmed_at IS NOT NULL)",
    )
    op.create_index(
        "ix_trailers_tenant_placement_terminal",
        "trailers",
        ["tenant_id", "placement_terminal_id"],
    )


def downgrade_trailer_placement() -> None:
    op.drop_index("ix_trailers_tenant_placement_terminal", table_name="trailers")
    op.drop_constraint("ck_trailers_placement_snapshot_consistency", "trailers", type_="check")
    op.drop_constraint("ck_trailers_placement_confidence", "trailers", type_="check")
    op.drop_constraint("fk_trailers_placement_terminal_id", "trailers", type_="foreignkey")
    op.drop_column("trailers", "placement_version")
    op.drop_column("trailers", "placement_confirmed_at")
    op.drop_column("trailers", "placement_terminal_id")
    op.drop_column("trailers", "placement_confidence")
