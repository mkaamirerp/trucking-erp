"""Shared DDL for RBAC policy foundation (FMP and x5 sibling revisions)."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op


def upgrade_rbac_policy_foundation() -> None:
    op.create_table(
        "rbac_policies",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("tenant_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("created_by_member_source", sa.String(length=16), nullable=True),
        sa.Column("created_by_member_id", sa.BigInteger(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("tenant_id", "name", name="uq_rbac_policies_tenant_name"),
    )
    op.create_index("ix_rbac_policies_tenant_id", "rbac_policies", ["tenant_id"])

    op.create_table(
        "rbac_policy_cells",
        sa.Column("policy_id", sa.BigInteger(), nullable=False),
        sa.Column("item_id", sa.String(length=32), nullable=False),
        sa.Column("value", sa.String(length=8), nullable=False),
        sa.ForeignKeyConstraint(["policy_id"], ["rbac_policies.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("policy_id", "item_id"),
    )

    op.create_table(
        "rbac_member_policies",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("tenant_id", sa.Integer(), nullable=False),
        sa.Column("member_source", sa.String(length=16), nullable=False),
        sa.Column("member_id", sa.BigInteger(), nullable=False),
        sa.Column("policy_id", sa.BigInteger(), nullable=False),
        sa.ForeignKeyConstraint(["policy_id"], ["rbac_policies.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "tenant_id",
            "member_source",
            "member_id",
            "policy_id",
            name="uq_rbac_member_policies_member_policy",
        ),
    )
    op.create_index("ix_rbac_member_policies_tenant_id", "rbac_member_policies", ["tenant_id"])
    op.create_index(
        "ix_rbac_member_policies_member",
        "rbac_member_policies",
        ["tenant_id", "member_source", "member_id"],
    )

    op.create_table(
        "rbac_member_limits",
        sa.Column("tenant_id", sa.Integer(), nullable=False),
        sa.Column("member_source", sa.String(length=16), nullable=False),
        sa.Column("member_id", sa.BigInteger(), nullable=False),
        sa.Column("item_id", sa.String(length=32), nullable=False),
        sa.Column("cap", sa.String(length=8), nullable=False),
        sa.PrimaryKeyConstraint("member_source", "member_id", "item_id"),
    )
    op.create_index("ix_rbac_member_limits_tenant_id", "rbac_member_limits", ["tenant_id"])
    op.create_index(
        "ix_rbac_member_limits_member",
        "rbac_member_limits",
        ["tenant_id", "member_source", "member_id"],
    )


def downgrade_rbac_policy_foundation() -> None:
    op.drop_index("ix_rbac_member_limits_member", table_name="rbac_member_limits")
    op.drop_index("ix_rbac_member_limits_tenant_id", table_name="rbac_member_limits")
    op.drop_table("rbac_member_limits")
    op.drop_index("ix_rbac_member_policies_member", table_name="rbac_member_policies")
    op.drop_index("ix_rbac_member_policies_tenant_id", table_name="rbac_member_policies")
    op.drop_table("rbac_member_policies")
    op.drop_table("rbac_policy_cells")
    op.drop_index("ix_rbac_policies_tenant_id", table_name="rbac_policies")
    op.drop_table("rbac_policies")
