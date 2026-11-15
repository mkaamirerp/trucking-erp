"""Fleet round 2: rental/lease company details on trucks and trailers, asset type on trucks.

Revision ID: fr02_fleet_lessor_asset_type
Revises: fr01_registration_owner_names

All columns are optional free text with no constraints.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "fr02_fleet_lessor_asset_type"
down_revision = "fr01_registration_owner_names"
branch_labels = None
depends_on = None

LESSOR_COLUMNS = (
    ("lessor_name", 255),
    ("lessor_address", 500),
    ("lessor_phone", 50),
    ("lessor_email", 255),
    ("lessor_fax", 50),
)


def upgrade() -> None:
    op.add_column("trucks", sa.Column("asset_type", sa.String(length=100), nullable=True))
    for table in ("trucks", "trailers"):
        for name, length in LESSOR_COLUMNS:
            op.add_column(table, sa.Column(name, sa.String(length=length), nullable=True))


def downgrade() -> None:
    for table in ("trailers", "trucks"):
        for name, _ in reversed(LESSOR_COLUMNS):
            op.drop_column(table, name)
    op.drop_column("trucks", "asset_type")
