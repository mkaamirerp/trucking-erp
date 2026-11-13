"""Load workspace draft + commercial evidence foundation (DW-1) (x5 tenant lineage only).

Revision ID: dw1_load_workspace_draft_foundation_x5
Revises: dw0_merge_tenant_heads_noop_x5

STOP: sibling is dw1f2a3b4c5d6 — never apply both.
"""

from __future__ import annotations

from alembic_tenant.dw1_load_workspace_draft_foundation_ddl import downgrade_ddl, upgrade_ddl

revision = "dw1_load_workspace_draft_foundation_x5"
down_revision = "dw0_merge_tenant_heads_noop_x5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    upgrade_ddl()


def downgrade() -> None:
    downgrade_ddl()
