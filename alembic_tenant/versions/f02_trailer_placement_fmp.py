"""F-02 trailer confirmed placement: FMP tenant lineage only.

Revision ID: f02_trailer_placement_fmp
Revises: eq01_equipment_attachments_fmp

STOP: sibling is f02_trailer_placement_x5 — never apply both.
"""

from __future__ import annotations

from alembic_tenant.trailer_placement_ddl import (
    downgrade_trailer_placement,
    upgrade_trailer_placement,
)

revision = "f02_trailer_placement_fmp"
down_revision = "eq01_equipment_attachments_fmp"
branch_labels = None
depends_on = None


def upgrade() -> None:
    upgrade_trailer_placement()


def downgrade() -> None:
    downgrade_trailer_placement()
