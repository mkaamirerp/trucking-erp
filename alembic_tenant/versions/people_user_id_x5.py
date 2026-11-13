"""People: permanent user_id.

Revision ID: people_user_id_x5
Revises: drop_people_licence_columns_x5

Retired FMP sibling: people_user_id_fmp (single tenant line).
"""

from __future__ import annotations

from alembic_tenant.people_user_id_ddl import downgrade_people_user_id, upgrade_people_user_id

revision = "people_user_id_x5"
down_revision = "drop_people_licence_columns_x5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    upgrade_people_user_id()


def downgrade() -> None:
    downgrade_people_user_id()
