"""Merge ``tenant_workspace_members`` into ``tenant_users`` (workspace_status / workspace_role).

FMP / x5 sibling revisions call these helpers only — never both on one tenant.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op


def _table_exists(insp: sa.Inspector, name: str) -> bool:
    return name in insp.get_table_names()


def _column_names(insp: sa.Inspector, table: str) -> set[str]:
    return {c["name"] for c in insp.get_columns(table)}


def upgrade_merge_tenant_workspace_into_users() -> None:
    conn = op.get_bind()
    insp = sa.inspect(conn)

    if not _table_exists(insp, "tenant_users"):
        return

    cols = _column_names(insp, "tenant_users")
    if "workspace_status" not in cols:
        op.add_column(
            "tenant_users",
            sa.Column("workspace_status", sa.String(length=20), nullable=False, server_default="invited"),
        )
    if "workspace_role" not in cols:
        op.add_column(
            "tenant_users",
            sa.Column("workspace_role", sa.String(length=50), nullable=False, server_default="TENANT_MEMBER"),
        )

    if not _table_exists(insp, "tenant_workspace_members"):
        return

    conn.execute(
        sa.text(
            """
            UPDATE tenant_users AS tu
            SET
                workspace_status = twm.status,
                workspace_role = twm.role,
                updated_at = GREATEST(tu.updated_at, twm.updated_at)
            FROM tenant_workspace_members AS twm
            WHERE twm.tenant_id = tu.tenant_id
              AND twm.tenant_user_id = tu.id
            """
        )
    )

    unmapped_policy = conn.execute(
        sa.text(
            """
            SELECT r.id, r.tenant_id, r.member_id
            FROM rbac_member_policies AS r
            WHERE r.member_source = 'tenant'
              AND NOT EXISTS (
                    SELECT 1
                    FROM tenant_workspace_members AS twm
                    WHERE twm.tenant_id = r.tenant_id
                      AND twm.id = r.member_id
                )
            LIMIT 1
            """
        )
    ).first()
    if unmapped_policy is not None:
        raise RuntimeError(
            "refusing merge: rbac_member_policies tenant row cannot map to tenant_workspace_members "
            f"(id={unmapped_policy[0]} tenant_id={unmapped_policy[1]} member_id={unmapped_policy[2]})"
        )

    unmapped_limit = conn.execute(
        sa.text(
            """
            SELECT r.tenant_id, r.member_id, r.item_id
            FROM rbac_member_limits AS r
            WHERE r.member_source = 'tenant'
              AND NOT EXISTS (
                    SELECT 1
                    FROM tenant_workspace_members AS twm
                    WHERE twm.tenant_id = r.tenant_id
                      AND twm.id = r.member_id
                )
            LIMIT 1
            """
        )
    ).first()
    if unmapped_limit is not None:
        raise RuntimeError(
            "refusing merge: rbac_member_limits tenant row cannot map to tenant_workspace_members "
            f"(tenant_id={unmapped_limit[0]} member_id={unmapped_limit[1]} item_id={unmapped_limit[2]})"
        )

    conn.execute(
        sa.text(
            """
            UPDATE rbac_member_policies AS r
            SET member_id = twm.tenant_user_id
            FROM tenant_workspace_members AS twm
            WHERE r.member_source = 'tenant'
              AND r.tenant_id = twm.tenant_id
              AND r.member_id = twm.id
            """
        )
    )

    conn.execute(
        sa.text(
            """
            UPDATE rbac_member_limits AS r
            SET member_id = twm.tenant_user_id
            FROM tenant_workspace_members AS twm
            WHERE r.member_source = 'tenant'
              AND r.tenant_id = twm.tenant_id
              AND r.member_id = twm.id
            """
        )
    )

    op.drop_index("ix_twm_tenant_status", table_name="tenant_workspace_members")
    op.drop_table("tenant_workspace_members")

    op.create_index(
        "ix_tenant_users_tenant_workspace_status",
        "tenant_users",
        ["tenant_id", "workspace_status"],
        unique=False,
    )


def downgrade_merge_tenant_workspace_into_users() -> None:
    conn = op.get_bind()
    insp = sa.inspect(conn)

    if not _table_exists(insp, "tenant_users"):
        return

    cols = _column_names(insp, "tenant_users")
    if "workspace_status" not in cols or "workspace_role" not in cols:
        return

    indexes = {i["name"] for i in insp.get_indexes("tenant_users")}
    if "ix_tenant_users_tenant_workspace_status" in indexes:
        op.drop_index("ix_tenant_users_tenant_workspace_status", table_name="tenant_users")

    if not _table_exists(insp, "tenant_workspace_members"):
        op.create_table(
            "tenant_workspace_members",
            sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
            sa.Column("tenant_id", sa.Integer(), nullable=False, index=True),
            sa.Column(
                "tenant_user_id",
                sa.BigInteger(),
                sa.ForeignKey("tenant_users.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("status", sa.String(20), nullable=False, server_default="invited"),
            sa.Column("role", sa.String(50), nullable=False, server_default="TENANT_MEMBER"),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
            sa.UniqueConstraint("tenant_id", "tenant_user_id", name="uq_twm_tenant_user"),
        )
        op.create_index("ix_twm_tenant_status", "tenant_workspace_members", ["tenant_id", "status"], unique=False)

        conn.execute(
            sa.text(
                """
                INSERT INTO tenant_workspace_members (
                    tenant_id, tenant_user_id, status, role, created_at, updated_at
                )
                SELECT
                    tenant_id,
                    id,
                    workspace_status,
                    workspace_role,
                    created_at,
                    updated_at
                FROM tenant_users
                """
            )
        )

        conn.execute(
            sa.text(
                """
                UPDATE rbac_member_policies AS r
                SET member_id = twm.id
                FROM tenant_workspace_members AS twm
                WHERE r.member_source = 'tenant'
                  AND r.tenant_id = twm.tenant_id
                  AND r.member_id = twm.tenant_user_id
                """
            )
        )

        conn.execute(
            sa.text(
                """
                UPDATE rbac_member_limits AS r
                SET member_id = twm.id
                FROM tenant_workspace_members AS twm
                WHERE r.member_source = 'tenant'
                  AND r.tenant_id = twm.tenant_id
                  AND r.member_id = twm.tenant_user_id
                """
            )
        )

    op.drop_column("tenant_users", "workspace_role")
    op.drop_column("tenant_users", "workspace_status")
