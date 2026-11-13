"""Read/write the company's own profile in the company database (``company_profile``, one row per company)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.company_profile import CompanyProfile

ID_FIELDS = ("usdot_number", "mc_number", "cvor_number", "operator_license", "hst_number")


async def get_company_profile_row(tdb: AsyncSession, tenant_id: int) -> CompanyProfile | None:
    return await tdb.scalar(select(CompanyProfile).where(CompanyProfile.tenant_id == int(tenant_id)))


async def ensure_company_profile(tdb: AsyncSession, tenant_id: int, legal_name: str) -> CompanyProfile:
    row = await get_company_profile_row(tdb, tenant_id)
    if row is None:
        row = CompanyProfile(tenant_id=int(tenant_id), legal_name=legal_name)
        tdb.add(row)
        await tdb.flush()
    return row


async def save_company_profile(
    tdb: AsyncSession,
    *,
    tenant_id: int,
    tenant_name: str,
    legal_name: str | None,
    address: dict,
    company_phone: str | None,
    company_email: str | None,
    ids: dict,
    save_for_later: bool,
    now: datetime,
) -> CompanyProfile:
    """Write what the company setup form sent. Blank address parts are stored as NULL."""
    row = await ensure_company_profile(tdb, tenant_id, tenant_name)
    row.legal_name = (legal_name or "").strip() or row.legal_name or tenant_name
    for key in ("street", "city", "region", "postal", "country"):
        setattr(row, f"address_{key}", (address.get(key) or "").strip() or None)
    row.company_phone = company_phone or row.company_phone
    row.company_email = company_email or row.company_email
    for key in ID_FIELDS:
        setattr(row, key, ids.get(key))
    if not save_for_later:
        row.setup_completed_at = now
    row.updated_at = now
    await tdb.commit()
    return row
