"""POST /api/v1/drivers: a roster row needs an active DRIVER role and only one row per person."""

from __future__ import annotations

import os
import uuid

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("ALLOW_TENANT_RESOLUTION_SHORTCUTS", "true")

from app.core.db_url import to_async_pg_url
from app.main import app
from app.models.driver import Driver
from app.models.person import Person, PersonRole
from tests.support.integration_auth import (
    clear_current_user_and_tenant_overrides,
    install_host_aligned_current_user_and_tenant,
)
from tests.support.tenant_test_ids import platform_tenant_id_for_slug


def _tenant_async_url() -> str | None:
    raw = os.environ.get("TENANT_DATABASE_URL") or os.environ.get("ALEMBIC_TENANT_DATABASE_URL")
    return to_async_pg_url(raw) if raw else None


REQUIRES_INTEGRATION_DB = _tenant_async_url() is None or not (os.environ.get("DATABASE_URL") or "").strip()
AUTH_HEADERS = {"host": "pytest.truckerp.me"}


@pytest.fixture(autouse=True)
def test_bypass_env():
    old = os.environ.get("TEST_BYPASS_AUTH")
    os.environ["TEST_BYPASS_AUTH"] = "1"
    yield
    if old is None:
        os.environ.pop("TEST_BYPASS_AUTH", None)
    else:
        os.environ["TEST_BYPASS_AUTH"] = old


@pytest.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac


@pytest.fixture
def override_auth_tenant(test_bypass_env):
    install_host_aligned_current_user_and_tenant(app)
    yield
    clear_current_user_and_tenant_overrides(app)


@pytest.fixture
async def demo_tenant_id():
    return await platform_tenant_id_for_slug()


@pytest.fixture
async def tenant_session():
    url = _tenant_async_url()
    if not url:
        pytest.skip("TENANT_DATABASE_URL or ALEMBIC_TENANT_DATABASE_URL required")
    engine = create_async_engine(url, pool_pre_ping=True)
    Session = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    try:
        async with Session() as session:
            yield session
    finally:
        await engine.dispose()


@pytest.mark.asyncio
@pytest.mark.skipif(REQUIRES_INTEGRATION_DB, reason="DATABASE_URL + tenant DB URL required for integration")
class TestDriverRosterCreateGuard:
    async def test_person_without_driver_role_is_refused(
        self, client: AsyncClient, override_auth_tenant, tenant_session: AsyncSession, demo_tenant_id: int
    ) -> None:
        person = Person(tenant_id=demo_tenant_id, first_name="No", last_name=f"Role{uuid.uuid4().hex[:8]}")
        tenant_session.add(person)
        await tenant_session.commit()
        pid = int(person.id)
        try:
            r = await client.post("/api/v1/drivers", json={"person_id": pid}, headers=AUTH_HEADERS)
            assert r.status_code == 409, r.text
            assert "DRIVER role" in r.text
        finally:
            await tenant_session.execute(delete(Person).where(Person.id == pid))
            await tenant_session.commit()

    async def test_second_roster_row_for_the_same_person_is_refused(
        self, client: AsyncClient, override_auth_tenant, tenant_session: AsyncSession, demo_tenant_id: int
    ) -> None:
        person = Person(tenant_id=demo_tenant_id, first_name="Two", last_name=f"Rows{uuid.uuid4().hex[:8]}", mobile_phone="+14165550100")
        tenant_session.add(person)
        await tenant_session.flush()
        tenant_session.add(
            PersonRole(tenant_id=demo_tenant_id, person_id=person.id, role_code="DRIVER", is_primary=False, is_active=True)
        )
        await tenant_session.commit()
        pid = int(person.id)
        try:
            first = await client.post("/api/v1/drivers", json={"person_id": pid}, headers=AUTH_HEADERS)
            assert first.status_code == 201, first.text
            second = await client.post("/api/v1/drivers", json={"person_id": pid}, headers=AUTH_HEADERS)
            assert second.status_code == 409, second.text
            assert "already on the driver roster" in second.text
        finally:
            await tenant_session.execute(delete(Driver).where(Driver.tenant_id == demo_tenant_id, Driver.person_id == pid))
            await tenant_session.execute(delete(PersonRole).where(PersonRole.person_id == pid))
            await tenant_session.execute(delete(Person).where(Person.id == pid))
            await tenant_session.commit()
