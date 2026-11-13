"""F-03 load custody event corrections (FMP tenant lineage only).

Revision ID: f03_custody_event_corrections
Revises: f02_trailer_placement_fmp

STOP: sibling is f03_custody_event_corrections_x5 — never apply both.
"""

from __future__ import annotations

from alembic_tenant.f03_custody_event_corrections_ddl import downgrade_ddl, upgrade_ddl

revision = "f03_custody_event_corrections"
down_revision = "f02_trailer_placement_fmp"
branch_labels = None
depends_on = None


def upgrade() -> None:
    upgrade_ddl()


def downgrade() -> None:
    downgrade_ddl()
