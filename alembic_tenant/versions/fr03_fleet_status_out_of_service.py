"""Fleet status rework: "inactive" becomes "out_of_service" on trucks and trailers (data only).

Revision ID: fr03_fleet_status_out_of_service
Revises: fr02_fleet_lessor_asset_type

No schema change and no constraint. The downgrade maps out_of_service back to inactive.
"""

from __future__ import annotations

from alembic import op

revision = "fr03_fleet_status_out_of_service"
down_revision = "fr02_fleet_lessor_asset_type"
branch_labels = None
depends_on = None

TABLES = ("trucks", "trailers")


def upgrade() -> None:
    for table in TABLES:
        op.execute(f"UPDATE {table} SET status = 'out_of_service' WHERE status = 'inactive'")


def downgrade() -> None:
    for table in TABLES:
        op.execute(f"UPDATE {table} SET status = 'inactive' WHERE status = 'out_of_service'")
