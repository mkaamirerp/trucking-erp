"""Drop legacy platform_company_profiles (the company profile now lives in each company database).

Revision ID: 0048_drop_platform_company_profiles
Revises: 0047_owner_profile_address_link

Irreversible for data (a pg_dump was taken first); downgrade recreates the empty table only.
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0048_drop_platform_company_profiles"
down_revision: Union[str, Sequence[str], None] = "0047_owner_profile_address_link"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_table("platform_company_profiles")


def downgrade() -> None:
    op.create_table(
        "platform_company_profiles",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("tenant_id", sa.BigInteger(), sa.ForeignKey("platform_tenants.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("legal_name", sa.String(length=255), nullable=False),
        sa.Column("address_street", sa.String(length=255), nullable=False),
        sa.Column("address_city", sa.String(length=100), nullable=False),
        sa.Column("address_region", sa.String(length=100), nullable=False),
        sa.Column("address_postal", sa.String(length=20), nullable=False),
        sa.Column("address_country", sa.String(length=2), nullable=False),
        sa.Column("company_phone", sa.String(length=50), nullable=True),
        sa.Column("company_email", sa.String(length=255), nullable=True),
        sa.Column("usdot_number", sa.String(length=50), nullable=True),
        sa.Column("mc_number", sa.String(length=50), nullable=True),
        sa.Column("cvor_number", sa.String(length=50), nullable=True),
        sa.Column("operator_license", sa.String(length=100), nullable=True),
        sa.Column("hst_number", sa.String(length=50), nullable=True),
        sa.Column("w9_storage_key", sa.String(length=255), nullable=True),
        sa.Column("w9_original_filename", sa.String(length=255), nullable=True),
        sa.Column("setup_completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
