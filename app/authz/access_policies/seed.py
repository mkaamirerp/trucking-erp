"""Idempotent starter RBAC policies (sync Session)."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.authz.access_policies.starter_specs import STARTER_POLICY_SPECS, SYSTEM_ADMIN_POLICY_NAME, starter_policy_names
from app.models.rbac_policy import RbacPolicy, RbacPolicyCell

__all__ = [
    "STARTER_POLICY_SPECS",
    "SYSTEM_ADMIN_POLICY_NAME",
    "policy_cells_for_name",
    "seed_system_policies",
    "starter_policy_names",
]


def seed_system_policies(session: Session, tenant_id: int) -> dict[str, int]:
    """Create missing starter policies. Idempotent; never mutates existing rows."""
    name_to_id: dict[str, int] = {}
    for spec in STARTER_POLICY_SPECS:
        existing = session.scalar(
            select(RbacPolicy).where(
                RbacPolicy.tenant_id == tenant_id,
                RbacPolicy.name == spec.name,
            )
        )
        if existing is not None:
            name_to_id[spec.name] = int(existing.id)
            continue
        policy = RbacPolicy(
            tenant_id=tenant_id,
            name=spec.name,
            description=None,
            kind=spec.kind,
            created_by_member_source=None,
            created_by_member_id=None,
        )
        session.add(policy)
        session.flush()
        for item_id, value in spec.cells.items():
            session.add(RbacPolicyCell(policy_id=policy.id, item_id=item_id, value=value))
        name_to_id[spec.name] = int(policy.id)
    return name_to_id


def policy_cells_for_name(session: Session, tenant_id: int, policy_name: str) -> dict[str, str]:
    policy = session.scalar(
        select(RbacPolicy).where(
            RbacPolicy.tenant_id == tenant_id,
            RbacPolicy.name == policy_name,
        )
    )
    if policy is None:
        raise LookupError(f"policy not found: {policy_name!r}")
    rows = session.scalars(
        select(RbacPolicyCell).where(RbacPolicyCell.policy_id == policy.id)
    ).all()
    return {row.item_id: row.value for row in rows}
