from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.platform import PlatformOwnerProfile, PlatformTenant
from app.services.platform_admin_session import COOKIE_NAME, admin_from_session_token, require_password_changed
from app.schemas.platform import PlatformTenantCreateIn, PlatformTenantOut
from app.services.tenant_provisioning import provision_tenant_db

router = APIRouter(prefix="/api/v1/platform", tags=["platform-tenants"])
logger = logging.getLogger(__name__)


async def require_platform_admin_session(request: Request, db: AsyncSession = Depends(get_db)) -> None:
    """Protects /api/v1/platform/* control-plane routes: requires the signed-in platform admin session cookie."""
    admin = await admin_from_session_token(db, request.cookies.get(COOKIE_NAME))
    if admin is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Unauthorized")
    require_password_changed(admin)


@router.get("/tenants", response_model=list[PlatformTenantOut])
async def list_tenants(db: AsyncSession = Depends(get_db), _: None = Depends(require_platform_admin_session)):
    try:
        rows = (
            await db.execute(
                select(PlatformTenant, PlatformOwnerProfile.email)
                .outerjoin(PlatformOwnerProfile, PlatformTenant.owner_profile_id == PlatformOwnerProfile.id)
                .order_by(PlatformTenant.created_at.desc())
            )
        ).all()
    except Exception as exc:
        logger.exception("platform_tenants.list_failed")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to list platform tenants"
        ) from exc
    return [PlatformTenantOut.model_validate(t).model_copy(update={"owner_email": email}) for t, email in rows]


@router.post("/tenants", response_model=PlatformTenantOut)
async def create_tenant(body: PlatformTenantCreateIn, db: AsyncSession = Depends(get_db), _: None = Depends(require_platform_admin_session)):
    name = body.company_name or body.name
    slug = body.slug
    if not name:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="company_name is required")
    if not slug:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="slug is required")
    exists = await db.scalar(select(PlatformTenant).where(PlatformTenant.slug == slug))
    if exists:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Slug already exists")
    tenant = PlatformTenant(
        name=name,
        slug=slug,
        status="PROVISIONING",
        plan=body.plan or body.plan_code or "trial",
        db_status="NOT_PROVISIONED",
    )
    db.add(tenant)
    await db.commit()
    await db.refresh(tenant)
    return PlatformTenantOut.model_validate(tenant)


@router.post("/tenants/{tenant_id}/provision")
async def provision_tenant(tenant_id: int, db: AsyncSession = Depends(get_db), _: None = Depends(require_platform_admin_session)):
    """Operator-triggered provisioning. One implementation only: ``tenant_provisioning.provision_tenant_db`` (the same
    code signup uses): create the database, run the canonical tenant migrations, validate the schema, seed the profile."""
    try:
        tenant = await provision_tenant_db(tenant_id, db, activate=True)
        await db.commit()
    except HTTPException:
        await db.commit()  # persists the ERROR marker provision_tenant_db wrote; no-op for 404/409
        raise
    return _provision_response(tenant)


@router.get("/tenants/{tenant_id}", response_model=PlatformTenantOut)
async def get_tenant(tenant_id: int, db: AsyncSession = Depends(get_db), _: None = Depends(require_platform_admin_session)):
    try:
        tenant = await db.get(PlatformTenant, tenant_id)
    except Exception as exc:
        logger.exception("platform_tenants.get_failed tenant_id=%s", tenant_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to load platform tenant"
        ) from exc
    if not tenant:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tenant not found")
    try:
        return PlatformTenantOut.model_validate(tenant)
    except Exception as exc:
        logger.exception("platform_tenants.serialize_failed tenant_id=%s", tenant_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to serialize platform tenant"
        ) from exc


@router.post("/tenants/{tenant_id}/retry-provision")
async def retry_provision(tenant_id: int, db: AsyncSession = Depends(get_db), _: None = Depends(require_platform_admin_session)):
    # provision_tenant_db re-runs from an ERROR / NOT_PROVISIONED state (CREATE DATABASE and the migrations are idempotent).
    return await provision_tenant(tenant_id, db)


# ---- helpers (router-local; DB URL / migrate / create DB shared with signup via tenant_provisioning) ----


def _provision_response(tenant: PlatformTenant) -> dict:
    return {
        "tenant_id": tenant.id,
        "slug": tenant.slug,
        "status": tenant.status,
        "db_status": tenant.db_status,
        "db_last_error": tenant.db_last_error,
        "db_last_error_at": tenant.db_last_error_at,
        "provisioned_at": tenant.provisioned_at,
        "tenant_portal_url": f"https://{tenant.slug}.truckerp.me",
    }
