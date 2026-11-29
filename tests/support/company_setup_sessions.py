"""Sessions for the company-setup tests, on the demo company: the Owner, and a staff member who is NOT the Owner.

Tokens are minted with the app's own JWT secret for existing tenant_users rows (no password, nothing written).
"""
from __future__ import annotations

import os

from sqlalchemy import select

DEMO_HOST = "demo.truckerp.me"
OTHER_HOST = "acme.truckerp.me"


async def _tokens() -> dict[str, str]:
    from app.core.database import AsyncSessionLocal
    from app.deps.tenant_db import open_tenant_session_by_id
    from app.models.platform import PlatformTenant
    from app.models.tenant_auth import TenantUser
    from app.models.person import Person
    from app.utils.jwt_auth import create_access_token

    out: dict[str, str] = {}
    async with AsyncSessionLocal() as db:
        tenant = await db.scalar(select(PlatformTenant).where(PlatformTenant.slug == "demo"))
    tid = int(tenant.id)
    owner_uid = (tenant.owner_person_user_id or "").strip()
    async for tdb in open_tenant_session_by_id(tid):
        rows = (await tdb.execute(select(TenantUser).where(TenantUser.tenant_id == tid, TenantUser.status == "ACTIVE"))).scalars().all()
        persons = {int(p.id): p for p in (await tdb.execute(select(Person).where(Person.tenant_id == tid))).scalars().all()}
        for tu in rows:
            person = persons.get(int(tu.person_id)) if tu.person_id is not None else None
            kind = "owner" if person is not None and str(person.user_id).strip() == owner_uid else "staff"
            if kind in out:
                continue
            out[kind] = create_access_token(
                user_id=int(tu.id), tenant_id=tid, tenant_slug="demo",
                roles=[tu.workspace_role] if tu.workspace_role else None, sv=int(tu.session_version or 1),
            )
        break
    return out


async def demo_sessions() -> dict[str, dict[str, str]]:
    toks = await _tokens()
    return {k: {"Authorization": f"Bearer {v}"} for k, v in toks.items()}
