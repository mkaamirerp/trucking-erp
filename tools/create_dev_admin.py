"""FOR TESTS ONLY. Recreate the demo dev admin login that tools/run_tests.sh signs tests in as.

Creates, on tenant_demo only, in one transaction: a Person "TEST-Dev Admin" (no role, no employee number, no
email or phone) and its login claude.dev.admin@example.com (ACTIVE, TENANT_ADMIN, no password, so nobody can
sign in with it). Does nothing if the login already exists. This is not an app flow for adding users.

Run (owner approval 2026-12-03):
  docker exec -i truckerp-api sh -c 'set -a; . /run/secrets/truckerp.env; cd /app; python -' < tools/create_dev_admin.py
"""
from __future__ import annotations

import asyncio
import os

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.db_url import to_async_pg_url
from app.models.person import Person
from app.models.tenant_auth import TenantUser

EMAIL = "claude.dev.admin@example.com"
COMPANY_ID = 1  # demo


async def main() -> None:
    url = to_async_pg_url(os.environ["DATABASE_URL"]).rsplit("/", 1)[0] + "/tenant_demo"
    engine = create_async_engine(url)
    Session = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    try:
        async with Session() as db, db.begin():
            user = await db.scalar(
                select(TenantUser).where(TenantUser.tenant_id == COMPANY_ID, TenantUser.email_norm == EMAIL)
            )
            if user is not None:
                print(f"exists, nothing done: login id={user.id} status={user.status} person_id={user.person_id}")
                return
            person = Person(tenant_id=COMPANY_ID, first_name="TEST-Dev", last_name="Admin")
            db.add(person)
            await db.flush()
            user = TenantUser(
                tenant_id=COMPANY_ID,
                email_norm=EMAIL,
                password_hash=None,
                status="ACTIVE",
                workspace_status="active",
                workspace_role="TENANT_ADMIN",
                person_id=person.id,
            )
            db.add(user)
            await db.flush()
            await db.refresh(person)
            print(f"created: person id={person.id} employee_number={person.employee_number} login id={user.id}")
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
