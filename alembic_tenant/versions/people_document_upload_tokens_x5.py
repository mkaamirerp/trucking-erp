"""people_document_upload_tokens (x5 line)

Revision ID: people_document_upload_tokens_x5
Revises: people_hire_packets_x5
Retired FMP sibling: people_document_upload_tokens_fmp (single tenant line).
"""

from alembic_tenant.people_document_upload_tokens_ddl import (
    downgrade_people_document_upload_tokens,
    upgrade_people_document_upload_tokens,
)

revision = "people_document_upload_tokens_x5"
down_revision = "people_hire_packets_x5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    upgrade_people_document_upload_tokens()


def downgrade() -> None:
    downgrade_people_document_upload_tokens()
