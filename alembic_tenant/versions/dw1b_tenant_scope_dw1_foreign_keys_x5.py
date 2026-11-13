"""DW-1 tenant-scoped composite FKs (x5 tenant lineage only).

Revision ID: dw1b_tenant_scope_dw1_foreign_keys_x5
Revises: dw1_load_workspace_draft_foundation_x5

STOP: sibling is dw1b_tenant_scope_dw1_foreign_keys — never apply both.
"""

from __future__ import annotations

from alembic_tenant.dw1b_tenant_scope_dw1_foreign_keys_ddl import downgrade_ddl, upgrade_ddl

revision = "dw1b_tenant_scope_dw1_foreign_keys_x5"
down_revision = "dw1_load_workspace_draft_foundation_x5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    upgrade_ddl()


def downgrade() -> None:
    downgrade_ddl()
