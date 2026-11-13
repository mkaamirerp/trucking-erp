"""Company profile in the company's own database (one row per company).

Revision ID: cp01_company_profile
Revises: f03_custody_event_corrections_x5

Holds the company's own legal/contact/tax details (address, phone, email, USDOT, MC, CVOR, operator licence,
HST, W9). The platform keeps only the owner profile + company name.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "cp01_company_profile"
down_revision = "f03_custody_event_corrections_x5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "company_profile",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("tenant_id", sa.Integer(), nullable=False),
        sa.Column("legal_name", sa.String(length=255), nullable=False),
        sa.Column("address_street", sa.String(length=255), nullable=True),
        sa.Column("address_city", sa.String(length=100), nullable=True),
        sa.Column("address_region", sa.String(length=100), nullable=True),
        sa.Column("address_postal", sa.String(length=20), nullable=True),
        sa.Column("address_country", sa.String(length=2), nullable=True),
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
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("tenant_id", name="uq_company_profile_tenant_id"),
    )


def downgrade() -> None:
    op.drop_table("company_profile")
