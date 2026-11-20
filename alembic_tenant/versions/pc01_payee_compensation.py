"""PC01 payees + compensation_profiles (single tenant line).

Revision ID: pc01_payee_compensation
Revises: pp01a_retire_drivers_table

Activated 2026-11-20 by the owner (compensation for every Person, Payroll MASTER 3A): moved into versions/ and
re-parented on the live head pp01a_retire_drivers_table. Creates payees + compensation_profiles only when absent.
"""

from __future__ import annotations

from alembic_tenant.payee_compensation_ddl import (
    downgrade_payee_compensation,
    upgrade_payee_compensation,
)

revision = "pc01_payee_compensation"
down_revision = "pp01a_retire_drivers_table"
branch_labels = None
depends_on = None


def upgrade() -> None:
    upgrade_payee_compensation()


def downgrade() -> None:
    downgrade_payee_compensation()
