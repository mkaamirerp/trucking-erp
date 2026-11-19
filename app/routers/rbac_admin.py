"""Tenant admin RBAC policy API (Step 2 — no route enforcement)."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.authz.access_policies.schema import tenant_has_rbac_schema
from app.core.database import get_db
from app.dependencies.authz import require_tenant_admin
from app.deps.auth import CurrentUser, get_current_user
from app.deps.tenant import require_tenant
from app.deps.tenant_db import get_tenant_db
from app.models.platform import PlatformTenant
from app.schemas.rbac_admin import (
    BackfillResponse,
    CreatePolicyIn,
    EffectiveItemResponse,
    EffectiveResponse,
    MatrixResponse,
    MemberOut,
    MemberPersonResponse,
    RbacAuditListResponse,
    SeedResponse,
    SetMemberLimitsIn,
    SetMemberPoliciesIn,
    UpdatePolicyIn,
)
from app.services import rbac_admin_service as svc
from sqlalchemy import select

router = APIRouter(
    prefix="/api/v1/admin/rbac",
    tags=["RBAC Admin"],
    dependencies=[Depends(require_tenant_admin)],
)


async def _ensure_rbac_installed(db: AsyncSession = Depends(get_tenant_db)) -> None:
    if not await tenant_has_rbac_schema(db):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "detail": "RBAC policy tables are not installed for this workspace database.",
                "code": "RBAC_NOT_INSTALLED",
            },
        )


def _request_id(request: Request) -> str | None:
    rid = getattr(request.state, "request_id", None)
    return str(rid) if rid else None


@router.get("/matrix", response_model=MatrixResponse, dependencies=[Depends(_ensure_rbac_installed)])
async def get_matrix(
    tenant_id: int = Depends(require_tenant),
    db: AsyncSession = Depends(get_tenant_db),
):
    return await svc.build_matrix(db, tenant_id)


@router.post("/seed", response_model=SeedResponse, dependencies=[Depends(_ensure_rbac_installed)])
async def post_seed(
    request: Request,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    created = await svc.seed_system_policies_async(
        db,
        tenant_id,
        actor_member_id=current_user.member_id,
        request_id=_request_id(request),
    )
    await db.commit()
    return SeedResponse(created=created)


@router.post(
    "/backfill",
    response_model=BackfillResponse,
    dependencies=[Depends(_ensure_rbac_installed)],
)
async def post_backfill(
    request: Request,
    dry_run: bool = Query(default=True),
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    platform_db: AsyncSession = Depends(get_db),
    db: AsyncSession = Depends(get_tenant_db),
):
    tenant = await platform_db.scalar(select(PlatformTenant).where(PlatformTenant.id == tenant_id))
    if tenant is None:
        raise HTTPException(status_code=404, detail="Tenant not found")
    payload = await svc.backfill_member_policies(
        db,
        platform_db,
        tenant_id=tenant_id,
        tenant=tenant,
        dry_run=dry_run,
        actor_member_id=current_user.member_id,
        request_id=_request_id(request),
    )
    if not dry_run:
        await db.commit()
    return BackfillResponse(**payload)


@router.get("/audit", response_model=RbacAuditListResponse, dependencies=[Depends(_ensure_rbac_installed)])
async def get_rbac_audit(
    tenant_id: int = Depends(require_tenant),
    db: AsyncSession = Depends(get_tenant_db),
    limit: int = 100,
):
    items = await svc.list_rbac_audit(db, tenant_id, limit=limit)
    return RbacAuditListResponse(items=items)


@router.post("/policies", dependencies=[Depends(_ensure_rbac_installed)])
async def create_policy(
    body: CreatePolicyIn,
    request: Request,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    policy = await svc.create_custom_policy(
        db,
        tenant_id=tenant_id,
        name=body.name,
        description=body.description,
        copy_from_policy_id=body.copy_from_policy_id,
        actor_member_id=current_user.member_id,
        request_id=_request_id(request),
    )
    await db.commit()
    return {"id": int(policy.id), "name": policy.name}


@router.put("/policies/{policy_id}", dependencies=[Depends(_ensure_rbac_installed)])
async def update_policy(
    policy_id: int,
    body: UpdatePolicyIn,
    request: Request,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    policy = await svc.update_custom_policy(
        db,
        tenant_id=tenant_id,
        policy_id=policy_id,
        name=body.name,
        description=body.description,
        cells=body.cells,
        expected_updated_at=body.expected_updated_at,
        actor_member_id=current_user.member_id,
        request_id=_request_id(request),
    )
    await db.commit()
    return {"id": int(policy.id), "updated_at": policy.updated_at}


@router.delete("/policies/{policy_id}", status_code=status.HTTP_200_OK, dependencies=[Depends(_ensure_rbac_installed)])
async def delete_policy(
    policy_id: int,
    request: Request,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    await svc.delete_custom_policy(
        db,
        tenant_id=tenant_id,
        policy_id=policy_id,
        actor_member_id=current_user.member_id,
        request_id=_request_id(request),
    )
    await db.commit()
    return {"ok": True}


@router.get("/members", response_model=list[MemberOut], dependencies=[Depends(_ensure_rbac_installed)])
async def list_members(
    tenant_id: int = Depends(require_tenant),
    platform_db: AsyncSession = Depends(get_db),
    tenant_db: AsyncSession = Depends(get_tenant_db),
):
    tenant = await platform_db.scalar(select(PlatformTenant).where(PlatformTenant.id == tenant_id))
    if tenant is None:
        raise HTTPException(status_code=404, detail="Tenant not found")
    return await svc.list_rbac_members(platform_db, tenant_db, tenant_id, tenant)


@router.put(
    "/members/{member_source}/{member_id}/policies",
    dependencies=[Depends(_ensure_rbac_installed)],
)
async def set_member_policies_route(
    member_source: str,
    member_id: int,
    body: SetMemberPoliciesIn,
    request: Request,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    platform_db: AsyncSession = Depends(get_db),
    tenant_db: AsyncSession = Depends(get_tenant_db),
):
    await svc.set_member_policies(
        tenant_db,
        platform_db,
        tenant_id=tenant_id,
        member_source=member_source,
        member_id=member_id,
        policy_ids=body.policy_ids,
        actor_member_id=current_user.member_id,
        request_id=_request_id(request),
    )
    await tenant_db.commit()
    return {"ok": True}


@router.put(
    "/members/{member_source}/{member_id}/limits",
    dependencies=[Depends(_ensure_rbac_installed)],
)
async def set_member_limits_route(
    member_source: str,
    member_id: int,
    body: SetMemberLimitsIn,
    request: Request,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    platform_db: AsyncSession = Depends(get_db),
    tenant_db: AsyncSession = Depends(get_tenant_db),
):
    await svc.set_member_limits(
        tenant_db,
        platform_db,
        tenant_id=tenant_id,
        member_source=member_source,
        member_id=member_id,
        limits=body.limits,
        actor_member_id=current_user.member_id,
        request_id=_request_id(request),
    )
    await tenant_db.commit()
    return {"ok": True}


@router.get(
    "/members/{member_source}/{member_id}/person",
    response_model=MemberPersonResponse,
    dependencies=[Depends(_ensure_rbac_installed)],
)
async def get_member_person(
    member_source: str,
    member_id: int,
    tenant_id: int = Depends(require_tenant),
    platform_db: AsyncSession = Depends(get_db),
    tenant_db: AsyncSession = Depends(get_tenant_db),
):
    payload = await svc.get_member_person_link(
        tenant_db,
        platform_db,
        tenant_id=tenant_id,
        member_source=member_source,
        member_id=member_id,
    )
    return MemberPersonResponse(**payload)


@router.get(
    "/members/{member_source}/{member_id}/effective",
    response_model=EffectiveResponse,
    dependencies=[Depends(_ensure_rbac_installed)],
)
async def get_member_effective(
    member_source: str,
    member_id: int,
    tenant_id: int = Depends(require_tenant),
    platform_db: AsyncSession = Depends(get_db),
    tenant_db: AsyncSession = Depends(get_tenant_db),
):
    payload = await svc.get_member_effective(
        tenant_db,
        platform_db,
        tenant_id=tenant_id,
        member_source=member_source,
        member_id=member_id,
    )
    return EffectiveResponse(
        items={
            k: EffectiveItemResponse(
                value=v["value"],
                capped=v["capped"],
                source_policies=v["source_policies"],
            )
            for k, v in payload["items"].items()
        },
        capability_pairs=payload["capability_pairs"],
    )
