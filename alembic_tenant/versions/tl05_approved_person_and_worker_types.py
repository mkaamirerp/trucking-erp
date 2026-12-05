"""Approved names for the three types (People MASTER §1A item 9; night run 2026-12-05, finding 2).

Worker type EMPLOYEE / DRIVER_INC / OWNER_OPERATOR; Person kind company_driver is employee. THIRD_PARTY_CARRIER is
removed from the code; PostgreSQL keeps the unused enum label (no row has it: the upgrade refuses otherwise).

Revision ID: tl05_approved_type_names
Revises: tl04_worker_type_driver_inc
"""
from __future__ import annotations

from alembic import op

revision = "tl05_approved_type_names"
down_revision = "tl04_worker_type_driver_inc"
branch_labels = None
depends_on = None

_TABLES = ("people", "person_work_details")


def upgrade() -> None:
    op.execute("""DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM payees WHERE worker_type::text = 'THIRD_PARTY_CARRIER') THEN
    RAISE EXCEPTION 'payees still use THIRD_PARTY_CARRIER';
  END IF;
END $$""")
    op.execute("ALTER TYPE worker_type RENAME VALUE 'EMPLOYEE_DRIVER' TO 'EMPLOYEE'")
    op.execute("ALTER TYPE worker_type RENAME VALUE 'OWNER_OPERATOR_LEASED_ON' TO 'OWNER_OPERATOR'")
    for table in _TABLES:
        op.execute(f"UPDATE {table} SET employment_relationship_type = 'employee' "
                   "WHERE employment_relationship_type = 'company_driver'")


def downgrade() -> None:
    for table in _TABLES:
        op.execute(f"UPDATE {table} SET employment_relationship_type = 'company_driver' "
                   "WHERE employment_relationship_type = 'employee'")
    op.execute("ALTER TYPE worker_type RENAME VALUE 'OWNER_OPERATOR' TO 'OWNER_OPERATOR_LEASED_ON'")
    op.execute("ALTER TYPE worker_type RENAME VALUE 'EMPLOYEE' TO 'EMPLOYEE_DRIVER'")
