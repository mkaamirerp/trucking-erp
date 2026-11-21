"""Drop the unused roles / permissions / role_permissions tables from every Tenant database.

Revision ID: td01_drop_unused_role_tables
Revises: pc01_payee_compensation

Why (owner 2026-11-21, database alignment): migration c8a3d0b9c777 seeded these three tables with a HARD-CODED tenant_id=1
(21 roles / 79 permissions / 350 role_permissions) in every company database, whatever the company id. No application code
reads them: access is decided by the policy matrix (rbac_policies, rbac_policy_cells, rbac_member_*), which provisioning
now seeds per company with the real tenant_id (app/services/tenant_provisioning.py). Dev environment, no data to keep.
"""
from __future__ import annotations

from alembic import op

revision = "td01_drop_unused_role_tables"
down_revision = "pc01_payee_compensation"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_table("role_permissions")
    op.drop_table("permissions")
    op.drop_table("roles")


def downgrade() -> None:
    raise NotImplementedError("td01_drop_unused_role_tables is not reversible (the tables carried only tenant_id=1 seed rows).")
