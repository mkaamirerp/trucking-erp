"""DW-1 widen load_commercial_evidence.retention_class (x5 tenant lineage only).

Revision ID: dw1d_load_commercial_evidence_retention_varchar32_x5
Revises: dw1c_composite_fk_set_null_optional_columns_x5

STOP: sibling is dw1d_load_commercial_evidence_retention_varchar32 — never apply both.
"""

from __future__ import annotations

from alembic_tenant.dw1d_load_commercial_evidence_retention_varchar32_ddl import downgrade_ddl, upgrade_ddl

revision = "dw1d_load_commercial_evidence_retention_varchar32_x5"
down_revision = "dw1c_composite_fk_set_null_optional_columns_x5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    upgrade_ddl()


def downgrade() -> None:
    downgrade_ddl()
