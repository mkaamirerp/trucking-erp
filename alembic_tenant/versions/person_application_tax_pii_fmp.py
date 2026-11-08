"""person_applications tax PII columns (FMP line).

Revision ID: person_application_tax_pii_fmp
Revises: drop_person_applications_contact_columns_fmp
STOP: sibling is person_application_tax_pii_x5 — never apply both.
"""

from alembic_tenant.person_application_tax_pii_ddl import (
    downgrade_person_application_tax_pii,
    upgrade_person_application_tax_pii,
)

revision = "person_application_tax_pii_fmp"
down_revision = "drop_person_applications_contact_columns_fmp"
branch_labels = None
depends_on = None


def upgrade() -> None:
    upgrade_person_application_tax_pii()


def downgrade() -> None:
    downgrade_person_application_tax_pii()
