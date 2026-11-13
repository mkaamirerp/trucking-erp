"""Future Movement Plan foundation (x5 tenant lineage only).

Revision ID: fmp01_future_movement_plan_x5
Revises: dw1d_load_commercial_evidence_retention_varchar32_x5

STOP: sibling is fmp01_future_movement_plan — never apply both.
"""

from __future__ import annotations

from alembic_tenant.fmp01_future_movement_plan_ddl import downgrade_ddl, upgrade_ddl

revision = "fmp01_future_movement_plan_x5"
down_revision = "dw1d_load_commercial_evidence_retention_varchar32_x5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    upgrade_ddl()


def downgrade() -> None:
    downgrade_ddl()
