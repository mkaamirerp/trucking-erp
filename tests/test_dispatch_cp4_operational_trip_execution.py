"""Dispatch CP4: operational trip simple execution (assigned → in_progress → completed).

Runs on tenant_demo when TRUCKERP_DEV_PLAYGROUND=1 (dev playground host gate).
"""

from __future__ import annotations

import os
import uuid

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text

os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("ALLOW_TENANT_RESOLUTION_SHORTCUTS", "true")
os.environ.setdefault("TEST_BYPASS_AUTH", "1")

from app.core.integration_db_guard import (
    IntegrationIsolationError,
    assert_tenant_database_url_allowed,
    database_name_from_url,
    dev_playground_enabled,
)
from app.main import app
from tests.support.integration_auth import (
    clear_current_user_and_tenant_overrides,
    install_host_aligned_current_user_and_tenant,
    install_integration_tenant_database_override,
)
from tests.support.integration_fleet_fixtures import api_create_integration_fleet_bundle
from tests.support.integration_isolation import integration_auth_headers

AUTH_HEADERS = integration_auth_headers()
REQUIRES_DB = not os.environ.get("DATABASE_URL")
REQUIRES_DEMO_PLAYGROUND = not dev_playground_enabled()


def _demo_tenant_db_configured() -> bool:
    raw = os.environ.get("TENANT_DATABASE_URL") or os.environ.get("ALEMBIC_TENANT_DATABASE_URL")
    if not raw or not str(raw).strip():
        return False
    try:
        assert_tenant_database_url_allowed(str(raw).strip(), context="dispatch_cp4_execution_tests")
    except IntegrationIsolationError:
        return False
    return database_name_from_url(str(raw)) == "tenant_demo"


@pytest.fixture
def test_bypass_env():
    old = os.environ.get("TEST_BYPASS_AUTH")
    os.environ["TEST_BYPASS_AUTH"] = "1"
    yield
    if old is None:
        os.environ.pop("TEST_BYPASS_AUTH", None)
    else:
        os.environ["TEST_BYPASS_AUTH"] = old


@pytest.fixture
def override_auth_tenant(test_bypass_env):
    if REQUIRES_DEMO_PLAYGROUND or not _demo_tenant_db_configured():
        pytest.skip("CP4 execution test requires TRUCKERP_DEV_PLAYGROUND=1 and tenant_demo URL")
    install_integration_tenant_database_override(app)
    install_host_aligned_current_user_and_tenant(app)
    yield
    clear_current_user_and_tenant_overrides(app)


@pytest.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac


async def _equipment_attachment_snapshot(session, truck_id: int) -> tuple[int | None, int | None, int]:
    row = (
        await session.execute(
            text(
                "SELECT driver_id, trailer_id, version FROM equipment_current_attachments "
                "WHERE truck_id = :tid LIMIT 1"
            ).bindparams(tid=truck_id)
        )
    ).one_or_none()
    if row is None:
        return (None, None, 0)
    return (row[0], row[1], int(row[2] or 0))


@pytest.mark.skipif(REQUIRES_DB, reason="DATABASE_URL required")
@pytest.mark.skipif(REQUIRES_DEMO_PLAYGROUND, reason="TRUCKERP_DEV_PLAYGROUND=1 required")
@pytest.mark.asyncio
async def test_operational_trip_start_complete_preserves_trailer_and_equipment(
    client: AsyncClient, override_auth_tenant
):
    from app.core.db_url import to_async_pg_url
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

    driver_id, truck_id, trailer_id = await api_create_integration_fleet_bundle(
        client, AUTH_HEADERS, "cp4-exec-demo"
    )
    tag = uuid.uuid4().hex[:8]
    raw = os.environ.get("TENANT_DATABASE_URL") or os.environ.get("ALEMBIC_TENANT_DATABASE_URL")
    assert raw
    engine = create_async_engine(to_async_pg_url(str(raw)))
    Session = async_sessionmaker(engine, expire_on_commit=False)

    async with Session() as session:
        eq_before = await _equipment_attachment_snapshot(session, truck_id)

    created = await client.post(
        "/api/v1/trips",
        headers=AUTH_HEADERS,
        json={
            "job_type": "empty_trailer",
            "load_ids": [],
            "movement_origin": f"CP4-Origin-{tag}",
            "movement_destination": f"CP4-Dest-{tag}",
        },
    )
    assert created.status_code == 201, created.text
    trip_id = int(created.json()["id"])

    assigned = await client.put(
        f"/api/v1/trips/{trip_id}/assignment",
        headers=AUTH_HEADERS,
        json={"driver_id": driver_id, "truck_id": truck_id, "trailer_id": trailer_id},
    )
    assert assigned.status_code == 200, assigned.text
    assert assigned.json()["status"] == "assigned"
    assert assigned.json()["trailer_id"] == trailer_id

    async with Session() as session:
        assert await _equipment_attachment_snapshot(session, truck_id) == eq_before

    started = await client.post(
        f"/api/v1/trips/{trip_id}/execution-signal",
        headers=AUTH_HEADERS,
        json={"source": "dispatcher_manual", "reason_note": f"CP4 demo {tag}"},
    )
    assert started.status_code == 200, started.text
    assert started.json()["status"] == "in_progress"

    completed = await client.post(f"/api/v1/trips/{trip_id}/complete", headers=AUTH_HEADERS)
    assert completed.status_code == 200, completed.text
    body = completed.json()
    assert body["status"] == "completed"
    assert body["trailer_id"] == trailer_id
    assert body["member_loads"] == []

    async with Session() as session:
        assert await _equipment_attachment_snapshot(session, truck_id) == eq_before

    future = await client.post(
        "/api/v1/trips",
        headers=AUTH_HEADERS,
        json={
            "job_type": "yard_move",
            "load_ids": [],
            "movement_origin": f"CP4-Future-{tag}",
            "movement_destination": f"CP4-Future2-{tag}",
        },
    )
    assert future.status_code == 201, future.text
    future_id = int(future.json()["id"])
    future_assign = await client.put(
        f"/api/v1/trips/{future_id}/assignment",
        headers=AUTH_HEADERS,
        json={"driver_id": driver_id, "truck_id": truck_id, "trailer_id": trailer_id},
    )
    assert future_assign.status_code == 200, future_assign.text

    async with Session() as session:
        assert await _equipment_attachment_snapshot(session, truck_id) == eq_before

    await engine.dispose()
