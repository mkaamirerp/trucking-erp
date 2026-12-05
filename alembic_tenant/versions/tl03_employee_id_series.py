"""Employee ID series: E = employee, O = owner-operator and Driver Inc./LLC.

Owner instruction docs/owner_instructions/2026-12-05-driver-inc-id-series-and-payday.md. One running number for both
series; IDs already issued keep their number and gain the letter.

Revision ID: tl03_employee_id_series
Revises: tl02_comp_agreed_terms
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "tl03_employee_id_series"
down_revision = "tl02_comp_agreed_terms"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("people", sa.Column("employee_id_series", sa.String(1), nullable=True))
    op.create_check_constraint("ck_people_employee_id_series", "people", "employee_id_series IN ('E', 'O')")
    op.execute(
        "UPDATE people SET employee_id_series = CASE WHEN employment_relationship_type IN "
        "('owner_operator', 'driver_inc') THEN 'O' ELSE 'E' END WHERE employee_number IS NOT NULL"
    )


def downgrade() -> None:
    op.drop_constraint("ck_people_employee_id_series", "people", type_="check")
    op.drop_column("people", "employee_id_series")
