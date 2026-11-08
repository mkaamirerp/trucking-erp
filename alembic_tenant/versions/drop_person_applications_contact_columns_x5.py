"""Drop person_applications denormalized contact — x5 tenant lineage only.

Revision ID: drop_person_applications_contact_columns_x5
Revises: people_document_upload_tokens_x5

STOP: sibling is drop_person_applications_contact_columns_fmp — never apply both.
"""

from __future__ import annotations

from alembic_tenant.drop_person_applications_contact_columns_ddl import (
    downgrade_drop_person_applications_contact_columns,
    upgrade_drop_person_applications_contact_columns,
)

revision = "drop_person_applications_contact_columns_x5"
down_revision = "people_document_upload_tokens_x5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    upgrade_drop_person_applications_contact_columns()


def downgrade() -> None:
    downgrade_drop_person_applications_contact_columns()
