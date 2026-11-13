"""DW-1 tenant-scoped composite FKs (FMP tenant lineage only).

Revision ID: dw1b_tenant_scope_dw1_foreign_keys
Revises: dw1f2a3b4c5d6

STOP: sibling is dw1b_tenant_scope_dw1_foreign_keys_x5 — never apply both.
"""

from __future__ import annotations

from alembic_tenant.dw1b_tenant_scope_dw1_foreign_keys_ddl import downgrade_ddl, upgrade_ddl

revision = "dw1b_tenant_scope_dw1_foreign_keys"
down_revision = "dw1f2a3b4c5d6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    upgrade_ddl()


def downgrade() -> None:
    downgrade_ddl()
