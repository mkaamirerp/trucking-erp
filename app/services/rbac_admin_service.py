"""RBAC admin API business logic (tenant DB + platform member reads)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.authz.matrix_items import CATALOG, LOCKED_ITEM_IDS, MATRIX_ITEMS
from app.authz.policy_resolver import PolicyCells
from app.authz.rbac_effective import resolve_effective_access
from app.authz.rbac_starter_specs import STARTER_POLICY_SPECS, SYSTEM_ADMIN_POLICY_NAME
from app.authz.rbac_validate import validate_cell_value, validate_limit_cap
from app.deps.admin import TENANT_ADMIN_ROLES, is_tenant_admin
from app.models.driver import Driver
from app.models.person import Person, PersonRole
from app.models.person_application import PersonApplication
from app.models.platform import PlatformTenant, PlatformTenantMember, PlatformUser
from app.models.rbac_policy import RbacMemberLimit, RbacMemberPolicy, RbacPolicy, RbacPolicyCell
from app.models.tenant import AuditEvent
from app.models.tenant_auth import TenantUser
from app.services.audit_events import write_audit_event
from app.services.tenant_auth_constants import tenant_uses_tenant_db_auth

ITEM_UI_TAGS: dict[str, str] = {
    "l_rates": "Audited",
    "l_parse": "Paid AI",
    "l_cancel": "Admin default",
    "d_equip": "Audited",
    "t_assign": "Audited",
    "t_cust": "Audited",
    "t_cancel": "Admin default",
    "y_comp": "Sensitive",
    "f_setup": "Admin default",
}

KNOWN_GAP_ITEMS = frozenset({"l_rates", "d_equip", "y_mile"})

KNOWN_GAPS_META = (
    {"id": "A", "item_id": "l_rates", "summary": "Rates share loads.records/update with stops (Gap A)."},
    {"id": "B", "item_id": "d_equip", "summary": "Equipment confirm shares assets.trucks/manage (Gap B)."},
    {"id": "C", "item_id": "y_mile", "summary": "Mileage/hours mapped to payroll.entries (Gap C)."},
)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _policy_locked(policy: RbacPolicy) -> bool:
    return policy.kind == "system"


def _policy_snapshot(policy: RbacPolicy, cells: dict[str, str]) -> dict[str, Any]:
    return {
        "id": int(policy.id),
        "name": policy.name,
        "kind": policy.kind,
        "cells": cells,
    }


async def _load_policy_cells(db: AsyncSession, policy_id: int) -> dict[str, str]:
    rows = (
        await db.scalars(select(RbacPolicyCell).where(RbacPolicyCell.policy_id == policy_id))
    ).all()
    return {row.item_id: row.value for row in rows}


async def _get_policy_or_404(db: AsyncSession, tenant_id: int, policy_id: int) -> RbacPolicy:
    policy = await db.scalar(
        select(RbacPolicy).where(RbacPolicy.tenant_id == tenant_id, RbacPolicy.id == policy_id)
    )
    if policy is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"detail": "Policy not found", "code": "POLICY_NOT_FOUND"},
        )
    return policy


async def seed_system_policies_async(
    db: AsyncSession,
    tenant_id: int,
    *,
    actor_member_id: int | None = None,
    request_id: str | None = None,
) -> list[str]:
    created: list[str] = []
    for spec in STARTER_POLICY_SPECS:
        existing = await db.scalar(
            select(RbacPolicy).where(
                RbacPolicy.tenant_id == tenant_id,
                RbacPolicy.name == spec.name,
            )
        )
        if existing is not None:
            continue
        policy = RbacPolicy(
            tenant_id=tenant_id,
            name=spec.name,
            description=None,
            kind=spec.kind,
        )
        db.add(policy)
        await db.flush()
        for item_id, value in spec.cells.items():
            db.add(RbacPolicyCell(policy_id=policy.id, item_id=item_id, value=value))
        created.append(spec.name)
    if created:
        await write_audit_event(
            db,
            tenant_id=tenant_id,
            module="rbac",
            entity_type="rbac_policy",
            entity_id="seed",
            entity_label="System policies",
            action="policy_seeded",
            source="api",
            actor_user_id=actor_member_id,
            request_id=request_id,
            changed_fields={"created": {"before": None, "after": created}},
            best_effort=False,
        )
    return created


async def build_matrix(db: AsyncSession, tenant_id: int) -> dict[str, Any]:
    items = [
        {
            "id": item.id,
            "area": item.area,
            "name": item.name,
            "description": item.description,
            "type": item.item_type,
            "tag": ITEM_UI_TAGS.get(item.id),
            "known_gap": item.id in KNOWN_GAP_ITEMS,
        }
        for item in CATALOG
    ]
    policies_rows = (
        await db.scalars(
            select(RbacPolicy)
            .where(RbacPolicy.tenant_id == tenant_id)
            .order_by(RbacPolicy.name)
        )
    ).all()
    policies_out = []
    for policy in policies_rows:
        cells = await _load_policy_cells(db, int(policy.id))
        member_count = await db.scalar(
            select(func.count())
            .select_from(RbacMemberPolicy)
            .where(
                RbacMemberPolicy.tenant_id == tenant_id,
                RbacMemberPolicy.policy_id == policy.id,
            )
        )
        policies_out.append(
            {
                "id": int(policy.id),
                "name": policy.name,
                "description": policy.description,
                "kind": policy.kind,
                "locked": _policy_locked(policy),
                "cells": cells,
                "member_count": int(member_count or 0),
                "updated_at": policy.updated_at,
            }
        )
    return {"items": items, "policies": policies_out, "known_gaps": list(KNOWN_GAPS_META)}


async def create_custom_policy(
    db: AsyncSession,
    *,
    tenant_id: int,
    name: str,
    description: str | None,
    copy_from_policy_id: int,
    actor_member_id: int | None,
    request_id: str | None,
) -> RbacPolicy:
    name_norm = name.strip()
    dup = await db.scalar(
        select(RbacPolicy.id).where(
            RbacPolicy.tenant_id == tenant_id,
            func.lower(RbacPolicy.name) == name_norm.lower(),
        )
    )
    if dup is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"detail": "Policy name already exists", "code": "POLICY_NAME_CONFLICT"},
        )
    source = await _get_policy_or_404(db, tenant_id, copy_from_policy_id)
    source_cells = await _load_policy_cells(db, int(source.id))
    policy = RbacPolicy(
        tenant_id=tenant_id,
        name=name_norm,
        description=description,
        kind="custom",
        created_by_member_source="platform" if actor_member_id else None,
        created_by_member_id=actor_member_id,
    )
    db.add(policy)
    await db.flush()
    for item_id, value in source_cells.items():
        db.add(RbacPolicyCell(policy_id=policy.id, item_id=item_id, value=value))
    after_cells = dict(source_cells)
    await write_audit_event(
        db,
        tenant_id=tenant_id,
        module="rbac",
        entity_type="rbac_policy",
        entity_id=str(policy.id),
        action="policy_created",
        source="api",
        actor_user_id=actor_member_id,
        request_id=request_id,
        snapshot_after=_policy_snapshot(policy, after_cells),
        changed_fields={"name": {"before": None, "after": name_norm}},
        best_effort=False,
    )
    return policy


async def update_custom_policy(
    db: AsyncSession,
    *,
    tenant_id: int,
    policy_id: int,
    name: str | None,
    description: str | None,
    cells: dict[str, str] | None,
    expected_updated_at: datetime,
    actor_member_id: int | None,
    request_id: str | None,
) -> RbacPolicy:
    policy = await _get_policy_or_404(db, tenant_id, policy_id)
    if _policy_locked(policy):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"detail": "System policies cannot be edited", "code": "POLICY_LOCKED"},
        )
    if policy.updated_at.replace(tzinfo=timezone.utc) != expected_updated_at.astimezone(timezone.utc):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"detail": "Policy was changed by someone else", "code": "STALE_POLICY"},
        )
    before_cells = await _load_policy_cells(db, int(policy.id))
    before = _policy_snapshot(policy, before_cells)
    changed: dict[str, Any] = {}
    if name is not None and name.strip() != policy.name:
        dup = await db.scalar(
            select(RbacPolicy.id).where(
                RbacPolicy.tenant_id == tenant_id,
                func.lower(RbacPolicy.name) == name.strip().lower(),
                RbacPolicy.id != policy.id,
            )
        )
        if dup is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={"detail": "Policy name already exists", "code": "POLICY_NAME_CONFLICT"},
            )
        changed["name"] = {"before": policy.name, "after": name.strip()}
        policy.name = name.strip()
    if description is not None:
        changed["description"] = {"before": policy.description, "after": description}
        policy.description = description
    if cells:
        for item_id, raw in cells.items():
            value = validate_cell_value(item_id, raw)
            existing = await db.scalar(
                select(RbacPolicyCell).where(
                    RbacPolicyCell.policy_id == policy.id,
                    RbacPolicyCell.item_id == item_id,
                )
            )
            if existing is None:
                db.add(RbacPolicyCell(policy_id=policy.id, item_id=item_id, value=value))
                changed.setdefault("cells", {})[item_id] = {"before": None, "after": value}
            elif existing.value != value:
                changed.setdefault("cells", {})[item_id] = {"before": existing.value, "after": value}
                existing.value = value
    policy.updated_at = _utcnow()
    after_cells = await _load_policy_cells(db, int(policy.id))
    await write_audit_event(
        db,
        tenant_id=tenant_id,
        module="rbac",
        entity_type="rbac_policy",
        entity_id=str(policy.id),
        action="policy_updated",
        source="api",
        actor_user_id=actor_member_id,
        request_id=request_id,
        snapshot_before=before,
        snapshot_after=_policy_snapshot(policy, after_cells),
        changed_fields=changed or {"touch": {"before": None, "after": "updated"}},
        best_effort=False,
    )
    return policy


async def delete_custom_policy(
    db: AsyncSession,
    *,
    tenant_id: int,
    policy_id: int,
    actor_member_id: int | None,
    request_id: str | None,
) -> None:
    policy = await _get_policy_or_404(db, tenant_id, policy_id)
    if _policy_locked(policy):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"detail": "System policies cannot be deleted", "code": "POLICY_LOCKED"},
        )
    in_use = await db.scalar(
        select(func.count())
        .select_from(RbacMemberPolicy)
        .where(
            RbacMemberPolicy.tenant_id == tenant_id,
            RbacMemberPolicy.policy_id == policy.id,
        )
    )
    if int(in_use or 0) > 0:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"detail": "Policy is attached to members", "code": "POLICY_IN_USE"},
        )
    before_cells = await _load_policy_cells(db, int(policy.id))
    policy_name = policy.name
    before = _policy_snapshot(policy, before_cells)
    await db.execute(delete(RbacPolicyCell).where(RbacPolicyCell.policy_id == policy.id))
    await db.delete(policy)
    await write_audit_event(
        db,
        tenant_id=tenant_id,
        module="rbac",
        entity_type="rbac_policy",
        entity_id=str(policy_id),
        action="policy_deleted",
        source="api",
        actor_user_id=actor_member_id,
        request_id=request_id,
        snapshot_before=before,
        changed_fields={"deleted": {"before": policy_name, "after": None}},
        best_effort=False,
    )


async def _member_role_platform(
    platform_db: AsyncSession, tenant_id: int, member_id: int
) -> tuple[PlatformTenantMember, PlatformUser]:
    ptm = await platform_db.scalar(
        select(PlatformTenantMember)
        .where(
            PlatformTenantMember.tenant_id == tenant_id,
            PlatformTenantMember.id == member_id,
        )
        .options(selectinload(PlatformTenantMember.platform_user))
    )
    if ptm is None or ptm.platform_user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"detail": "Member not found", "code": "MEMBER_NOT_FOUND"},
        )
    return ptm, ptm.platform_user


async def _member_role_tenant_local(
    tenant_db: AsyncSession, tenant_id: int, member_id: int
) -> TenantUser:
    tu = await tenant_db.scalar(
        select(TenantUser).where(
            TenantUser.tenant_id == tenant_id,
            TenantUser.id == member_id,
        )
    )
    if tu is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"detail": "Member not found", "code": "MEMBER_NOT_FOUND"},
        )
    return tu


async def list_rbac_members(
    platform_db: AsyncSession,
    tenant_db: AsyncSession,
    tenant_id: int,
    tenant: PlatformTenant,
) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    ptms = (
        await platform_db.scalars(
            select(PlatformTenantMember)
            .where(PlatformTenantMember.tenant_id == tenant_id)
            .options(selectinload(PlatformTenantMember.platform_user))
        )
    ).all()
    for ptm in ptms:
        user = ptm.platform_user
        display = (
            (getattr(user, "username", None) or "").strip()
            or f"{(user.first_name or '')} {(user.last_name or '')}".strip()
            or user.email
        )
        policy_ids = list(
            await tenant_db.scalars(
                select(RbacMemberPolicy.policy_id).where(
                    RbacMemberPolicy.tenant_id == tenant_id,
                    RbacMemberPolicy.member_source == "platform",
                    RbacMemberPolicy.member_id == ptm.id,
                )
            )
        )
        limits_rows = (
            await tenant_db.scalars(
                select(RbacMemberLimit).where(
                    RbacMemberLimit.tenant_id == tenant_id,
                    RbacMemberLimit.member_source == "platform",
                    RbacMemberLimit.member_id == ptm.id,
                )
            )
        ).all()
        limits = {row.item_id: row.cap for row in limits_rows}
        role = ptm.role
        out.append(
            {
                "member_source": "platform",
                "member_id": int(ptm.id),
                "name": display,
                "email": user.email,
                "role": role,
                "bypass": is_tenant_admin(role),
                "policy_ids": [int(x) for x in policy_ids],
                "limits": limits,
            }
        )
    if tenant_uses_tenant_db_auth(getattr(tenant, "tenant_auth_mode", None)):
        tenant_users = (
            await tenant_db.scalars(select(TenantUser).where(TenantUser.tenant_id == tenant_id))
        ).all()
        person_ids = [int(tu.person_id) for tu in tenant_users if tu.person_id is not None]
        people_by_id = {}
        if person_ids:
            people_by_id = {
                int(pp.id): pp
                for pp in (
                    await tenant_db.scalars(
                        select(Person).where(Person.tenant_id == tenant_id, Person.id.in_(person_ids))
                    )
                ).all()
            }
        for tu in tenant_users:
            person = people_by_id.get(int(tu.person_id)) if tu.person_id is not None else None
            policy_ids = list(
                await tenant_db.scalars(
                    select(RbacMemberPolicy.policy_id).where(
                        RbacMemberPolicy.tenant_id == tenant_id,
                        RbacMemberPolicy.member_source == "tenant",
                        RbacMemberPolicy.member_id == tu.id,
                    )
                )
            )
            limits_rows = (
                await tenant_db.scalars(
                    select(RbacMemberLimit).where(
                        RbacMemberLimit.tenant_id == tenant_id,
                        RbacMemberLimit.member_source == "tenant",
                        RbacMemberLimit.member_id == tu.id,
                    )
                )
            ).all()
            limits = {row.item_id: row.cap for row in limits_rows}
            role = tu.workspace_role
            display = (
                (f"{(person.first_name or '')} {(person.last_name or '')}".strip() if person is not None else "")
                or tu.email_norm
                or f"Tenant user {tu.id}"
            )
            out.append(
                {
                    "member_source": "tenant",
                    "member_id": int(tu.id),
                    "name": display,
                    "email": tu.email_norm or "",
                    "role": role,
                    "bypass": is_tenant_admin(role),
                    "policy_ids": [int(x) for x in policy_ids],
                    "limits": limits,
                }
            )
    return out


async def set_member_policies(
    tenant_db: AsyncSession,
    platform_db: AsyncSession,
    *,
    tenant_id: int,
    member_source: str,
    member_id: int,
    policy_ids: list[int],
    actor_member_id: int | None,
    request_id: str | None,
) -> None:
    if member_source == "platform":
        ptm, _user = await _member_role_platform(platform_db, tenant_id, member_id)
        role = ptm.role
    elif member_source == "tenant":
        tu = await _member_role_tenant_local(tenant_db, tenant_id, member_id)
        role = tu.workspace_role
    else:
        raise HTTPException(status_code=422, detail="Invalid member_source")
    if is_tenant_admin(role) and not policy_ids:
        pass
    elif not is_tenant_admin(role) and len(policy_ids) < 1:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"detail": "At least one policy is required", "code": "POLICY_REQUIRED"},
        )
    for pid in policy_ids:
        pol = await _get_policy_or_404(tenant_db, tenant_id, int(pid))
        if pol.tenant_id != tenant_id:
            raise HTTPException(status_code=404, detail="Policy not found")
    before_rows = (
        await tenant_db.scalars(
            select(RbacMemberPolicy).where(
                RbacMemberPolicy.tenant_id == tenant_id,
                RbacMemberPolicy.member_source == member_source,
                RbacMemberPolicy.member_id == member_id,
            )
        )
    ).all()
    before = {"policy_ids": sorted(int(r.policy_id) for r in before_rows)}
    await tenant_db.execute(
        delete(RbacMemberPolicy).where(
            RbacMemberPolicy.tenant_id == tenant_id,
            RbacMemberPolicy.member_source == member_source,
            RbacMemberPolicy.member_id == member_id,
        )
    )
    for pid in policy_ids:
        tenant_db.add(
            RbacMemberPolicy(
                tenant_id=tenant_id,
                member_source=member_source,
                member_id=member_id,
                policy_id=int(pid),
            )
        )
    after = {"policy_ids": sorted(int(x) for x in policy_ids)}
    await write_audit_event(
        tenant_db,
        tenant_id=tenant_id,
        module="rbac",
        entity_type="rbac_member",
        entity_id=f"{member_source}:{member_id}",
        action="member_policies_set",
        source="api",
        actor_user_id=actor_member_id,
        request_id=request_id,
        snapshot_before=before,
        snapshot_after=after,
        changed_fields={"policy_ids": {"before": before["policy_ids"], "after": after["policy_ids"]}},
        best_effort=False,
    )


async def set_member_limits(
    tenant_db: AsyncSession,
    platform_db: AsyncSession,
    *,
    tenant_id: int,
    member_source: str,
    member_id: int,
    limits: dict[str, str],
    actor_member_id: int | None,
    request_id: str | None,
) -> None:
    if member_source == "platform":
        ptm, _ = await _member_role_platform(platform_db, tenant_id, member_id)
        role = ptm.role
    elif member_source == "tenant":
        tu = await _member_role_tenant_local(tenant_db, tenant_id, member_id)
        role = tu.workspace_role
    else:
        raise HTTPException(status_code=422, detail="Invalid member_source")
    if is_tenant_admin(role):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"detail": "Owner/admin members cannot be limited", "code": "MEMBER_CANNOT_BE_LIMITED"},
        )
    validated = {item_id: validate_limit_cap(item_id, cap) for item_id, cap in limits.items()}
    before_rows = (
        await tenant_db.scalars(
            select(RbacMemberLimit).where(
                RbacMemberLimit.tenant_id == tenant_id,
                RbacMemberLimit.member_source == member_source,
                RbacMemberLimit.member_id == member_id,
            )
        )
    ).all()
    before = {row.item_id: row.cap for row in before_rows}
    await tenant_db.execute(
        delete(RbacMemberLimit).where(
            RbacMemberLimit.tenant_id == tenant_id,
            RbacMemberLimit.member_source == member_source,
            RbacMemberLimit.member_id == member_id,
        )
    )
    for item_id, cap in validated.items():
        tenant_db.add(
            RbacMemberLimit(
                tenant_id=tenant_id,
                member_source=member_source,
                member_id=member_id,
                item_id=item_id,
                cap=cap,
            )
        )
    await write_audit_event(
        tenant_db,
        tenant_id=tenant_id,
        module="rbac",
        entity_type="rbac_member",
        entity_id=f"{member_source}:{member_id}",
        action="member_limits_set",
        source="api",
        actor_user_id=actor_member_id,
        request_id=request_id,
        snapshot_before={"limits": before},
        snapshot_after={"limits": validated},
        changed_fields={"limits": {"before": before, "after": validated}},
        best_effort=False,
    )


async def get_member_effective(
    tenant_db: AsyncSession,
    platform_db: AsyncSession,
    *,
    tenant_id: int,
    member_source: str,
    member_id: int,
) -> dict[str, Any]:
    if member_source == "platform":
        ptm, _ = await _member_role_platform(platform_db, tenant_id, member_id)
        role = ptm.role
    elif member_source == "tenant":
        tu = await _member_role_tenant_local(tenant_db, tenant_id, member_id)
        role = tu.workspace_role
    else:
        raise HTTPException(status_code=422, detail="Invalid member_source")
    attach = (
        await tenant_db.scalars(
            select(RbacMemberPolicy).where(
                RbacMemberPolicy.tenant_id == tenant_id,
                RbacMemberPolicy.member_source == member_source,
                RbacMemberPolicy.member_id == member_id,
            )
        )
    ).all()
    named: list[tuple[str, PolicyCells]] = []
    include_admin_only = False
    for row in attach:
        policy = await _get_policy_or_404(tenant_db, tenant_id, int(row.policy_id))
        cells = await _load_policy_cells(tenant_db, int(policy.id))
        if policy.name == SYSTEM_ADMIN_POLICY_NAME:
            include_admin_only = True
        named.append((policy.name, PolicyCells(values=cells)))  # type: ignore[arg-type]
    limits_rows = (
        await tenant_db.scalars(
            select(RbacMemberLimit).where(
                RbacMemberLimit.tenant_id == tenant_id,
                RbacMemberLimit.member_source == member_source,
                RbacMemberLimit.member_id == member_id,
            )
        )
    ).all()
    limits = {row.item_id: row.cap for row in limits_rows}  # type: ignore[misc]
    effective = resolve_effective_access(
        membership_role=role,
        named_policies=tuple(named),
        limits=limits,
        include_admin_only=include_admin_only,
    )
    items_out = {
        item_id: {
            "value": detail.value,
            "capped": detail.capped,
            "source_policies": list(detail.source_policies),
        }
        for item_id, detail in effective.items.items()
    }
    pairs = [[resource, action] for resource, action in sorted(effective.capability_pairs)]
    return {"items": items_out, "capability_pairs": pairs}


# Step 4 backfill — role strings observed in membership storage (platform + tenant-local):
# TENANT_OWNER, TENANT_ADMIN, TENANT_MEMBER (invite also maps to these two admin/member levels),
# OWNER, ADMIN (TENANT_ADMIN_ROLES / is_tenant_admin), DISPATCHER, DRIVER, READ_ONLY.
BACKFILL_POLICY_DISPATCHER = "Dispatcher"
BACKFILL_POLICY_READ_ONLY = "Read only"


def backfill_policy_name_for_role(role: str | None) -> str:
    """Map stored membership role to starter policy name (idempotent backfill only)."""
    if is_tenant_admin(role):
        return SYSTEM_ADMIN_POLICY_NAME
    if role and role.strip().upper() == "DISPATCHER":
        return BACKFILL_POLICY_DISPATCHER
    return BACKFILL_POLICY_READ_ONLY


async def backfill_member_policies(
    tenant_db: AsyncSession,
    platform_db: AsyncSession,
    *,
    tenant_id: int,
    tenant: PlatformTenant,
    dry_run: bool,
    actor_member_id: int | None,
    request_id: str | None,
) -> dict[str, Any]:
    policies = (
        await tenant_db.scalars(select(RbacPolicy).where(RbacPolicy.tenant_id == tenant_id))
    ).all()
    by_name = {p.name: int(p.id) for p in policies}
    required = {SYSTEM_ADMIN_POLICY_NAME, BACKFILL_POLICY_DISPATCHER, BACKFILL_POLICY_READ_ONLY}
    missing = required - set(by_name.keys())
    if missing:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "detail": f"Missing starter policies: {', '.join(sorted(missing))}. Run POST /seed first.",
                "code": "RBAC_POLICIES_MISSING",
            },
        )
    members = await list_rbac_members(platform_db, tenant_db, tenant_id, tenant)
    plan: list[dict[str, Any]] = []
    pending: list[tuple[dict[str, Any], int]] = []
    for member in members:
        if member["policy_ids"]:
            continue
        policy_name = backfill_policy_name_for_role(member["role"])
        policy_id = by_name[policy_name]
        entry = {
            "member_source": member["member_source"],
            "member_id": member["member_id"],
            "name": member["name"],
            "email": member["email"],
            "role": member["role"],
            "policy_name": policy_name,
        }
        plan.append(entry)
        pending.append((member, policy_id))
    attached_count = 0
    if not dry_run:
        for member, policy_id in pending:
            tenant_db.add(
                RbacMemberPolicy(
                    tenant_id=tenant_id,
                    member_source=member["member_source"],
                    member_id=int(member["member_id"]),
                    policy_id=int(policy_id),
                )
            )
            attached_count += 1
        if attached_count:
            await write_audit_event(
                tenant_db,
                tenant_id=tenant_id,
                module="rbac",
                entity_type="rbac_tenant",
                entity_id=str(tenant_id),
                action="member_policies_backfilled",
                source="api",
                actor_user_id=actor_member_id,
                request_id=request_id,
                snapshot_before={"members_without_policy": len(plan)},
                snapshot_after={"attached_count": attached_count},
                changed_fields={
                    "plan": plan,
                    "attached_count": attached_count,
                    "dry_run": False,
                },
                best_effort=False,
            )
    return {
        "dry_run": bool(dry_run),
        "plan": plan,
        "attached_count": attached_count,
    }


def _rbac_audit_summary(event: AuditEvent) -> str:
    changed = event.changed_fields or {}
    action = event.action
    if action == "policy_seeded":
        created = changed.get("created", {}).get("after")
        if isinstance(created, list) and created:
            return "Seeded policies: " + ", ".join(str(x) for x in created)
        return "Seeded system policies"
    if action == "policy_created":
        name = changed.get("name", {}).get("after")
        return f"Created policy {name}" if name else "Created policy"
    if action == "policy_updated":
        cells = changed.get("cells")
        if isinstance(cells, dict) and cells:
            parts = []
            for item_id, delta in cells.items():
                if isinstance(delta, dict):
                    parts.append(f"{item_id}: {delta.get('before')} → {delta.get('after')}")
            if parts:
                return "; ".join(parts)
        if changed.get("name"):
            nb = changed["name"]
            return f"Renamed policy {nb.get('before')} → {nb.get('after')}"
        return "Updated policy"
    if action == "policy_deleted":
        after = event.snapshot_before or {}
        name = after.get("name") if isinstance(after, dict) else None
        return f"Deleted policy {name}" if name else "Deleted policy"
    if action == "member_policies_set":
        pol = changed.get("policy_ids", {})
        return f"Member policies: {pol.get('before')} → {pol.get('after')}"
    if action == "member_limits_set":
        lim = changed.get("limits", {})
        return f"Member limits updated"
    if action == "member_policies_backfilled":
        count = changed.get("attached_count")
        if isinstance(count, int) and count:
            return f"Backfilled policies for {count} member(s)"
        return "Backfilled member policies"
    return action.replace("_", " ").capitalize()


def _rbac_audit_entity_label(event: AuditEvent) -> str:
    if event.entity_label:
        return event.entity_label
    if event.entity_type == "rbac_policy" and event.entity_id.isdigit():
        return f"Policy #{event.entity_id}"
    if event.entity_type == "rbac_member":
        return event.entity_id.replace(":", " ")
    return event.entity_id


async def list_rbac_audit(
    db: AsyncSession,
    tenant_id: int,
    *,
    limit: int = 100,
) -> list[dict[str, Any]]:
    cap = max(1, min(int(limit), 500))
    rows = (
        await db.scalars(
            select(AuditEvent)
            .where(AuditEvent.tenant_id == tenant_id, AuditEvent.module == "rbac")
            .order_by(AuditEvent.id.desc())
            .limit(cap)
        )
    ).all()
    out: list[dict[str, Any]] = []
    for row in rows:
        out.append(
            {
                "id": int(row.id),
                "event_at": row.event_at,
                "actor_label": row.actor_label or ("User" if row.actor_user_id else "System"),
                "action": row.action,
                "summary": _rbac_audit_summary(row),
                "entity_label": _rbac_audit_entity_label(row),
            }
        )
    return out


async def get_member_person_link(
    tenant_db: AsyncSession,
    platform_db: AsyncSession,
    *,
    tenant_id: int,
    member_source: str,
    member_id: int,
) -> dict[str, Any]:
    """Resolve workspace member to tenant people row (read-only). No email matching."""
    person: Person | None = None
    how: str | None = None

    if member_source == "platform":
        _ptm, user = await _member_role_platform(platform_db, tenant_id, member_id)
        person = await tenant_db.scalar(
            select(Person).where(
                Person.tenant_id == tenant_id,
                Person.platform_user_id == str(user.id),
            )
        )
        if person is not None:
            how = "platform_user_id"
    elif member_source == "tenant":
        tenant_user = await _member_role_tenant_local(tenant_db, tenant_id, member_id)
        if tenant_user.person_id is not None:
            person = await tenant_db.scalar(
                select(Person).where(
                    Person.tenant_id == tenant_id,
                    Person.id == tenant_user.person_id,
                )
            )
            if person is not None:
                how = "tenant_user_person_id"
    else:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"detail": "Invalid member_source", "code": "MEMBER_NOT_FOUND"},
        )

    if person is None:
        return {
            "linked": False,
            "person_id": None,
            "name": None,
            "roles": [],
            "driver_id": None,
            "onboarding_application_id": None,
            "how": None,
        }

    role_codes = list(
        await tenant_db.scalars(
            select(PersonRole.role_code).where(
                PersonRole.tenant_id == tenant_id,
                PersonRole.person_id == person.id,
                PersonRole.is_active.is_(True),
            )
        )
    )
    driver_id = await tenant_db.scalar(
        select(Driver.id)
        .where(Driver.tenant_id == tenant_id, Driver.person_id == person.id)
        .limit(1)
    )
    application_id = await tenant_db.scalar(
        select(PersonApplication.id)
        .where(
            PersonApplication.tenant_id == tenant_id,
            PersonApplication.person_id == person.id,
        )
        .order_by(PersonApplication.id.desc())
        .limit(1)
    )
    display_name = f"{person.first_name} {person.last_name}".strip() or None
    return {
        "linked": True,
        "person_id": int(person.id),
        "name": display_name,
        "roles": [str(r) for r in role_codes],
        "driver_id": int(driver_id) if driver_id is not None else None,
        "onboarding_application_id": int(application_id) if application_id is not None else None,
        "how": how,
    }
