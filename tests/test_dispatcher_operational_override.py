"""Dispatcher operational override on trip assignment (tenant_pytest)."""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone

import pytest
from httpx import ASGITransport, AsyncClient

os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("ALLOW_TENANT_RESOLUTION_SHORTCUTS", "true")
os.environ.setdefault("TEST_BYPASS_AUTH", "1")

from app.constants.trip_dispatch import (
    TRIP_ASSIGNMENT_COMMITTED_SCHEDULE_OVERLAP,
    TRIP_CONTAINER_STATUS_ASSIGNED,
    TRIP_TRAILER_PEER_ASSIGNMENT,
)
from app.main import app
from tests.support.integration_auth import (
    clear_current_user_and_tenant_overrides,
    install_host_aligned_current_user_and_tenant,
    install_integration_tenant_database_override,
)
from tests.support.integration_fleet_fixtures import api_create_integration_fleet_bundle
from tests.support.integration_isolation import AUTH_HEADERS
from app.core.integration_db_guard import (
    IntegrationIsolationError,
    assert_tenant_database_url_allowed,
    database_name_from_url,
    dev_playground_enabled,
)

REQUIRES_DB = not os.environ.get("DATABASE_URL")
REQUIRES_DEMO_PLAYGROUND = not dev_playground_enabled()


def _disposable_integration_tenant_db_configured() -> bool:
    raw = os.environ.get("TENANT_DATABASE_URL") or os.environ.get("ALEMBIC_TENANT_DATABASE_URL")
    if not raw or not str(raw).strip():
        return False
    try:
        assert_tenant_database_url_allowed(str(raw).strip(), context="dispatcher_override_tests")
    except IntegrationIsolationError:
        return False
    return database_name_from_url(str(raw)) != "tenant_demo"


def _demo_tenant_db_configured() -> bool:
    raw = os.environ.get("TENANT_DATABASE_URL") or os.environ.get("ALEMBIC_TENANT_DATABASE_URL")
    if not raw or not str(raw).strip():
        return False
    try:
        assert_tenant_database_url_allowed(str(raw).strip(), context="dispatcher_override_demo_tests")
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
    if not _disposable_integration_tenant_db_configured():
        pytest.skip("Requires disposable integration tenant DB (not tenant_demo)")
    install_integration_tenant_database_override(app)
    install_host_aligned_current_user_and_tenant(app)
    yield
    clear_current_user_and_tenant_overrides(app)


@pytest.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac


@pytest.mark.skipif(REQUIRES_DB, reason="DATABASE_URL required")
@pytest.mark.asyncio
async def test_committed_overlap_override_allows_assignment(client: AsyncClient, override_auth_tenant):
    d0, t0, r0 = await api_create_integration_fleet_bundle(client, AUTH_HEADERS, "disp-ovr")
    now = datetime.now(timezone.utc)
    tr_a = await client.post("/api/v1/trips", headers=AUTH_HEADERS, json={"load_ids": []})
    tr_b = await client.post("/api/v1/trips", headers=AUTH_HEADERS, json={"load_ids": []})
    assert tr_a.status_code == 201 and tr_b.status_code == 201
    trip_a, trip_b = int(tr_a.json()["id"]), int(tr_b.json()["id"])

    for trip_id, start_h, end_h in (
        (trip_a, 0, 4),
        (trip_b, 1, 5),
    ):
        await client.put(
            f"/api/v1/trips/{trip_id}/schedule",
            headers=AUTH_HEADERS,
            json={
                "planned_start_at": (now + timedelta(hours=start_h)).isoformat(),
                "expected_completion_at": (now + timedelta(hours=end_h)).isoformat(),
            },
        )

    assert (
        await client.put(
            f"/api/v1/trips/{trip_a}/assignment",
            headers=AUTH_HEADERS,
            json={"driver_id": d0, "truck_id": t0, "trailer_id": r0},
        )
    ).status_code == 200

    blocked = await client.put(
        f"/api/v1/trips/{trip_b}/assignment",
        headers=AUTH_HEADERS,
        json={"driver_id": d0, "truck_id": t0, "trailer_id": r0},
    )
    assert blocked.status_code == 409
    body = blocked.json()["detail"]
    assert body["code"] == TRIP_ASSIGNMENT_COMMITTED_SCHEDULE_OVERLAP
    assert body.get("override_eligible") is True
    keys = [c["conflict_key"] for c in body["conflicts"]]

    ok = await client.put(
        f"/api/v1/trips/{trip_b}/assignment",
        headers=AUTH_HEADERS,
        json={
            "driver_id": d0,
            "truck_id": t0,
            "trailer_id": r0,
            "dispatcher_operational_override": {
                "reason": "Dispatcher approved overlap for yard recovery",
                "conflict_keys": keys,
            },
        },
    )
    assert ok.status_code == 200, ok.text
    assert ok.json()["status"] == TRIP_CONTAINER_STATUS_ASSIGNED


@pytest.mark.skipif(REQUIRES_DB, reason="DATABASE_URL required")
@pytest.mark.asyncio
async def test_trailer_peer_without_schedule_requires_override(
    client: AsyncClient, override_auth_tenant
):
    d0, t0, r0 = await api_create_integration_fleet_bundle(client, AUTH_HEADERS, "peer-ovr")
    tr_a = await client.post("/api/v1/trips", headers=AUTH_HEADERS, json={"load_ids": []})
    tr_b = await client.post("/api/v1/trips", headers=AUTH_HEADERS, json={"load_ids": []})
    trip_a, trip_b = int(tr_a.json()["id"]), int(tr_b.json()["id"])

    assert (
        await client.put(
            f"/api/v1/trips/{trip_a}/assignment",
            headers=AUTH_HEADERS,
            json={"driver_id": d0, "truck_id": t0, "trailer_id": r0},
        )
    ).status_code == 200

    blocked = await client.put(
        f"/api/v1/trips/{trip_b}/assignment",
        headers=AUTH_HEADERS,
        json={"driver_id": d0, "truck_id": t0, "trailer_id": r0},
    )
    assert blocked.status_code == 409
    body = blocked.json()["detail"]
    assert body["code"] == TRIP_TRAILER_PEER_ASSIGNMENT
    assert body.get("override_eligible") is True
    keys = [c["conflict_key"] for c in body["conflicts"]]

    ok = await client.put(
        f"/api/v1/trips/{trip_b}/assignment",
        headers=AUTH_HEADERS,
        json={
            "driver_id": d0,
            "truck_id": t0,
            "trailer_id": r0,
            "dispatcher_operational_override": {
                "reason": "Sequential moves same trailer",
                "conflict_keys": keys,
            },
        },
    )
    assert ok.status_code == 200, ok.text


@pytest.fixture
def override_auth_demo(test_bypass_env):
    if REQUIRES_DEMO_PLAYGROUND or not _demo_tenant_db_configured():
        pytest.skip("Demo override tests require TRUCKERP_DEV_PLAYGROUND=1 and tenant_demo")
    install_integration_tenant_database_override(app)
    install_host_aligned_current_user_and_tenant(app)
    yield
    clear_current_user_and_tenant_overrides(app)


@pytest.mark.skipif(REQUIRES_DB, reason="DATABASE_URL required")
@pytest.mark.skipif(REQUIRES_DEMO_PLAYGROUND, reason="TRUCKERP_DEV_PLAYGROUND=1 required")
@pytest.mark.asyncio
async def test_trailer_peer_override_demo_playground(client: AsyncClient, override_auth_demo):
    d0, t0, r0 = await api_create_integration_fleet_bundle(client, AUTH_HEADERS, "peer-demo")
    tr_a = await client.post("/api/v1/trips", headers=AUTH_HEADERS, json={"load_ids": []})
    tr_b = await client.post("/api/v1/trips", headers=AUTH_HEADERS, json={"load_ids": []})
    trip_a, trip_b = int(tr_a.json()["id"]), int(tr_b.json()["id"])
    assert (
        await client.put(
            f"/api/v1/trips/{trip_a}/assignment",
            headers=AUTH_HEADERS,
            json={"driver_id": d0, "truck_id": t0, "trailer_id": r0},
        )
    ).status_code == 200
    blocked = await client.put(
        f"/api/v1/trips/{trip_b}/assignment",
        headers=AUTH_HEADERS,
        json={"driver_id": d0, "truck_id": t0, "trailer_id": r0},
    )
    assert blocked.status_code == 409
    keys = [c["conflict_key"] for c in blocked.json()["detail"]["conflicts"]]
    ok = await client.put(
        f"/api/v1/trips/{trip_b}/assignment",
        headers=AUTH_HEADERS,
        json={
            "driver_id": d0,
            "truck_id": t0,
            "trailer_id": r0,
            "dispatcher_operational_override": {
                "reason": "Demo playground sequential trailer use",
                "conflict_keys": keys,
            },
        },
    )
    assert ok.status_code == 200, ok.text
