"""DW-1 column-specific SET NULL composite FKs.

Revision ID: dw1c_composite_fk_set_null_optional_columns_x5
Revises: dw1b_tenant_scope_dw1_foreign_keys_x5

Retired FMP sibling: dw1c_composite_fk_set_null_optional_columns (single tenant line).
"""

from __future__ import annotations

from alembic_tenant.dw1c_composite_fk_set_null_optional_columns_ddl import downgrade_ddl, upgrade_ddl

revision = "dw1c_composite_fk_set_null_optional_columns_x5"
down_revision = "dw1b_tenant_scope_dw1_foreign_keys_x5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    upgrade_ddl()


def downgrade() -> None:
    downgrade_ddl()
