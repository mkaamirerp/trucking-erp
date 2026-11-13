#!/usr/bin/env python3
"""Set platform_tenants.owner_person_user_id for existing companies (idempotent; prints each value).

Owner person = the person linked to the tenant_users row whose email is the company owner's email
(platform_owner_profiles via platform_tenants.owner_profile_id). The link stored on the platform is
people.user_id (24-char external id), never the email.

Run in the API container:  python tools/backfill_owner_person_user_id.py [slug ...]
"""
from __future__ import annotations

import asyncio
import os
import sys
from urllib.parse import urlparse


async def main(slugs: list[str]) -> int:
    from sqlalchemy import select, text
    from sqlalchemy.ext.asyncio import create_async_engine

    from app.core.config import settings
    from app.core.database import AsyncSessionLocal
    from app.core.db_url import to_async_pg_url
    from app.models.platform import PlatformOwnerProfile, PlatformTenant
    from app.services.tenant_provisioning import _build_tenant_db_url

    admin_url = to_async_pg_url(settings.postgres_admin_url or settings.database_url)
    parsed = urlparse(admin_url)
    user = settings.tenant_db_app_user or parsed.username
    pwd = settings.tenant_db_app_password or parsed.password
    rc = 0
    async with AsyncSessionLocal() as pdb:
        q = select(PlatformTenant).where(PlatformTenant.db_name.is_not(None))
        if slugs:
            q = q.where(PlatformTenant.slug.in_(slugs))
        for tenant in (await pdb.scalars(q)).all():
            owner = await pdb.get(PlatformOwnerProfile, tenant.owner_profile_id) if tenant.owner_profile_id else None
            if owner is None:
                print(f"{tenant.slug}: no owner profile; skipped")
                rc = 1
                continue
            engine = create_async_engine(to_async_pg_url(_build_tenant_db_url(admin_url, tenant.db_name, user, pwd)))
            try:
                async with engine.connect() as conn:
                    rows = (
                        await conn.execute(
                            text(
                                "SELECT p.user_id FROM tenant_users tu JOIN people p ON p.id = tu.person_id "
                                "WHERE tu.tenant_id = :tid AND tu.email_norm = :e"
                            ),
                            {"tid": int(tenant.id), "e": owner.email_normalized},
                        )
                    ).all()
            finally:
                await engine.dispose()
            if len(rows) != 1:
                print(f"{tenant.slug}: expected exactly one owner person for {owner.email_normalized}, found {len(rows)}; skipped")
                rc = 1
                continue
            value = str(rows[0][0]).strip()
            if tenant.owner_person_user_id and tenant.owner_person_user_id.strip() != value:
                print(f"{tenant.slug}: already set to a different value ({tenant.owner_person_user_id}); not changed")
                rc = 1
                continue
            tenant.owner_person_user_id = value
            print(f"{tenant.slug}: owner_person_user_id={value}")
        await pdb.commit()
    return rc


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    raise SystemExit(asyncio.run(main(sys.argv[1:])))
