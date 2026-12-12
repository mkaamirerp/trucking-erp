"""Company email settings (tenant admin): the company's own outgoing mailbox, with a test. Owner 2026-12-12.

The password is write-only: stored encrypted in the platform secret store, never returned, never logged.
"""
from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.deps.admin import is_tenant_admin
from app.deps.auth import CurrentUser, get_current_user
from app.deps.tenant import require_tenant
from app.deps.tenant_db import get_tenant_db
from app.models.tenant_company_email import TenantCompanyEmail
from app.services import company_email_settings as svc

router = APIRouter(prefix="/api/v1/admin/company-email", tags=["admin-company-email"])


class CompanyEmailIn(BaseModel):
    sender_name: str | None = Field(default=None, max_length=255)
    sender_email: str = Field(max_length=255)
    smtp_host: str = Field(max_length=255)
    smtp_port: int
    smtp_username: str = Field(max_length=255)
    encryption: str = "starttls"
    smtp_password: str | None = Field(default=None, max_length=512, description="Only when setting or changing it; never returned")


class CompanyEmailTestIn(BaseModel):
    recipient: str = Field(max_length=255)


class CompanyEmailOut(BaseModel):
    sender_name: str | None
    sender_email: str
    smtp_host: str
    smtp_port: int
    smtp_username: str
    encryption: str
    has_password: bool
    status: str  # NOT_TESTED | READY | FAILED
    ready: bool
    last_tested_at: datetime | None
    last_test_recipient: str | None
    last_test_error: str | None


def _out(row: TenantCompanyEmail) -> CompanyEmailOut:
    return CompanyEmailOut(
        sender_name=row.sender_name, sender_email=row.sender_email, smtp_host=row.smtp_host, smtp_port=row.smtp_port,
        smtp_username=row.smtp_username, encryption=row.encryption, has_password=bool(row.credential_ref),
        status=row.status, ready=row.status == "READY", last_tested_at=row.last_tested_at,
        last_test_recipient=row.last_test_recipient, last_test_error=row.last_test_error,
    )


def _require_admin(user: CurrentUser) -> None:
    if not is_tenant_admin(user.role):
        raise HTTPException(status_code=403, detail="Admin role required")


@router.get("", response_model=CompanyEmailOut | None)
async def get_company_email(
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    tenant_db: AsyncSession = Depends(get_tenant_db),
):
    _require_admin(current_user)
    row = await svc.get_settings(tenant_db, tenant_id)
    return _out(row) if row else None


@router.put("", response_model=CompanyEmailOut)
async def save_company_email(
    payload: CompanyEmailIn,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    tenant_db: AsyncSession = Depends(get_tenant_db),
    platform_db: AsyncSession = Depends(get_db),
):
    _require_admin(current_user)
    try:
        row = await svc.save_settings(
            tenant_db, platform_db, tenant_id=tenant_id, user_id=str(current_user.user.id),
            sender_name=payload.sender_name, sender_email=payload.sender_email, smtp_host=payload.smtp_host,
            smtp_port=payload.smtp_port, smtp_username=payload.smtp_username, encryption=payload.encryption,
            smtp_password=payload.smtp_password,
        )
    except (svc.CompanyEmailInvalid, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    return _out(row)


@router.post("/test", response_model=CompanyEmailOut)
async def test_company_email(
    payload: CompanyEmailTestIn,
    tenant_id: int = Depends(require_tenant),
    current_user: CurrentUser = Depends(get_current_user),
    tenant_db: AsyncSession = Depends(get_tenant_db),
    platform_db: AsyncSession = Depends(get_db),
):
    """Send a real test message from the saved mailbox. The mailbox becomes READY only if the server accepts it."""
    _require_admin(current_user)
    try:
        row = await svc.run_test(tenant_db, platform_db, tenant_id=tenant_id, recipient=payload.recipient)
    except (svc.CompanyEmailInvalid, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    return _out(row)
