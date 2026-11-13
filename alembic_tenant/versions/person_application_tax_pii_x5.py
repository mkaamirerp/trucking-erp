"""person_applications tax PII columns (x5 line).

Revision ID: person_application_tax_pii_x5
Revises: drop_person_applications_contact_columns_x5
Retired FMP sibling: person_application_tax_pii_fmp (single tenant line).
"""

from alembic_tenant.person_application_tax_pii_ddl import (
    downgrade_person_application_tax_pii,
    upgrade_person_application_tax_pii,
)

revision = "person_application_tax_pii_x5"
down_revision = "drop_person_applications_contact_columns_x5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    upgrade_person_application_tax_pii()


def downgrade() -> None:
    downgrade_person_application_tax_pii()
