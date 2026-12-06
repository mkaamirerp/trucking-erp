"""Worker type CONTRACTOR_COMPANY_DRIVER is DRIVER_INC.

Owner instruction docs/owner_instructions/2026-12-05-driver-inc-worker-type-and-test-report.md (People MASTER §1A
item 9). The enum label is renamed, so existing rows follow.

Revision ID: tl04_worker_type_driver_inc
Revises: tl03_employee_id_series
"""
from __future__ import annotations

from alembic import op

revision = "tl04_worker_type_driver_inc"
down_revision = "tl03_employee_id_series"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TYPE worker_type RENAME VALUE 'CONTRACTOR_COMPANY_DRIVER' TO 'DRIVER_INC'")


def downgrade() -> None:
    op.execute("ALTER TYPE worker_type RENAME VALUE 'DRIVER_INC' TO 'CONTRACTOR_COMPANY_DRIVER'")
