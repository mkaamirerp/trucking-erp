"""
GET   /api/v1/me               — current user identity + theme
PATCH /api/v1/me/preferences   — update per-user preferences (theme)
GET   /api/v1/me/owner-address — the signed-in OWNER's own address (for "Same as owner address" in company setup)
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select

from app.core.database import get_db
from app.deps.auth import CurrentUser, get_current_user
from app.deps.tenant_db import open_tenant_session_by_id
from app.models.platform import PlatformTenant, PlatformUser
from app.services.company_profile import fetch_company_profile
from app.models.tenant_auth import TenantUser
from app.services.tenant_auth_constants import tenant_uses_tenant_db_auth

router = APIRouter(prefix="/api/v1", tags=["Auth"])

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

VALID_THEMES: frozenset[str] = frozenset({"dark", "dark-blue"})


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _account_setup_missing(tenant: PlatformTenant | None) -> tuple[bool, list[str], str | None]:
    """Returns (requires_setup, missing_fields, country_code). Company setup is optional, so it never gates."""
    if not tenant:
        return True, ["tenant_not_found"], None
    return False, [], (tenant.country_code or "").upper() or None


def _resolve_theme(current: CurrentUser) -> str:
    """Return the active theme for the current user, falling back to 'dark'."""
    if current.tenant_user is not None:
        return current.tenant_user.theme or "dark"
    return current.user.theme or "dark"


# ---------------------------------------------------------------------------
# GET /api/v1/me
# ---------------------------------------------------------------------------

@router.get("/me")
async def get_me(
    user: CurrentUser = Depends(get_current_user),
    db=Depends(get_db),
) -> dict:
    tenant_id = user.tenant_id
    roles = [user.role.upper()] if user.role else []
    try:
        user_id: int | str = int(user.user_id)
    except (TypeError, ValueError):
        user_id = user.user_id

    tenant: PlatformTenant | None = await db.scalar(
        select(PlatformTenant)
        .options()
        .where(PlatformTenant.id == tenant_id)
    )
    requires_setup, missing_fields, country = _account_setup_missing(tenant)

    company_profile = None
    p = await fetch_company_profile(int(tenant.id)) if tenant else None
    if p is not None:
        company_profile = {
            "legal_name": p.legal_name,
            "address": {
                "street": p.address_street or "",
                "city": p.address_city or "",
                "region": p.address_region or "",
                "postal": p.address_postal or "",
                "country": p.address_country or "",
            },
        }

    return {
        "user_id": user_id,
        "tenant_id": tenant_id,
        "roles": roles,
        "requires_account_setup": requires_setup,
        "account_setup_missing": missing_fields,
        "country_code": country,
        "tenant_slug": tenant.slug if tenant else None,
        "company_profile": company_profile,
        "theme": _resolve_theme(user),
    }


@router.get("/me/owner-address")
async def get_me_owner_address(current: CurrentUser = Depends(get_current_user)) -> dict:
    """Only the workspace owner gets an address back; everyone else gets blanks."""
    person = current.person
    owner_uid = (getattr(current.tenant, "owner_person_user_id", None) or "").strip()
    blank = {"street": "", "city": "", "region": "", "postal": "", "country": ""}
    if person is None or not owner_uid or str(person.user_id).strip() != owner_uid:
        return blank
    return {
        "street": person.street_address or "",
        "city": person.city or "",
        "region": person.region or "",
        "postal": person.postal_code or "",
        "country": (person.country or "")[:2].upper(),
    }


# ---------------------------------------------------------------------------
# PATCH /api/v1/me/preferences
# ---------------------------------------------------------------------------

class PreferencesPatchIn(BaseModel):
    theme: str


@router.patch("/me/preferences")
async def patch_me_preferences(
    body: PreferencesPatchIn,
    current: CurrentUser = Depends(get_current_user),
    db=Depends(get_db),
) -> dict:
    if body.theme not in VALID_THEMES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid theme '{body.theme}'. Valid values: {sorted(VALID_THEMES)}",
        )

    mode = getattr(current.tenant, "tenant_auth_mode", None) or "platform"

    if tenant_uses_tenant_db_auth(mode) and current.tenant_user is not None:
        # Tenant-auth-mode: theme lives on TenantUser in the tenant DB.
        # Re-fetch within a writable session — the tenant_user on CurrentUser
        # was loaded in a separate session inside get_current_user.
        async for tdb in open_tenant_session_by_id(current.tenant_id):
            tu = await tdb.scalar(
                select(TenantUser).where(
                    TenantUser.tenant_id == current.tenant_id,
                    TenantUser.id == int(current.tenant_user.id),
                )
            )
            if not tu:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="User not found",
                )
            tu.theme = body.theme
            await tdb.commit()
            break
    else:
        # Platform-auth-mode: theme lives on PlatformUser in the platform DB.
        puser = await db.scalar(
            select(PlatformUser).where(PlatformUser.id == str(current.user.id))
        )
        if not puser:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found",
            )
        puser.theme = body.theme
        await db.commit()

    return {"theme": body.theme}
