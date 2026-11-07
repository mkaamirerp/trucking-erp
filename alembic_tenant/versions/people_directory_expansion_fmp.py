"""People Directory expansion (compliance + JSONB jobs/refs) — FMP only.

Revision ID: people_directory_expansion_fmp
Revises: people_directory_scalar_columns_fmp
"""

from __future__ import annotations

from alembic_tenant.people_directory_expansion_ddl import (
    downgrade_people_directory_expansion,
    upgrade_people_directory_expansion,
)

revision = "people_directory_expansion_fmp"
down_revision = "people_directory_scalar_columns_fmp"
branch_labels = None
depends_on = None


def upgrade() -> None:
    upgrade_people_directory_expansion()


def downgrade() -> None:
    downgrade_people_directory_expansion()
