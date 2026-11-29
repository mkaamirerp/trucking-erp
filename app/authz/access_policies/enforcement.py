"""Stored RBAC policy enforcement for pilot-gated routes (Step 4)."""

from __future__ import annotations

from typing import NoReturn

from fastapi import HTTPException
from sqlalchemy import select

from app.authz.access_policies.casbin_rows import casbin_allowed, member_subject
from app.authz.loader import PolicyLoadError
from app.authz.access_policies.resolver import (
    MemberPolicySnapshot,
    PolicyCells,
    member_ref_from_current_user,
    membership_has_full_matrix_access,
)
from app.authz.access_policies.schema import tenant_has_rbac_schema
from app.authz.access_policies.seed import SYSTEM_ADMIN_POLICY_NAME
from app.core.config import settings
from app.deps.auth import CurrentUser
from app.deps.tenant_db import open_tenant_session_by_id
from app.models.rbac_policy import RbacMemberLimit, RbacMemberPolicy, RbacPolicy, RbacPolicyCell


def casbin_enforcement_enabled() -> bool:
    return bool(settings.casbin_enforcement)


def _closed(code: str, reason: str) -> NoReturn:
    raise HTTPException(
        status_code=403,
        detail={"code": code, "reason": reason},
    )


async def _load_policy_cells(tenant_db, policy_id: int) -> dict[str, str]:
    rows = (
        await tenant_db.scalars(select(RbacPolicyCell).where(RbacPolicyCell.policy_id == policy_id))
    ).all()
    return {row.item_id: row.value for row in rows}


async def _member_policy_snapshot(
    tenant_db,
    *,
    tenant_id: int,
    member_source: str,
    member_id: int,
    membership_role: str | None,
) -> MemberPolicySnapshot | None:
    attach = (
        await tenant_db.scalars(
            select(RbacMemberPolicy).where(
                RbacMemberPolicy.tenant_id == tenant_id,
                RbacMemberPolicy.member_source == member_source,
                RbacMemberPolicy.member_id == member_id,
            )
        )
    ).all()
    if not attach:
        return None
    policies: list[PolicyCells] = []
    include_admin_only = False
    for row in attach:
        policy = await tenant_db.scalar(
            select(RbacPolicy).where(
                RbacPolicy.tenant_id == tenant_id,
                RbacPolicy.id == int(row.policy_id),
            )
        )
        if policy is None:
            continue
        cells = await _load_policy_cells(tenant_db, int(policy.id))
        policies.append(PolicyCells(values=cells))
        if policy.name == SYSTEM_ADMIN_POLICY_NAME:
            include_admin_only = True
    limits_rows = (
        await tenant_db.scalars(
            select(RbacMemberLimit).where(
                RbacMemberLimit.tenant_id == tenant_id,
                RbacMemberLimit.member_source == member_source,
                RbacMemberLimit.member_id == member_id,
            )
        )
    ).all()
    limits = {row.item_id: row.cap for row in limits_rows}
    return MemberPolicySnapshot(
        membership_role=membership_role,
        policies=tuple(policies),
        limits=limits,
        include_admin_only=include_admin_only,
    )


async def stored_policy_decision(
    user: CurrentUser,
    tenant_id: int,
    resource: str,
    action: str,
) -> bool | None:
    """Casbin decision from the member's stored Access Policies (company DB tables).

    True = allowed, False = denied by the member's policies, None = no stored policy applies (member not identified,
    Access Policies not installed in this company, or nothing attached): the caller then uses the role defaults.
    Admin roles hold the full matrix. A Casbin load error fails closed (403).
    """
    if membership_has_full_matrix_access(user.role):
        return True
    member_ref = member_ref_from_current_user(user)
    if member_ref is None:
        return None
    async for tenant_db in open_tenant_session_by_id(int(tenant_id)):
        if not await tenant_has_rbac_schema(tenant_db):
            return None
        snapshot = await _member_policy_snapshot(
            tenant_db,
            tenant_id=int(tenant_id),
            member_source=member_ref.source,
            member_id=member_ref.member_id,
            membership_role=user.role,
        )
        if snapshot is None:
            return None
        try:
            return casbin_allowed(
                snapshot,
                tenant_id=int(tenant_id),
                subject=member_subject(member_ref.source, member_ref.member_id),
                resource=resource,
                action=action,
            )
        except PolicyLoadError:
            _closed("AUTHZ_UNAVAILABLE", "policy_load_failed")
    _closed("AUTHZ_UNAVAILABLE", "tenant_db_unavailable")
