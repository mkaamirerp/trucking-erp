"""People documents: person scope (x5 / POD-x5 lineage).

Revision ID: people_documents_person_scope_x5
Revises: people_directory_expansion_x5

Retired FMP sibling: people_documents_person_scope_fmp (single tenant line).
"""

from __future__ import annotations

from alembic_tenant.people_documents_person_scope_ddl import (
    downgrade_people_documents_person_scope,
    upgrade_people_documents_person_scope,
)

revision = "people_documents_person_scope_x5"
down_revision = "people_directory_expansion_x5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    upgrade_people_documents_person_scope()


def downgrade() -> None:
    downgrade_people_documents_person_scope()
