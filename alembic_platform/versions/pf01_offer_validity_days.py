"""Company setting: how many days a sent offer stays valid (owner 2026-12-07; default 14).

Follows the existing doc_request_link_expiry_days precedent. Applies to newly sent offers only; each sent offer records
its own actual expiry.

Revision ID: pf01_offer_validity_days
Revises: platform_baseline_0050
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "pf01_offer_validity_days"
down_revision = "platform_baseline_0050"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("platform_tenants", sa.Column("offer_validity_days", sa.Integer(), server_default="14", nullable=False))
    op.create_check_constraint("ck_platform_tenants_offer_validity_days", "platform_tenants", "offer_validity_days BETWEEN 1 AND 90")


def downgrade() -> None:
    op.drop_constraint("ck_platform_tenants_offer_validity_days", "platform_tenants", type_="check")
    op.drop_column("platform_tenants", "offer_validity_days")
