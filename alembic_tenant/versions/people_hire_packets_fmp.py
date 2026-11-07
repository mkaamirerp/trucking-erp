"""people_hire_packets (FMP line)

Revision ID: people_hire_packets_fmp
Revises: people_documents_person_scope_fmp
STOP: sibling is people_hire_packets_x5 — never apply both.
"""

from alembic_tenant.people_hire_packets_ddl import (
    downgrade_people_hire_packets,
    upgrade_people_hire_packets,
)

revision = "people_hire_packets_fmp"
down_revision = "people_documents_person_scope_fmp"
branch_labels = None
depends_on = None


def upgrade() -> None:
    upgrade_people_hire_packets()


def downgrade() -> None:
    downgrade_people_hire_packets()
