"""F-03 load custody event corrections (x5 tenant lineage only).

Revision ID: f03_custody_event_corrections_x5
Revises: fmp02_fmp_tenant_scope_x5

STOP: sibling is f03_custody_event_corrections — never apply both.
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
