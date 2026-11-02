"""Dispatch home: assign ready load → planned trip with equipment (API contract)."""

from __future__ import annotations

import os
import uuid
from datetime import date

import pytest
from httpx import ASGITransport, AsyncClient

os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("ALLOW_TENANT_RESOLUTION_SHORTCUTS", "true")
os.environ.setdefault("TEST_BYPASS_AUTH", "1")

from app.core.integration_db_guard import (
    IntegrationIsolationError,
    assert_tenant_database_url_allowed,
    database_name_from_url,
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
REQUIRES_DISPOSABLE_TENANT_DB = not (
    os.environ.get("TENANT_DATABASE_URL") or os.environ.get("ALEMBIC_TENANT_DATABASE_URL")
)


def _disposable_integration_tenant_db_configured() -> bool:
    raw = os.environ.get("TENANT_DATABASE_URL") or os.environ.get("ALEMBIC_TENANT_DATABASE_URL")
    if not raw or not str(raw).strip():
        return False
    try:
        assert_tenant_database_url_allowed(str(raw).strip(), context="dispatch_home_assign_tests")
    except IntegrationIsolationError:
        return False
    return database_name_from_url(str(raw)) != "tenant_demo"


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
        pytest.skip(
            "dispatch home assign tests require TENANT_DATABASE_URL on a disposable integration DB "
            "(e.g. tenant_pytest), never tenant_demo"
        )
    install_integration_tenant_database_override(app)
    install_host_aligned_current_user_and_tenant(app)
    yield
    clear_current_user_and_tenant_overrides(app)


@pytest.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac


async def _ready_load(client: AsyncClient) -> int:
    cr = await client.post("/api/v1/loads", headers=AUTH_HEADERS, json={"status": "draft"})
    assert cr.status_code == 201, cr.text
    load_id = cr.json()["id"]
    cv = cr.json()["concurrency_version"]
    patch = await client.patch(
        f"/api/v1/loads/{load_id}",
        headers=AUTH_HEADERS,
        json={
            "expected_concurrency_version": cv,
            "broker_name_snapshot": "DispatchHomeAssign",
            "broker_load_reference": f"DH-{uuid.uuid4().hex[:8]}",
            "stops": [
                {
                    "stop_type": "PICKUP",
                    "sequence": 0,
                    "city": "A",
                    "state_or_province": "ON",
                    "appointment_date": date.today().isoformat(),
                },
                {"stop_type": "DELIVERY", "sequence": 1, "city": "B", "state_or_province": "ON"},
            ],
        },
    )
    assert patch.status_code == 200, patch.text
    mr = await client.post(
        f"/api/v1/loads/{load_id}/mark-ready",
        headers=AUTH_HEADERS,
        json={"expected_concurrency_version": patch.json()["concurrency_version"]},
    )
    assert mr.status_code == 200, mr.text
    return int(load_id)


async def _assign_load_like_ui(
    client: AsyncClient,
    load_id: int,
    *,
    driver_id: int,
    truck_id: int,
    trailer_id: int,
) -> dict:
    """Mirrors createTripForLoadAssignment: POST /trips then PUT …/assignment."""
    created = await client.post(
        "/api/v1/trips",
        headers=AUTH_HEADERS,
        json={
            "status": "planned",
            "load_ids": [load_id],
            "driver_id": driver_id,
            "truck_id": truck_id,
            "trailer_id": trailer_id,
        },
    )
    assert created.status_code in (200, 201), created.text
    trip = created.json()
    trip_id = int(trip["id"])
    assigned = await client.put(
        f"/api/v1/trips/{trip_id}/assignment",
        headers=AUTH_HEADERS,
        json={
            "driver_id": driver_id,
            "truck_id": truck_id,
            "trailer_id": trailer_id,
        },
    )
    assert assigned.status_code == 200, assigned.text
    return assigned.json()


@pytest.mark.skipif(REQUIRES_DB, reason="DATABASE_URL required")
@pytest.mark.skipif(REQUIRES_DISPOSABLE_TENANT_DB, reason="TENANT_DATABASE_URL required")
class TestDispatchHomeAssignTrip:
    async def test_assign_creates_trip_with_load_and_equipment(
        self, client: AsyncClient, override_auth_tenant
    ) -> None:
        load_id = await _ready_load(client)
        driver_id, truck_id, trailer_id = await api_create_integration_fleet_bundle(
            client, AUTH_HEADERS, "dh-assign"
        )

        detail = await _assign_load_like_ui(
            client,
            load_id,
            driver_id=driver_id,
            truck_id=truck_id,
            trailer_id=trailer_id,
        )
        assert detail["trip_number"]
        assert detail["driver_id"] == driver_id
        assert detail["truck_id"] == truck_id
        assert detail["trailer_id"] == trailer_id
        member_load_ids = [m["load_id"] for m in detail.get("member_loads") or []]
        assert load_id in member_load_ids

        reopened = await client.get(f"/api/v1/trips/{detail['id']}", headers=AUTH_HEADERS)
        assert reopened.status_code == 200, reopened.text
        body = reopened.json()
        assert body["driver_id"] == driver_id
        assert body["truck_id"] == truck_id
        assert body["trailer_id"] == trailer_id

        listed = await client.get(
            "/api/v1/loads",
            headers=AUTH_HEADERS,
            params={"dispatch_unassigned": "true", "page": 1, "size": 50},
        )
        assert listed.status_code == 200, listed.text
        assert load_id not in [x["id"] for x in listed.json().get("items", [])]

    async def test_duplicate_trip_for_same_load_rejected(
        self, client: AsyncClient, override_auth_tenant
    ) -> None:
        load_id = await _ready_load(client)
        d1, t1, r1 = await api_create_integration_fleet_bundle(client, AUTH_HEADERS, "dh-dup1")
        d2, t2, r2 = await api_create_integration_fleet_bundle(client, AUTH_HEADERS, "dh-dup2")
        await _assign_load_like_ui(
            client, load_id, driver_id=d1, truck_id=t1, trailer_id=r1
        )

        second = await client.post(
            "/api/v1/trips",
            headers=AUTH_HEADERS,
            json={"status": "planned", "load_ids": [load_id], "driver_id": d2, "truck_id": t2, "trailer_id": r2},
        )
        assert second.status_code == 409, second.text
        detail = second.json().get("detail") or {}
        assert detail.get("code") in {"LOAD_PLANNED_ON_OTHER_TRIP", "LOAD_ACTIVE_ON_OTHER_TRIP"}

    async def test_post_success_put_failure_preserves_trip_and_allows_recovery(
        self, client: AsyncClient, override_auth_tenant
    ) -> None:
        load_id = await _ready_load(client)
        driver_id, truck_id, trailer_id = await api_create_integration_fleet_bundle(
            client, AUTH_HEADERS, "dh-partial"
        )

        created = await client.post(
            "/api/v1/trips",
            headers=AUTH_HEADERS,
            json={
                "status": "planned",
                "load_ids": [load_id],
                "driver_id": driver_id,
                "truck_id": truck_id,
                "trailer_id": trailer_id,
            },
        )
        assert created.status_code in (200, 201), created.text
        trip_id = int(created.json()["id"])
        trip_number = created.json().get("trip_number")

        failed_put = await client.put(
            f"/api/v1/trips/{trip_id}/assignment",
            headers=AUTH_HEADERS,
            json={"driver_id": 9_999_999, "truck_id": truck_id, "trailer_id": trailer_id},
        )
        assert failed_put.status_code in (400, 404, 422), failed_put.text

        reopened = await client.get(f"/api/v1/trips/{trip_id}", headers=AUTH_HEADERS)
        assert reopened.status_code == 200, reopened.text
        body = reopened.json()
        assert body.get("trip_number") == trip_number
        member_load_ids = [m["load_id"] for m in body.get("member_loads") or []]
        assert load_id in member_load_ids

        duplicate_post = await client.post(
            "/api/v1/trips",
            headers=AUTH_HEADERS,
            json={
                "status": "planned",
                "load_ids": [load_id],
                "driver_id": driver_id,
                "truck_id": truck_id,
                "trailer_id": trailer_id,
            },
        )
        assert duplicate_post.status_code == 409, duplicate_post.text

        recovered = await client.put(
            f"/api/v1/trips/{trip_id}/assignment",
            headers=AUTH_HEADERS,
            json={"driver_id": driver_id, "truck_id": truck_id, "trailer_id": trailer_id},
        )
        assert recovered.status_code == 200, recovered.text
        assert recovered.json()["driver_id"] == driver_id
