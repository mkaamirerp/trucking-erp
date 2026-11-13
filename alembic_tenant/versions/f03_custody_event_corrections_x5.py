"""F-03 load custody event corrections.

Revision ID: f03_custody_event_corrections_x5
Revises: fmp02_fmp_tenant_scope_x5

Retired FMP sibling: f03_custody_event_corrections (single tenant line).
"""

from __future__ import annotations

from alembic_tenant.f03_custody_event_corrections_ddl import downgrade_ddl, upgrade_ddl

revision = "f03_custody_event_corrections_x5"
down_revision = "fmp02_fmp_tenant_scope_x5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    upgrade_ddl()


def downgrade() -> None:
    downgrade_ddl()
