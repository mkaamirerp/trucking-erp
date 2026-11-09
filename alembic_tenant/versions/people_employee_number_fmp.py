"""People: employee_number + sequence (FMP lineage).

Revision ID: people_employee_number_fmp
Revises: person_application_tax_pii_fmp

STOP: sibling is people_employee_number_x5 — never apply both.
"""

from __future__ import annotations

from alembic_tenant.people_employee_number_ddl import (
    downgrade_people_employee_number,
    upgrade_people_employee_number,
)

revision = "people_employee_number_fmp"
down_revision = "person_application_tax_pii_fmp"
branch_labels = None
depends_on = None


def upgrade() -> None:
    upgrade_people_employee_number()


def downgrade() -> None:
    downgrade_people_employee_number()
