"""Drop person_applications denormalized contact — FMP tenant lineage only.

Revision ID: drop_person_applications_contact_columns_fmp
Revises: people_document_upload_tokens_fmp

STOP: sibling is drop_person_applications_contact_columns_x5 — never apply both.
"""

from __future__ import annotations

from alembic_tenant.drop_person_applications_contact_columns_ddl import (
    downgrade_drop_person_applications_contact_columns,
    upgrade_drop_person_applications_contact_columns,
)

revision = "drop_person_applications_contact_columns_fmp"
down_revision = "people_document_upload_tokens_fmp"
branch_labels = None
depends_on = None


def upgrade() -> None:
    upgrade_drop_person_applications_contact_columns()


def downgrade() -> None:
    downgrade_drop_person_applications_contact_columns()
