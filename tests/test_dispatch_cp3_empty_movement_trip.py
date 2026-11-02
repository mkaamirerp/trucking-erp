"""Dispatch CP3: operational trips without commercial Loads."""

from __future__ import annotations

import os
import uuid
from datetime import datetime, timezone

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
        assert_tenant_database_url_allowed(str(raw).strip(), context="dispatch_cp3_movement_tests")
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
            "CP3 movement tests require TENANT_DATABASE_URL on a disposable integration DB "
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


@pytest.mark.skipif(REQUIRES_DB, reason="DATABASE_URL required")
@pytest.mark.skipif(REQUIRES_DISPOSABLE_TENANT_DB, reason="TENANT_DATABASE_URL required")
@pytest.mark.asyncio
async def test_create_empty_trailer_trip_without_load(client: AsyncClient, override_auth_tenant):
    driver_id, truck_id, trailer_id = await api_create_integration_fleet_bundle(
        client, AUTH_HEADERS, "cp3-empty-trailer"
    )
    planned = datetime(2026, 11, 3, 14, 0, tzinfo=timezone.utc).isoformat().replace("+00:00", "Z")
    tag = uuid.uuid4().hex[:8]
    body = {
        "job_type": "empty_trailer",
        "load_ids": [],
        "movement_origin": f"Toronto Yard {tag}",
        "movement_destination": f"Hamilton Terminal {tag}",
        "planned_start_at": planned,
        "expected_completion_at": None,
    }
    r = await client.post("/api/v1/trips", headers=AUTH_HEADERS, json=body)
    assert r.status_code == 201, r.text
    trip = r.json()
    assert trip["job_type"] == "empty_trailer"
    assert trip["trip_number"]
    assert trip["movement_origin"] == f"Toronto Yard {tag}"
    assert trip["movement_destination"] == f"Hamilton Terminal {tag}"
    assert trip["member_loads"] == []

    assign = await client.put(
        f"/api/v1/trips/{trip['id']}/assignment",
        headers=AUTH_HEADERS,
        json={
            "driver_id": driver_id,
            "truck_id": truck_id,
            "trailer_id": trailer_id,
        },
    )
    assert assign.status_code == 200, assign.text
    assigned = assign.json()
    assert assigned["status"] == "assigned"
    assert assigned["driver_id"] == driver_id

    reopen = await client.get(f"/api/v1/trips/{trip['id']}", headers=AUTH_HEADERS)
    assert reopen.status_code == 200
    again = reopen.json()
    assert again["movement_origin"] == f"Toronto Yard {tag}"
    assert again["job_type"] == "empty_trailer"


@pytest.mark.skipif(REQUIRES_DB, reason="DATABASE_URL required")
@pytest.mark.skipif(REQUIRES_DISPOSABLE_TENANT_DB, reason="TENANT_DATABASE_URL required")
@pytest.mark.asyncio
async def test_movement_route_update_persists_on_trips_table(client: AsyncClient, override_auth_tenant):
    from app.core.db_url import to_async_pg_url
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

    tag = uuid.uuid4().hex[:8]
    create = await client.post(
        "/api/v1/trips",
        headers=AUTH_HEADERS,
        json={
            "job_type": "yard_move",
            "load_ids": [],
            "movement_origin": f"Origin-{tag}",
            "movement_destination": f"Dest-{tag}",
        },
    )
    assert create.status_code == 201, create.text
    trip_id = create.json()["id"]

    update = await client.put(
        f"/api/v1/trips/{trip_id}/movement-plan",
        headers=AUTH_HEADERS,
        json={
            "movement_origin": f"Origin2-{tag}",
            "movement_destination": f"Dest2-{tag}",
            "planned_start_at": None,
            "expected_completion_at": None,
        },
    )
    assert update.status_code == 200, update.text
    assert update.json()["movement_origin"] == f"Origin2-{tag}"

    raw = os.environ.get("TENANT_DATABASE_URL") or os.environ.get("ALEMBIC_TENANT_DATABASE_URL")
    assert raw
    engine = create_async_engine(to_async_pg_url(str(raw)))
    Session = async_sessionmaker(engine, expire_on_commit=False)
    async with Session() as session:
        row = (
            await session.execute(
                text(
                    "SELECT movement_origin, movement_destination FROM trips WHERE id = :tid"
                ).bindparams(tid=trip_id)
            )
        ).one()
    assert row[0] == f"Origin2-{tag}"
    assert row[1] == f"Dest2-{tag}"
    await engine.dispose()


@pytest.mark.skipif(REQUIRES_DB, reason="DATABASE_URL required")
@pytest.mark.skipif(REQUIRES_DISPOSABLE_TENANT_DB, reason="TENANT_DATABASE_URL required")
@pytest.mark.asyncio
async def test_movement_trip_rejects_load_ids(client: AsyncClient, override_auth_tenant):
    cr = await client.post("/api/v1/loads", headers=AUTH_HEADERS, json={"status": "draft"})
    assert cr.status_code == 201
    load_id = cr.json()["id"]
    r = await client.post(
        "/api/v1/trips",
        headers=AUTH_HEADERS,
        json={
            "job_type": "yard_move",
            "load_ids": [load_id],
            "movement_origin": "A",
            "movement_destination": "B",
        },
    )
    assert r.status_code == 400
    detail = r.json()["detail"]
    code = detail["code"] if isinstance(detail, dict) else None
    assert code == "LOADS_NOT_ALLOWED_FOR_MOVEMENT_TRIP"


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
@pytest.mark.skipif(REQUIRES_DISPOSABLE_TENANT_DB, reason="TENANT_DATABASE_URL required")
@pytest.mark.asyncio
async def test_operational_trip_start_complete_preserves_trip_trailer_and_equipment(
    client: AsyncClient, override_auth_tenant
):
    """Assigned → in_progress → completed with no custody checklist; trip trailer unchanged; no EQ writes."""
    from app.core.db_url import to_async_pg_url
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

    driver_id, truck_id, trailer_id = await api_create_integration_fleet_bundle(
        client, AUTH_HEADERS, "cp4-exec"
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
            "movement_origin": f"Origin-{tag}",
            "movement_destination": f"Dest-{tag}",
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
        eq_after_assign = await _equipment_attachment_snapshot(session, truck_id)
    assert eq_after_assign == eq_before

    started = await client.post(
        f"/api/v1/trips/{trip_id}/execution-signal",
        headers=AUTH_HEADERS,
        json={"source": "dispatcher_manual", "reason_note": "cp4 operational smoke"},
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
        eq_after_complete = await _equipment_attachment_snapshot(session, truck_id)
    assert eq_after_complete == eq_before

    future = await client.post(
        "/api/v1/trips",
        headers=AUTH_HEADERS,
        json={
            "job_type": "yard_move",
            "load_ids": [],
            "movement_origin": f"Future-{tag}",
            "movement_destination": f"Future2-{tag}",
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
        eq_after_future_assign = await _equipment_attachment_snapshot(session, truck_id)
    assert eq_after_future_assign == eq_before

    await engine.dispose()


@pytest.mark.skipif(REQUIRES_DB, reason="DATABASE_URL required")
@pytest.mark.skipif(REQUIRES_DISPOSABLE_TENANT_DB, reason="TENANT_DATABASE_URL required")
@pytest.mark.asyncio
async def test_freight_load_create_unchanged(client: AsyncClient, override_auth_tenant):
    r = await client.post("/api/v1/trips", headers=AUTH_HEADERS, json={"job_type": "freight_load", "load_ids": []})
    assert r.status_code == 201
    assert r.json()["job_type"] == "freight_load"


@pytest.mark.skipif(REQUIRES_DB, reason="DATABASE_URL required")
@pytest.mark.skipif(REQUIRES_DISPOSABLE_TENANT_DB, reason="TENANT_DATABASE_URL required")
@pytest.mark.asyncio
async def test_no_trip_load_rows_for_movement_trip(client: AsyncClient, override_auth_tenant):
    from app.core.db_url import to_async_pg_url
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

    raw = os.environ.get("TENANT_DATABASE_URL") or os.environ.get("ALEMBIC_TENANT_DATABASE_URL")
    assert raw
    engine = create_async_engine(to_async_pg_url(str(raw)))
    Session = async_sessionmaker(engine, expire_on_commit=False)

    r = await client.post(
        "/api/v1/trips",
        headers=AUTH_HEADERS,
        json={
            "job_type": "truck_reposition",
            "load_ids": [],
            "movement_origin": "Depot",
            "movement_destination": "Shop",
        },
    )
    assert r.status_code == 201
    trip_id = r.json()["id"]

    async with Session() as session:
        cnt = await session.scalar(
            text("SELECT count(*) FROM trip_loads WHERE trip_id = :tid").bindparams(tid=trip_id)
        )
    assert int(cnt or 0) == 0
    await engine.dispose()
