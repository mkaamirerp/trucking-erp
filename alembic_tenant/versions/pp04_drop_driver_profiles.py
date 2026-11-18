"""People: drop driver_profiles (licence facts live on person_credentials) — rename sheet row 4.

Revision ID: pp04_drop_driver_profiles
Revises: fr04_fleet_unit_history_normalize

driver_profiles only duplicated licence number/region/expiry that person_credentials already owns. The table is
dropped only when empty: a tenant that still has rows stops here, so no licence data is lost silently.
Downgrade recreates the empty table.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "pp04_drop_driver_profiles"
down_revision = "fr04_fleet_unit_history_normalize"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    if not sa.inspect(bind).has_table("driver_profiles"):
        return
    if bind.execute(sa.text("SELECT EXISTS (SELECT 1 FROM driver_profiles)")).scalar():
        raise RuntimeError(
            "driver_profiles still has rows; copy their licence data to person_credentials before dropping it."
        )
    op.drop_table("driver_profiles")


def downgrade() -> None:
    if sa.inspect(op.get_bind()).has_table("driver_profiles"):
        return
    op.create_table(
        "driver_profiles",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("tenant_id", sa.Integer(), nullable=False),
        sa.Column("person_id", sa.BigInteger(), nullable=False),
        sa.Column("license_number", sa.String(100), nullable=True),
        sa.Column("license_region", sa.String(100), nullable=True),
        sa.Column("license_expiry", sa.Date(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["tenant_id", "person_id"],
            ["people.tenant_id", "people.id"],
            name="fk_driver_profiles_tenant_person_to_people",
            ondelete="CASCADE",
        ),
    )
    op.create_index("ix_driver_profiles_tenant_id", "driver_profiles", ["tenant_id"])
    op.create_index("ix_driver_profiles_person_id", "driver_profiles", ["person_id"], unique=True)
