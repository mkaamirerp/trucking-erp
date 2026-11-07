"""People documents: person scope (FMP lineage).

Revision ID: people_documents_person_scope_fmp
Revises: people_directory_expansion_fmp

STOP: sibling is people_documents_person_scope_x5 — never apply both.
"""

from __future__ import annotations

from alembic_tenant.people_documents_person_scope_ddl import (
    downgrade_people_documents_person_scope,
    upgrade_people_documents_person_scope,
)

revision = "people_documents_person_scope_fmp"
down_revision = "people_directory_expansion_fmp"
branch_labels = None
depends_on = None


def upgrade() -> None:
    upgrade_people_documents_person_scope()


def downgrade() -> None:
    downgrade_people_documents_person_scope()
