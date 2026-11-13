"""PC01 payees + compensation_profiles (single tenant line).

Revision ID: pc01_payee_compensation
Revises: f03_custody_event_corrections_x5

PENDING: kept outside alembic_tenant/versions so the live graph keeps its single head.
Activation (move into versions/ plus pin/tooling update) and any execution against
tenant_demo/production need owner approval.
"""

from __future__ import annotations

from alembic_tenant.payee_compensation_ddl import (
    downgrade_payee_compensation,
    upgrade_payee_compensation,
)

revision = "pc01_payee_compensation"
down_revision = "f03_custody_event_corrections_x5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    upgrade_payee_compensation()


def downgrade() -> None:
    downgrade_payee_compensation()
