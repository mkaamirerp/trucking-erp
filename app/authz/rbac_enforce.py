"""Stored RBAC policy enforcement for pilot-gated routes (Step 4)."""

from __future__ import annotations

from typing import NoReturn

from fastapi import HTTPException
from sqlalchemy import select

from app.authz.casbin_stored import casbin_allowed, member_subject
from app.authz.loader import PolicyLoadError
from app.authz.policy_resolver import (
    MemberPolicySnapshot,
    PolicyCells,
    member_ref_from_current_user,
    membership_has_full_matrix_access,
)
from app.authz.rbac_schema import tenant_has_rbac_schema
from app.authz.rbac_seed import SYSTEM_ADMIN_POLICY_NAME
from app.core.config import settings
from app.deps.auth import CurrentUser
from app.deps.tenant_db import open_tenant_session_by_id
from app.models.rbac_policy import RbacMemberLimit, RbacMemberPolicy, RbacPolicy, RbacPolicyCell


def rbac_policy_enforcement_enabled() -> bool:
    return bool(settings.rbac_policy_enforcement)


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


async def enforce_stored_rbac(
    user: CurrentUser,
    tenant_id: int,
    resource: str,
    action: str,
    pilot_capabilities: frozenset[tuple[str, str]],
) -> None:
    """Fail closed with AUTHZ_* HTTP 403 detail when access is denied."""
    if (resource, action) not in pilot_capabilities:
        _closed("AUTHZ_UNAVAILABLE", "capability_not_in_pilot")
    if int(tenant_id) != int(user.tenant_id):
        _closed("AUTHZ_FORBIDDEN", "cross_tenant")
    if membership_has_full_matrix_access(user.role):
        return
    member_ref = member_ref_from_current_user(user)
    if member_ref is None:
        _closed("AUTHZ_UNAVAILABLE", "member_not_identified")
    async for tenant_db in open_tenant_session_by_id(int(tenant_id)):
        if not await tenant_has_rbac_schema(tenant_db):
            _closed("AUTHZ_UNAVAILABLE", "rbac_not_installed")
        snapshot = await _member_policy_snapshot(
            tenant_db,
            tenant_id=int(tenant_id),
            member_source=member_ref.source,
            member_id=member_ref.member_id,
            membership_role=user.role,
        )
        if snapshot is None:
            _closed("AUTHZ_UNAVAILABLE", "member_has_no_policy")
        try:
            allowed = casbin_allowed(
                snapshot,
                tenant_id=int(tenant_id),
                subject=member_subject(member_ref.source, member_ref.member_id),
                resource=resource,
                action=action,
            )
        except PolicyLoadError:
            _closed("AUTHZ_UNAVAILABLE", "policy_load_failed")
        if not allowed:
            _closed("AUTHZ_FORBIDDEN", "capability_denied")
        return
    _closed("AUTHZ_UNAVAILABLE", "tenant_db_unavailable")
