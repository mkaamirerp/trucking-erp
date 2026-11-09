"""Merge tenant_workspace_members into tenant_users — FMP tenant lineage only.

Revision ID: merge_tenant_workspace_into_users_fmp
Revises: people_employee_number_fmp

STOP: sibling is merge_tenant_workspace_into_users_x5 — never apply both.
"""

from __future__ import annotations

from alembic_tenant.merge_tenant_workspace_into_users_ddl import (
    downgrade_merge_tenant_workspace_into_users,
    upgrade_merge_tenant_workspace_into_users,
)

revision = "merge_tenant_workspace_into_users_fmp"
down_revision = "people_employee_number_fmp"
branch_labels = None
depends_on = None


def upgrade() -> None:
    upgrade_merge_tenant_workspace_into_users()


def downgrade() -> None:
    downgrade_merge_tenant_workspace_into_users()
