"""Platform owner profiles and tenant.owner_profile_id (control-plane owner identity).

Revision ID: 0046_platform_owner_profiles
Revises: 0045_platform_identity_link_type
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0046_platform_owner_profiles"
down_revision: Union[str, Sequence[str], None] = "0045_platform_identity_link_type"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "platform_owner_profiles",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("first_name", sa.String(length=100), nullable=False),
        sa.Column("last_name", sa.String(length=100), nullable=False),
        sa.Column("email", sa.String(length=254), nullable=False),
        sa.Column("email_normalized", sa.String(length=254), nullable=False),
        sa.Column("phone", sa.String(length=32), nullable=False),
        sa.Column("email_verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email_normalized", name="uq_platform_owner_profiles_email_normalized"),
    )
    op.create_index(
        "ix_platform_owner_profiles_email_normalized",
        "platform_owner_profiles",
        ["email_normalized"],
        unique=True,
    )
    op.add_column(
        "platform_tenants",
        sa.Column("owner_profile_id", sa.String(length=36), nullable=True),
    )
    op.create_foreign_key(
        "fk_platform_tenants_owner_profile_id",
        "platform_tenants",
        "platform_owner_profiles",
        ["owner_profile_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_index(
        "ix_platform_tenants_owner_profile_id",
        "platform_tenants",
        ["owner_profile_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_platform_tenants_owner_profile_id", table_name="platform_tenants")
    op.drop_constraint("fk_platform_tenants_owner_profile_id", "platform_tenants", type_="foreignkey")
    op.drop_column("platform_tenants", "owner_profile_id")
    op.drop_index("ix_platform_owner_profiles_email_normalized", table_name="platform_owner_profiles")
    op.drop_table("platform_owner_profiles")
