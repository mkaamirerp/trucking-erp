"""tenant_users person link + drop name columns (fmp tenant lineage only).

Revision ID: tenant_users_person_link_fmp
Revises: people_user_id_fmp

STOP: sibling is tenant_users_person_link_x5 - never apply both.
"""

from __future__ import annotations

from alembic_tenant.tenant_users_person_link_ddl import (
    downgrade_tenant_users_person_link,
    upgrade_tenant_users_person_link,
)

revision = "tenant_users_person_link_fmp"
down_revision = "people_user_id_fmp"
branch_labels = None
depends_on = None


def upgrade() -> None:
    upgrade_tenant_users_person_link()


def downgrade() -> None:
    downgrade_tenant_users_person_link()
