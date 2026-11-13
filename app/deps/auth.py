from __future__ import annotations

from dataclasses import dataclass

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.deps.tenant_db import open_tenant_session_by_id
from app.models.platform import (
    PlatformTenant,
    PlatformTenantMember,
    PlatformUser,
)
from app.models.person import Person
from app.models.tenant_auth import WORKSPACE_STATUS_ACTIVE, TenantUser
from app.services.tenant_auth_constants import tenant_uses_tenant_db_auth
from app.utils.jwt_auth import TokenType, decode_token, extract_sv, get_token_from_request


async def get_current_platform_user(request: Request, db: AsyncSession = Depends(get_db)) -> PlatformUser:
    """
    Authenticated platform user from access JWT only. No tenant host or membership required
    (used for POST /auth/workspaces before a new tenant exists).
    """
    token, _ = get_token_from_request(request)
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")

    payload = decode_token(token, expected_type=TokenType.ACCESS)
    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token claims")

    sv = extract_sv(payload)
    if sv is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid session")

    user = await db.scalar(select(PlatformUser).where(PlatformUser.id == str(user_id)))
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
    if getattr(user, "status", "ACTIVE") != "ACTIVE":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is deactivated")
    if int(getattr(user, "session_version", 1) or 1) != int(sv):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired")

    return user


@dataclass
class TenantActor:
    """The signed-in person of a tenant-mode company, built from the company database (``tenant_users`` + ``people``).

    Same shape the platform-user object had (id / email / names / theme ...), so callers need no change. There is no
    ``platform_users`` row behind it: ``id`` is the person's permanent ``people.user_id``.
    """

    id: str
    email: str
    first_name: str | None
    last_name: str | None
    phone: str | None
    theme: str
    session_version: int
    status: str = "ACTIVE"
    username: str | None = None
    is_email_verified: bool = True
    password_hash: str | None = None


def tenant_actor_from(tu: TenantUser, person: Person | None) -> TenantActor:
    phone = None
    if person is not None:
        phone = person.work_phone or person.mobile_phone or person.phone or None
    return TenantActor(
        id=(str(person.user_id) if person is not None and person.user_id else f"tu-{int(tu.id)}"),
        email=tu.email_norm,
        first_name=(person.first_name if person is not None else None) or None,
        last_name=(person.last_name if person is not None else None) or None,
        phone=phone,
        theme=tu.theme or "dark",
        session_version=int(getattr(tu, "session_version", 1) or 1),
        status=(tu.status or "ACTIVE").upper(),
    )


class CurrentUser:
    def __init__(
        self,
        user: PlatformUser,
        tenant: PlatformTenant,
        role: str | None,
        member_id: int | None,
        *,
        tenant_user: TenantUser | None = None,
        tenant_local_member_id: int | None = None,
        person: Person | None = None,
    ):
        self.user = user
        self.tenant = tenant
        self.role = role
        self.member_id = member_id
        self.tenant_user = tenant_user
        self.tenant_local_member_id = tenant_local_member_id
        #: people master row for the login (tenant mode); names/contact come from here, never from tenant_users.
        self.person = person

    @property
    def user_id(self) -> str:
        return str(self.user.id)

    @property
    def tenant_id(self) -> int:
        return int(self.tenant.id)

    @property
    def tenant_slug(self) -> str:
        return self.tenant.slug


async def load_tenant_mode_current_user(tenant: PlatformTenant, user_id_sub, sv: int, role: str | None) -> CurrentUser:
    """Signed-in user of a tenant-mode company, read only from the company database (tenant_users + people)."""
    tenant_id = int(tenant.id)
    try:
        tu_id = int(user_id_sub)
    except (TypeError, ValueError):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid session")

    person: Person | None = None
    async for tdb in open_tenant_session_by_id(tenant_id):
        tu = await tdb.scalar(select(TenantUser).where(TenantUser.tenant_id == tenant_id, TenantUser.id == tu_id))
        if not tu or (tu.status or "").upper() != "ACTIVE":
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
        if int(getattr(tu, "session_version", 1) or 1) != int(sv):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired")
        if (tu.workspace_status or "").lower() != WORKSPACE_STATUS_ACTIVE:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="User does not have access to this tenant",
            )
        if tu.workspace_role:
            role = tu.workspace_role
        if tu.person_id is not None:
            person = await tdb.scalar(
                select(Person).where(Person.tenant_id == tenant_id, Person.id == int(tu.person_id))
            )
        break
    else:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")

    return CurrentUser(
        user=tenant_actor_from(tu, person),
        tenant=tenant,
        role=role,
        member_id=int(tu.id),
        tenant_user=tu,
        tenant_local_member_id=int(tu.id),
        person=person,
    )


async def get_current_workspace_owner(request: Request, db: AsyncSession = Depends(get_db)) -> CurrentUser:
    """Signed-in OWNER of a tenant-mode company, taken from the session token alone (no tenant host needed).

    Used to add another company for the same owner (POST /auth/workspaces). Anyone who is not the owner is refused.
    """
    token, _ = get_token_from_request(request)
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
    payload = decode_token(token, expected_type=TokenType.ACCESS)
    sub, tenant_id, sv = payload.get("sub"), payload.get("tenant_id"), extract_sv(payload)
    if not sub or tenant_id is None or sv is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid session")
    tenant = await db.scalar(select(PlatformTenant).where(PlatformTenant.id == int(tenant_id)))
    if not tenant or not tenant_uses_tenant_db_auth(getattr(tenant, "tenant_auth_mode", None)):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid session")
    current = await load_tenant_mode_current_user(tenant, sub, int(sv), None)
    owner_uid = (tenant.owner_person_user_id or "").strip()
    person = current.person
    if person is None or not owner_uid or str(person.user_id).strip() != owner_uid:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the company owner can add a company")
    return current


async def get_current_user(request: Request, db: AsyncSession = Depends(get_db)) -> CurrentUser:
    token, _ = get_token_from_request(request)
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")

    payload = decode_token(token, expected_type=TokenType.ACCESS)
    user_id_sub = payload.get("sub")
    jwt_tenant_id = payload.get("tenant_id")
    roles = payload.get("roles") or []
    role = roles[0] if roles else None

    if not user_id_sub:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token claims")

    tenant_id = getattr(request.state, "tenant_id", None)
    if tenant_id is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Tenant context required")

    if jwt_tenant_id is not None and int(jwt_tenant_id) != int(tenant_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Session workspace does not match this host; open the app from your workspace URL.",
        )

    sv = extract_sv(payload)
    if sv is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid session")

    tenant = await db.scalar(
        select(PlatformTenant).where(PlatformTenant.id == int(tenant_id))
    )
    if not tenant:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Tenant not found")

    mode = getattr(tenant, "tenant_auth_mode", None) or "platform"

    if tenant_uses_tenant_db_auth(mode):
        return await load_tenant_mode_current_user(tenant, user_id_sub, sv, role)

    user = await db.scalar(select(PlatformUser).where(PlatformUser.id == str(user_id_sub)))
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
    if getattr(user, "status", "ACTIVE") != "ACTIVE":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is deactivated")

    if int(getattr(user, "session_version", 1) or 1) != int(sv):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired")

    membership = await db.scalar(
        select(PlatformTenantMember).where(
            PlatformTenantMember.platform_user_id == user.id,
            PlatformTenantMember.tenant_id == tenant.id,
        )
    )
    if not membership:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User not part of tenant")

    if membership.role:
        role = membership.role

    return CurrentUser(user=user, tenant=tenant, role=role, member_id=membership.id if membership else None)
