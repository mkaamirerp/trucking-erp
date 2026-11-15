"""Fleet: registered owner and plate owner names (from the vehicle registration) on trucks and trailers.

Revision ID: fr01_registration_owner_names
Revises: cp01_company_profile

Two optional text columns on each table. The Ontario permit names a registered owner (vehicle portion) and a plate
owner (plate portion); both are free text and independent of owner_person_id.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "fr01_registration_owner_names"
down_revision = "cp01_company_profile"
branch_labels = None
depends_on = None

TABLES = ("trucks", "trailers")
COLUMNS = ("registered_owner_name", "plate_owner_name")


def upgrade() -> None:
    for table in TABLES:
        for col in COLUMNS:
            op.add_column(table, sa.Column(col, sa.String(length=255), nullable=True))


def downgrade() -> None:
    for table in TABLES:
        for col in reversed(COLUMNS):
            op.drop_column(table, col)
