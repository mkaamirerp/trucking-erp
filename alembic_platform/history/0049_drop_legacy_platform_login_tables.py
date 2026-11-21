"""Drop the legacy platform-login tables (checkpoint B: company people live only in the company database).

Revision ID: 0049_drop_legacy_platform_login
Revises: 0048_drop_platform_company_profiles

Dropped: platform_tenant_user_map, tenant_memberships, platform_tenant_members, user_invites.
platform_users and platform_admins stay (platform admins only). Downgrade recreates the empty tables.
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0049_drop_legacy_platform_login"
down_revision: Union[str, Sequence[str], None] = "0048_drop_platform_company_profiles"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_table("user_invites")
    op.drop_table("platform_tenant_user_map")
    op.drop_table("tenant_memberships")
    op.drop_table("platform_tenant_members")


def downgrade() -> None:
    now = sa.text("now()")
    op.create_table(
        "platform_tenant_members",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("tenant_id", sa.BigInteger(), sa.ForeignKey("platform_tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("platform_user_id", sa.String(36), sa.ForeignKey("platform_users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("role", sa.String(50), nullable=False, server_default="TENANT_OWNER"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=now, nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=now, nullable=False),
        sa.UniqueConstraint("tenant_id", "platform_user_id", name="uq_platform_tenant_member_unique"),
    )
    op.create_table(
        "tenant_memberships",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("platform_users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("tenant_id", sa.BigInteger(), sa.ForeignKey("platform_tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="active"),
        sa.Column("joined_at", sa.DateTime(timezone=True), server_default=now, nullable=False),
        sa.Column("is_break_glass_owner", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.UniqueConstraint("user_id", "tenant_id", name="uq_tenant_memberships_user_tenant"),
    )
    op.create_table(
        "platform_tenant_user_map",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("platform_user_id", sa.String(36), sa.ForeignKey("platform_users.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("tenant_id", sa.BigInteger(), sa.ForeignKey("platform_tenants.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("tenant_user_id", sa.BigInteger(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=now, nullable=False),
        sa.UniqueConstraint("platform_user_id", "tenant_id", name="uq_ptum_platform_tenant"),
        sa.UniqueConstraint("tenant_id", "tenant_user_id", name="uq_ptum_tenant_tuser"),
    )
    op.create_table(
        "user_invites",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("token_hash", sa.String(64), nullable=False, unique=True, index=True),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("platform_users.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("tenant_id", sa.BigInteger(), sa.ForeignKey("platform_tenants.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("inviter_user_id", sa.String(36), sa.ForeignKey("platform_users.id", ondelete="SET NULL"), nullable=True, index=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=now, nullable=False),
    )
