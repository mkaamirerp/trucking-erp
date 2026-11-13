"""Future Movement Plan foundation (FMP tenant lineage only).

Revision ID: fmp01_future_movement_plan
Revises: i14_load_pod_evidence

STOP: sibling is fmp01_future_movement_plan_x5 — never apply both.
"""

from __future__ import annotations

from alembic_tenant.fmp01_future_movement_plan_ddl import downgrade_ddl, upgrade_ddl

revision = "fmp01_future_movement_plan"
down_revision = "i14_load_pod_evidence"
branch_labels = None
depends_on = None


def upgrade() -> None:
    upgrade_ddl()


def downgrade() -> None:
    downgrade_ddl()
