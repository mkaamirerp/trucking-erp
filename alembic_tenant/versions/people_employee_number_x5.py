"""People: employee_number + sequence (x5 lineage).

Revision ID: people_employee_number_x5
Revises: person_application_tax_pii_x5

Retired FMP sibling: people_employee_number_fmp (single tenant line).
"""

from __future__ import annotations

from alembic_tenant.people_employee_number_ddl import (
    downgrade_people_employee_number,
    upgrade_people_employee_number,
)

revision = "people_employee_number_x5"
down_revision = "person_application_tax_pii_x5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    upgrade_people_employee_number()


def downgrade() -> None:
    downgrade_people_employee_number()
