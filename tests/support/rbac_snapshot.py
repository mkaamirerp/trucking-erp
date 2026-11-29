"""Test helper: load stored RBAC policy rows into resolver snapshots (moved from app/authz/rbac_load.py, row 16)."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.authz.access_policies.resolver import MemberPolicySnapshot, PolicyCells
from app.authz.access_policies.seed import SYSTEM_ADMIN_POLICY_NAME
from app.models.rbac_policy import RbacPolicy, RbacPolicyCell


def _cells_from_policy(session: Session, policy: RbacPolicy) -> PolicyCells:
    rows = session.scalars(
        select(RbacPolicyCell).where(RbacPolicyCell.policy_id == policy.id)
    ).all()
    values = {row.item_id: row.value for row in rows}  # type: ignore[misc]
    return PolicyCells(values=values)


def snapshot_from_policy_names(
    session: Session,
    tenant_id: int,
    policy_names: tuple[str, ...],
    *,
    membership_role: str | None = "TENANT_MEMBER",
    limits: dict | None = None,
) -> MemberPolicySnapshot:
    policies: list[PolicyCells] = []
    include_admin_only = SYSTEM_ADMIN_POLICY_NAME in policy_names
    for name in policy_names:
        policy = session.scalar(
            select(RbacPolicy).where(
                RbacPolicy.tenant_id == tenant_id,
                RbacPolicy.name == name,
            )
        )
        if policy is None:
            raise LookupError(f"policy not found: {name!r}")
        policies.append(_cells_from_policy(session, policy))
    return MemberPolicySnapshot(
        membership_role=membership_role,
        policies=tuple(policies),
        limits=limits or {},
        include_admin_only=include_admin_only,
    )
