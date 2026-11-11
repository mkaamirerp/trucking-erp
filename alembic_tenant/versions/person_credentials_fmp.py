"""person_credentials — FMP tenant lineage only.

Revision ID: person_credentials_fmp
Revises: merge_tenant_workspace_into_users_fmp

STOP: sibling is person_credentials_x5 — never apply both.
"""

from __future__ import annotations

from alembic_tenant.person_credentials_ddl import (
    downgrade_person_credentials,
    upgrade_person_credentials,
)

revision = "person_credentials_fmp"
down_revision = "merge_tenant_workspace_into_users_fmp"
branch_labels = None
depends_on = None


def upgrade() -> None:
    upgrade_person_credentials()


def downgrade() -> None:
    downgrade_person_credentials()
