"""Demo company id, taken from the dev admin row that tools/run_tests.sh signs tests in as."""
from __future__ import annotations

import os

from sqlalchemy import select

import app.main  # noqa: F401  (registers every model so the mappers can configure)

from app.models.tenant_auth import TenantUser


async def demo_company_id(Session) -> int:
    actor_id = int(os.environ["TRUCKERP_TEST_ACTOR_MEMBER_ID"])
    async with Session() as db:
        return int((await db.execute(select(TenantUser.tenant_id).where(TenantUser.id == actor_id))).scalar_one())
