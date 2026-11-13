"""people_hire_packets (x5 line)

Revision ID: people_hire_packets_x5
Revises: people_documents_person_scope_x5
Retired FMP sibling: people_hire_packets_fmp (single tenant line).
"""

from alembic_tenant.people_hire_packets_ddl import (
    downgrade_people_hire_packets,
    upgrade_people_hire_packets,
)

revision = "people_hire_packets_x5"
down_revision = "people_documents_person_scope_x5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    upgrade_people_hire_packets()


def downgrade() -> None:
    downgrade_people_hire_packets()
