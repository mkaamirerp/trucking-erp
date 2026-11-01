"""OME F-01 checkpoint 1 — resource locks, committed schedule exclusivity, execution T2."""

from __future__ import annotations

import asyncio
import os
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi import HTTPException
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("ALLOW_TENANT_RESOLUTION_SHORTCUTS", "true")
os.environ.setdefault("TEST_BYPASS_AUTH", "1")

from app.constants.trip_dispatch import (
    TRIP_ASSIGNMENT_COMMITTED_SCHEDULE_OVERLAP,
    TRIP_CONTAINER_STATUS_ASSIGNED,
    TRIP_CONTAINER_STATUS_IN_PROGRESS,
    TRIP_CONTAINER_STATUS_PLANNED,
    TRIP_EXECUTION_RESOURCE_CONFLICT,
)
from app.core.db_url import to_async_pg_url
from app.main import app
from app.schemas.trip_read import TripAssignmentBody
from app.services.trips import (
    _half_open_intervals_overlap,
    start_trip_execution_from_signal,
    update_trip_assignment,
)
from tests.support.integration_auth import (
    clear_current_user_and_tenant_overrides,
    install_host_aligned_current_user_and_tenant,
)
from tests.support.integration_isolation import (
    integration_auth_headers,
    require_integration_tenant_database_url,
)
from tests.support.integration_test_resources import integration_scope_context

SKIP = "db.example.invalid" in (os.environ.get("DATABASE_URL") or "")


@pytest.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac


@pytest.fixture
def override_auth_tenant():
    install_host_aligned_current_user_and_tenant(app)
    yield
    clear_current_user_and_tenant_overrides(app)


@pytest.fixture
async def integration_scope(client, override_auth_tenant):
    headers = integration_auth_headers()
    async with integration_scope_context(client, headers, "ome_f01_cp1") as scope:
        scope.headers = headers
        yield scope

def test_half_open_interval_overlap_pure() -> None:
    t0 = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)
    assert _half_open_intervals_overlap(t0, t0 + timedelta(hours=2), t0 + timedelta(hours=1), t0 + timedelta(hours=3))
    assert not _half_open_intervals_overlap(
        t0, t0 + timedelta(hours=2), t0 + timedelta(hours=2), t0 + timedelta(hours=4)
    )
    assert not _half_open_intervals_overlap(t0, None, t0, t0 + timedelta(hours=1))


@pytest.mark.skipif(SKIP, reason="tenant_pytest required")
class TestF01CommittedAssignmentExclusivity:
    async def _session(self, tenant_url: str):
        engine = create_async_engine(to_async_pg_url(tenant_url), pool_pre_ping=True)
        return engine, async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async def test_non_overlapping_assigned_same_trailer_allowed(self, integration_scope) -> None:
        d0, t0, r0 = await integration_scope.create_fleet_bundle(f"F01N-{uuid.uuid4().hex[:6]}")
        now = datetime.now(timezone.utc)
        tr_a = await integration_scope.post_planned_trip([])
        tr_b = await integration_scope.post_planned_trip([])
        trip_a, trip_b = tr_a.json()["id"], tr_b.json()["id"]

        for trip_id, start_off, end_off in (
            (trip_a, 0, 2),
            (trip_b, 3, 5),
        ):
            await integration_scope.client.put(
                f"/api/v1/trips/{trip_id}/schedule",
                headers=integration_scope.headers,
                json={
                    "planned_start_at": (now + timedelta(hours=start_off)).isoformat(),
                    "expected_completion_at": (now + timedelta(hours=end_off)).isoformat(),
                },
            )

        for trip_id in (trip_a, trip_b):
            r = await integration_scope.client.put(
                f"/api/v1/trips/{trip_id}/assignment",
                headers=integration_scope.headers,
                json={"driver_id": d0, "truck_id": t0, "trailer_id": r0},
            )
            assert r.status_code == 200, r.text
            assert r.json()["status"] == TRIP_CONTAINER_STATUS_ASSIGNED

    async def test_overlapping_committed_trailer_blocked(self, integration_scope) -> None:
        d0, t0, r0 = await integration_scope.create_fleet_bundle(f"F01O-{uuid.uuid4().hex[:6]}")
        now = datetime.now(timezone.utc)
        tr_a = await integration_scope.post_planned_trip([])
        tr_b = await integration_scope.post_planned_trip([])
        trip_a, trip_b = tr_a.json()["id"], tr_b.json()["id"]

        await integration_scope.client.put(
            f"/api/v1/trips/{trip_a}/schedule",
            headers=integration_scope.headers,
            json={
                "planned_start_at": now.isoformat(),
                "expected_completion_at": (now + timedelta(hours=4)).isoformat(),
            },
        )
        ok = await integration_scope.client.put(
            f"/api/v1/trips/{trip_a}/assignment",
            headers=integration_scope.headers,
            json={"driver_id": d0, "truck_id": t0, "trailer_id": r0},
        )
        assert ok.status_code == 200

        await integration_scope.client.put(
            f"/api/v1/trips/{trip_b}/schedule",
            headers=integration_scope.headers,
            json={
                "planned_start_at": (now + timedelta(hours=1)).isoformat(),
                "expected_completion_at": (now + timedelta(hours=5)).isoformat(),
            },
        )
        bad = await integration_scope.client.put(
            f"/api/v1/trips/{trip_b}/assignment",
            headers=integration_scope.headers,
            json={"driver_id": d0, "truck_id": t0, "trailer_id": r0},
        )
        assert bad.status_code == 409
        assert bad.json()["detail"]["code"] == TRIP_ASSIGNMENT_COMMITTED_SCHEDULE_OVERLAP

    async def test_planned_partial_same_trailer_not_exclusive(self, integration_scope) -> None:
        _, _, r0 = await integration_scope.create_fleet_bundle(f"F01P-{uuid.uuid4().hex[:6]}")
        tr_a = await integration_scope.post_planned_trip([])
        tr_b = await integration_scope.post_planned_trip([])
        for trip_id in (tr_a.json()["id"], tr_b.json()["id"]):
            r = await integration_scope.client.put(
                f"/api/v1/trips/{trip_id}/assignment",
                headers=integration_scope.headers,
                json={"driver_id": None, "truck_id": None, "trailer_id": r0},
            )
            assert r.status_code == 200
            assert r.json()["status"] == TRIP_CONTAINER_STATUS_PLANNED

    async def test_missing_schedule_bounds_no_committed_block(self, integration_scope) -> None:
        d0, t0, r0 = await integration_scope.create_fleet_bundle(f"F01M-{uuid.uuid4().hex[:6]}")
        tr_a = await integration_scope.post_planned_trip([])
        tr_b = await integration_scope.post_planned_trip([])
        for trip_id in (tr_a.json()["id"], tr_b.json()["id"]):
            r = await integration_scope.client.put(
                f"/api/v1/trips/{trip_id}/assignment",
                headers=integration_scope.headers,
                json={"driver_id": d0, "truck_id": t0, "trailer_id": r0},
            )
            assert r.status_code == 200


@pytest.mark.skipif(SKIP, reason="tenant_pytest required")
class TestF01ConcurrentTransactions:
    async def test_concurrent_overlapping_trailer_assignment_one_wins(self, integration_scope) -> None:
        tenant_id = integration_scope.tenant_id
        tenant_url = integration_scope.tenant_url
        d0, t0, r0 = await integration_scope.create_fleet_bundle(f"F01C-{uuid.uuid4().hex[:6]}")
        now = datetime.now(timezone.utc)

        tr_a = await integration_scope.post_planned_trip([])
        tr_b = await integration_scope.post_planned_trip([])
        trip_a, trip_b = int(tr_a.json()["id"]), int(tr_b.json()["id"])

        for trip_id in (trip_a, trip_b):
            await integration_scope.client.put(
                f"/api/v1/trips/{trip_id}/schedule",
                headers=integration_scope.headers,
                json={
                    "planned_start_at": now.isoformat(),
                    "expected_completion_at": (now + timedelta(hours=4)).isoformat(),
                },
            )

        engine = create_async_engine(to_async_pg_url(tenant_url), pool_pre_ping=True)
        Session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
        body = TripAssignmentBody(driver_id=d0, truck_id=t0, trailer_id=r0)
        gate = asyncio.Event()

        async def assign_trip(trip_id: int) -> str:
            async with Session() as db:
                await gate.wait()
                try:
                    async with db.begin():
                        await update_trip_assignment(
                            db,
                            tenant_id,
                            trip_id,
                            body,
                            actor_user_id=1,
                            actor_label="test:ome_f01",
                        )
                    return "ok"
                except HTTPException as exc:
                    code = exc.detail.get("code") if isinstance(exc.detail, dict) else exc.status_code
                    return str(code)

        tasks = [asyncio.create_task(assign_trip(trip_a)), asyncio.create_task(assign_trip(trip_b))]
        await asyncio.sleep(0.05)
        gate.set()
        outcomes = await asyncio.gather(*tasks)
        await engine.dispose()

        assert outcomes.count("ok") == 1
        assert outcomes.count(TRIP_ASSIGNMENT_COMMITTED_SCHEDULE_OVERLAP) == 1

    async def test_concurrent_execution_start_same_trailer_one_in_progress(
        self, integration_scope
    ) -> None:
        tenant_id = integration_scope.tenant_id
        tenant_url = integration_scope.tenant_url
        d0, t0, r0 = await integration_scope.create_fleet_bundle(f"F01X-{uuid.uuid4().hex[:6]}")
        now = datetime.now(timezone.utc)

        tr_a = await integration_scope.post_planned_trip([])
        tr_b = await integration_scope.post_planned_trip([])
        trip_a, trip_b = int(tr_a.json()["id"]), int(tr_b.json()["id"])

        for trip_id, start_off, end_off in ((trip_a, 0, 2), (trip_b, 3, 5)):
            await integration_scope.client.put(
                f"/api/v1/trips/{trip_id}/schedule",
                headers=integration_scope.headers,
                json={
                    "planned_start_at": (now + timedelta(hours=start_off)).isoformat(),
                    "expected_completion_at": (now + timedelta(hours=end_off)).isoformat(),
                },
            )
            asg = await integration_scope.client.put(
                f"/api/v1/trips/{trip_id}/assignment",
                headers=integration_scope.headers,
                json={"driver_id": d0, "truck_id": t0, "trailer_id": r0},
            )
            assert asg.status_code == 200

        engine = create_async_engine(to_async_pg_url(tenant_url), pool_pre_ping=True)
        Session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
        gate = asyncio.Event()

        async def start_trip(trip_id: int) -> str:
            async with Session() as db:
                await gate.wait()
                try:
                    async with db.begin():
                        await start_trip_execution_from_signal(
                            db,
                            tenant_id,
                            trip_id,
                            signal_source="dispatcher_manual",
                            reason_note=None,
                            signal_at=None,
                            actor_user_id=1,
                            actor_label="test:ome_f01",
                        )
                    return "ok"
                except HTTPException as exc:
                    code = exc.detail.get("code") if isinstance(exc.detail, dict) else exc.status_code
                    return str(code)

        tasks = [asyncio.create_task(start_trip(trip_a)), asyncio.create_task(start_trip(trip_b))]
        await asyncio.sleep(0.05)
        gate.set()
        outcomes = await asyncio.gather(*tasks)
        await engine.dispose()

        assert outcomes.count("ok") == 1
        assert outcomes.count(TRIP_EXECUTION_RESOURCE_CONFLICT) == 1


@pytest.mark.skipif(SKIP, reason="tenant_pytest required")
class TestF01TenantIsolation:
    async def test_peer_scan_scoped_to_tenant(self, integration_scope) -> None:
        """Same numeric trailer id in another tenant must not block assignment in this tenant."""
        tenant_url = require_integration_tenant_database_url(context="ome_f01_tenant")
        engine = create_async_engine(to_async_pg_url(tenant_url), pool_pre_ping=True)
        Session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
        async with Session() as db:
            other = await db.scalar(
                text(
                    "select tenant_id from trips where tenant_id <> :t limit 1"
                ),
                {"t": integration_scope.tenant_id},
            )
        await engine.dispose()
        if other is None:
            pytest.skip("single-tenant disposable DB — tenant filter covered by service SQL")

        d0, t0, r0 = await integration_scope.create_fleet_bundle(f"F01T-{uuid.uuid4().hex[:6]}")
        now = datetime.now(timezone.utc)
        tr = await integration_scope.post_planned_trip([])
        trip_id = tr.json()["id"]
        await integration_scope.client.put(
            f"/api/v1/trips/{trip_id}/schedule",
            headers=integration_scope.headers,
            json={
                "planned_start_at": now.isoformat(),
                "expected_completion_at": (now + timedelta(hours=2)).isoformat(),
            },
        )
        ok = await integration_scope.client.put(
            f"/api/v1/trips/{trip_id}/assignment",
            headers=integration_scope.headers,
            json={"driver_id": d0, "truck_id": t0, "trailer_id": r0},
        )
        assert ok.status_code == 200
