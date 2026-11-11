"""Drop people licence columns — FMP tenant lineage only.

Revision ID: drop_people_licence_columns_fmp
Revises: person_credentials_fmp

STOP: sibling is drop_people_licence_columns_x5 — never apply both.
"""

from __future__ import annotations

from alembic_tenant.drop_people_licence_columns_ddl import (
    downgrade_drop_people_licence_columns,
    upgrade_drop_people_licence_columns,
)

revision = "drop_people_licence_columns_fmp"
down_revision = "person_credentials_fmp"
branch_labels = None
depends_on = None


def upgrade() -> None:
    upgrade_drop_people_licence_columns()


def downgrade() -> None:
    downgrade_drop_people_licence_columns()
