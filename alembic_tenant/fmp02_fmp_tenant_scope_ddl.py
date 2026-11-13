"""Shared DDL: FMP tenant-scoped composite FK. Used by the FMP and x5 tenant lineage revisions."""

from __future__ import annotations

from alembic import op


def upgrade_ddl() -> None:
    op.create_unique_constraint(
        "uq_fmp_tenant_id",
        "future_movement_plans",
        ["tenant_id", "id"],
    )
    op.create_foreign_key(
        "fk_fmpl_plan_tenant",
        "future_movement_plan_loads",
        "future_movement_plans",
        ["tenant_id", "plan_id"],
        ["tenant_id", "id"],
        ondelete="CASCADE",
    )


def downgrade_ddl() -> None:
    op.drop_constraint("fk_fmpl_plan_tenant", "future_movement_plan_loads", type_="foreignkey")
    op.drop_constraint("uq_fmp_tenant_id", "future_movement_plans", type_="unique")
