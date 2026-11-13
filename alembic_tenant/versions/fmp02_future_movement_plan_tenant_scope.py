"""FMP tenant-scoped composite FK (FMP tenant lineage only).

Revision ID: fmp02_fmp_tenant_scope
Revises: fmp01_future_movement_plan

STOP: sibling is fmp02_fmp_tenant_scope_x5 — never apply both.
"""

from __future__ import annotations

from alembic_tenant.fmp02_fmp_tenant_scope_ddl import downgrade_ddl, upgrade_ddl

revision = "fmp02_fmp_tenant_scope"
down_revision = "fmp01_future_movement_plan"
branch_labels = None
depends_on = None


def upgrade() -> None:
    upgrade_ddl()


def downgrade() -> None:
    downgrade_ddl()
