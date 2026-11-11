"""person_credentials — x5 tenant lineage only.

Revision ID: person_credentials_x5
Revises: merge_tenant_workspace_into_users_x5

STOP: sibling is person_credentials_fmp — never apply both.
"""

from __future__ import annotations

from alembic_tenant.person_credentials_ddl import (
    downgrade_person_credentials,
    upgrade_person_credentials,
)

revision = "person_credentials_x5"
down_revision = "merge_tenant_workspace_into_users_x5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    upgrade_person_credentials()


def downgrade() -> None:
    downgrade_person_credentials()
