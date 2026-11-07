"""people_document_upload_tokens (FMP line)

Revision ID: people_document_upload_tokens_fmp
Revises: people_hire_packets_fmp
STOP: sibling is people_document_upload_tokens_x5 — never apply both.
"""

from alembic_tenant.people_document_upload_tokens_ddl import (
    downgrade_people_document_upload_tokens,
    upgrade_people_document_upload_tokens,
)

revision = "people_document_upload_tokens_fmp"
down_revision = "people_hire_packets_fmp"
branch_labels = None
depends_on = None


def upgrade() -> None:
    upgrade_people_document_upload_tokens()


def downgrade() -> None:
    downgrade_people_document_upload_tokens()
