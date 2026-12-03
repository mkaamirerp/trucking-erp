"""Item 3 Q3: materializing a global broker creates an active tenant broker. Demo; rolled back.
The Platform side is a stub (tests never write platform_* tables)."""
from __future__ import annotations

import asyncio
import os
from types import SimpleNamespace
from unittest.mock import AsyncMock

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

import app.main  # noqa: F401  (registers every model)
from app.core.db_url import to_async_pg_url
from app.models.broker import Broker
from app.models.tenant_auth import TenantUser
from app.services.broker_global_materialize import ensure_tenant_broker_from_global


def test_materialize_creates_an_active_broker():
    async def run() -> None:
        engine = create_async_engine(to_async_pg_url(os.environ["TENANT_DATABASE_URL"]))
        global_id = 2_000_000_001
        platform_db = AsyncMock()
        platform_db.scalar = AsyncMock(return_value=SimpleNamespace(
            canonical_status="approved", name="TEST-Materialize Broker", legal_name=None, display_name=None,
            mc_number=None, dot_number=None,
        ))
        try:
            async with AsyncSession(engine) as db:
                actor = int(os.environ["TRUCKERP_TEST_ACTOR_MEMBER_ID"])
                company = await db.scalar(select(TenantUser.tenant_id).where(TenantUser.id == actor))
                broker_id, label = await ensure_tenant_broker_from_global(db, platform_db, company, global_id, "global_name")
                assert label == "TEST-Materialize Broker"
                assert await db.scalar(select(Broker.is_active).where(Broker.id == broker_id)) is True
                await db.rollback()
        finally:
            await engine.dispose()

    asyncio.run(run())
