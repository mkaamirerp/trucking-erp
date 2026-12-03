"""A job role is always chosen by a person: no DRIVER default, and none is allowed until approval (GR-6 A10).

Revision ID: rr01_no_default_role
Revises: pf01_pay_frequency_no_default
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "rr01_no_default_role"
down_revision = "pf01_pay_frequency_no_default"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column(
        "person_applications", "requested_role_code",
        existing_type=sa.String(50), server_default=None, nullable=True,
    )


def downgrade() -> None:
    # The old schema cannot hold "no role": those rows get the old default back.
    op.execute("UPDATE person_applications SET requested_role_code = 'DRIVER' WHERE requested_role_code IS NULL")
    op.alter_column(
        "person_applications", "requested_role_code",
        existing_type=sa.String(50), server_default="DRIVER", nullable=False,
    )
