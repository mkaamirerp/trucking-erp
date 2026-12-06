"""Create the Foundation Scenario owner login in the ISOLATED database (reads F01_ADMIN_EMAIL / F01_ADMIN_PASSWORD)."""
import asyncio, os, sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
from app.utils.password import hash_password


async def main() -> None:
    assert "@truckerp-test-db:" in os.environ["TENANT_DATABASE_URL"], "isolated database only"
    email = os.environ["F01_ADMIN_EMAIL"].lower()
    plat = create_async_engine(os.environ["DATABASE_URL"])
    async with plat.connect() as c:
        tid = await c.scalar(text("SELECT id FROM platform_tenants WHERE slug='pytest'"))
    ten = create_async_engine(os.environ["TENANT_DATABASE_URL"])
    async with ten.begin() as c:
        if await c.scalar(text("SELECT 1 FROM tenant_users WHERE email_norm=:e"), {"e": email}):
            print("login already exists"); return
        pid = await c.scalar(text("INSERT INTO people (tenant_id, first_name, last_name, email, status, created_at, updated_at) "
                                  "VALUES (:t,'Foundation','Admin',:e,'ACTIVE',now(),now()) RETURNING id"), {"t": tid, "e": email})
        await c.execute(text("INSERT INTO tenant_users (tenant_id, email_norm, password_hash, status, workspace_status, workspace_role, person_id, created_at, updated_at) "
                             "VALUES (:t,:e,:h,'ACTIVE','active','TENANT_ADMIN',:p,now(),now())"),
                        {"t": tid, "e": email, "h": hash_password(os.environ["F01_ADMIN_PASSWORD"]), "p": pid})
    print("login created")


asyncio.run(main())
