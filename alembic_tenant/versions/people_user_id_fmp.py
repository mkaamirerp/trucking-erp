"""People: permanent user_id (FMP tenant lineage only).

Revision ID: people_user_id_fmp
Revises: drop_people_licence_columns_fmp

STOP: sibling is people_user_id_x5 — never apply both.
"""

from __future__ import annotations

from alembic_tenant.people_user_id_ddl import downgrade_people_user_id, upgrade_people_user_id

revision = "people_user_id_fmp"
down_revision = "drop_people_licence_columns_fmp"
branch_labels = None
depends_on = None


def upgrade() -> None:
    upgrade_people_user_id()


def downgrade() -> None:
    downgrade_people_user_id()
