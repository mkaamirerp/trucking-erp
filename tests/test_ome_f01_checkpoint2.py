"""OME F-01 checkpoint 2 — trip create, FMP convert, promotion entry points."""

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
    TRIP_CONTAINER_STATUS_PLANNED,
)
from app.core.db_url import to_async_pg_url
from app.main import app
from app.schemas.future_movement_plan import FutureMovementConvertBody
from app.schemas.trip_read import TripAssignmentBody, TripScheduleBody
from app.services.future_movement_plans import convert_future_movement_plan
from app.services.trips import create_planned_trip, update_trip_assignment, update_trip_schedule
from tests.support.integration_auth import (
    clear_current_user_and_tenant_overrides,
    install_host_aligned_current_user_and_tenant,
)
from tests.support.integration_isolation import integration_auth_headers
from tests.support.integration_test_resources import integration_scope_context
from tests.test_ome_f01_checkpoint1 import (
    _backend_pid,
    _wait_until_blocked_by_holder,
)

SKIP = "db.example.invalid" in (os.environ.get("DATABASE_URL") or "")

# Cross-tenant F-01 isolation: NOT VERIFIED.


async def _cancel_fmp_plan(integration_scope, plan: dict) -> None:
    if plan.get("status") in ("cancelled", "converted"):
        return
    await integration_scope.client.post(
        f"/api/v1/future-movement-plans/{plan['id']}/cancel",
        headers=integration_scope.headers,
        json={"concurrency_version": plan["concurrency_version"]},
    )


def _untrack_load(integration_scope, load_id: int) -> None:
    """FMP plan_load rows block load DELETE; leave rows on demo DB, skip load teardown."""
    lid = int(load_id)
    if lid in integration_scope.tracker.load_ids:
        integration_scope.tracker.load_ids.remove(lid)


def _untrack_fleet_bundle(
    integration_scope, driver_id: int, truck_id: int, trailer_id: int
) -> None:
    """Converted FMP trips are not torn down (plan FK); skip fleet DELETE when referenced."""
    for lid, bucket in (
        (int(driver_id), integration_scope.tracker.driver_ids),
        (int(truck_id), integration_scope.tracker.truck_ids),
        (int(trailer_id), integration_scope.tracker.trailer_ids),
    ):
        if lid in bucket:
            bucket.remove(lid)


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
    async with integration_scope_context(client, headers, "ome_f01_cp2") as scope:
        scope.headers = headers
        yield scope


@pytest.mark.skipif(SKIP, reason="tenant_pytest required")
class TestF01PlannedTripCreationTentative:
    async def test_post_trips_with_equipment_stays_planned(self, integration_scope) -> None:
        d0, t0, r0 = await integration_scope.create_fleet_bundle(f"F01P-{uuid.uuid4().hex[:6]}")
        r = await integration_scope.client.post(
            "/api/v1/trips",
            headers=integration_scope.headers,
            json={
                "driver_id": d0,
                "truck_id": t0,
                "trailer_id": r0,
                "load_ids": [],
            },
        )
        assert r.status_code == 201, r.text
        integration_scope.tracker.track_trip_response(r)
        assert r.json()["status"] == TRIP_CONTAINER_STATUS_PLANNED

    async def test_overlapping_planned_trips_same_trailer_allowed(self, integration_scope) -> None:
        d0, t0, r0 = await integration_scope.create_fleet_bundle(f"F01PT-{uuid.uuid4().hex[:6]}")
        now = datetime.now(timezone.utc)
        for _ in range(2):
            r = await integration_scope.client.post(
                "/api/v1/trips",
                headers=integration_scope.headers,
                json={
                    "driver_id": d0,
                    "truck_id": t0,
                    "trailer_id": r0,
                    "load_ids": [],
                },
            )
            assert r.status_code == 201, r.text
            integration_scope.tracker.track_trip_response(r)
            assert r.json()["status"] == TRIP_CONTAINER_STATUS_PLANNED
            trip_id = int(r.json()["id"])
            sr = await integration_scope.client.put(
                f"/api/v1/trips/{trip_id}/schedule",
                headers=integration_scope.headers,
                json={
                    "planned_start_at": now.isoformat(),
                    "expected_completion_at": (now + timedelta(hours=4)).isoformat(),
                },
            )
            assert sr.status_code == 200, sr.text
            assert sr.json()["status"] == TRIP_CONTAINER_STATUS_PLANNED


@pytest.mark.skipif(SKIP, reason="tenant_pytest required")
class TestF01FmpConvertCommittedGates:
    async def test_convert_overlapping_committed_trailer_409(self, integration_scope) -> None:
        d0, t0, r0 = await integration_scope.create_fleet_bundle(f"F01FC-{uuid.uuid4().hex[:6]}")
        now = datetime.now(timezone.utc)
        load_a = await integration_scope.create_ready_load_id(f"F01FC-A-{uuid.uuid4().hex[:4]}")
        load_b = await integration_scope.create_ready_load_id(f"F01FC-B-{uuid.uuid4().hex[:4]}")

        tr = await integration_scope.post_planned_trip([load_a])
        trip_id = int(tr.json()["id"])
        await integration_scope.client.put(
            f"/api/v1/trips/{trip_id}/schedule",
            headers=integration_scope.headers,
            json={
                "planned_start_at": now.isoformat(),
                "expected_completion_at": (now + timedelta(hours=4)).isoformat(),
            },
        )
        ok = await integration_scope.client.put(
            f"/api/v1/trips/{trip_id}/assignment",
            headers=integration_scope.headers,
            json={"driver_id": d0, "truck_id": t0, "trailer_id": r0},
        )
        assert ok.status_code == 200

        cr = await integration_scope.client.post(
            "/api/v1/future-movement-plans",
            headers=integration_scope.headers,
            json={"lines": [{"load_id": load_b}]},
        )
        assert cr.status_code == 201, cr.text
        plan = cr.json()
        ur = await integration_scope.client.put(
            f"/api/v1/future-movement-plans/{plan['id']}",
            headers=integration_scope.headers,
            json={
                "concurrency_version": plan["concurrency_version"],
                "planned_start_at": (now + timedelta(hours=1)).isoformat(),
                "expected_completion_at": (now + timedelta(hours=5)).isoformat(),
            },
        )
        assert ur.status_code == 200, ur.text
        plan = ur.json()

        cv = await integration_scope.client.post(
            f"/api/v1/future-movement-plans/{plan['id']}/convert",
            headers=integration_scope.headers,
            json={
                "driver_id": d0,
                "truck_id": t0,
                "trailer_id": r0,
                "concurrency_version": plan["concurrency_version"],
            },
        )
        try:
            assert cv.status_code == 409, cv.text
            assert TRIP_ASSIGNMENT_COMMITTED_SCHEDULE_OVERLAP in cv.text
        finally:
            await _cancel_fmp_plan(integration_scope, plan)
            _untrack_load(integration_scope, load_b)

    async def test_convert_non_overlapping_committed_allowed(self, integration_scope) -> None:
        d0, t0, r0 = await integration_scope.create_fleet_bundle(f"F01FN-{uuid.uuid4().hex[:6]}")
        now = datetime.now(timezone.utc)
        load_a = await integration_scope.create_ready_load_id(f"F01FN-A-{uuid.uuid4().hex[:4]}")
        load_b = await integration_scope.create_ready_load_id(f"F01FN-B-{uuid.uuid4().hex[:4]}")

        tr = await integration_scope.post_planned_trip([load_a])
        trip_id = int(tr.json()["id"])
        await integration_scope.client.put(
            f"/api/v1/trips/{trip_id}/schedule",
            headers=integration_scope.headers,
            json={
                "planned_start_at": now.isoformat(),
                "expected_completion_at": (now + timedelta(hours=2)).isoformat(),
            },
        )
        assert (
            await integration_scope.client.put(
                f"/api/v1/trips/{trip_id}/assignment",
                headers=integration_scope.headers,
                json={"driver_id": d0, "truck_id": t0, "trailer_id": r0},
            )
        ).status_code == 200

        cr = await integration_scope.client.post(
            "/api/v1/future-movement-plans",
            headers=integration_scope.headers,
            json={"lines": [{"load_id": load_b}]},
        )
        assert cr.status_code == 201, cr.text
        plan = cr.json()
        ur = await integration_scope.client.put(
            f"/api/v1/future-movement-plans/{plan['id']}",
            headers=integration_scope.headers,
            json={
                "concurrency_version": plan["concurrency_version"],
                "planned_start_at": (now + timedelta(hours=3)).isoformat(),
                "expected_completion_at": (now + timedelta(hours=5)).isoformat(),
            },
        )
        assert ur.status_code == 200, ur.text
        plan = ur.json()

        cv = await integration_scope.client.post(
            f"/api/v1/future-movement-plans/{plan['id']}/convert",
            headers=integration_scope.headers,
            json={
                "driver_id": d0,
                "truck_id": t0,
                "trailer_id": r0,
                "concurrency_version": plan["concurrency_version"],
            },
        )
        assert cv.status_code == 200, cv.text
        assert cv.json()["status"] == TRIP_CONTAINER_STATUS_ASSIGNED
        _untrack_load(integration_scope, load_b)
        _untrack_fleet_bundle(integration_scope, d0, t0, r0)

    async def test_convert_without_schedule_bounds_not_blocked_by_missing_dates(
        self, integration_scope
    ) -> None:
        """F-01-D1: missing committed bounds on convert do not alone reject."""
        d0, t0, r0 = await integration_scope.create_fleet_bundle(f"F01FM-{uuid.uuid4().hex[:6]}")
        load_a = await integration_scope.create_ready_load_id(f"F01FM-A-{uuid.uuid4().hex[:4]}")
        load_b = await integration_scope.create_ready_load_id(f"F01FM-B-{uuid.uuid4().hex[:4]}")

        tr = await integration_scope.post_planned_trip([load_a])
        assert (
            await integration_scope.client.put(
                f"/api/v1/trips/{tr.json()['id']}/assignment",
                headers=integration_scope.headers,
                json={"driver_id": d0, "truck_id": t0, "trailer_id": r0},
            )
        ).status_code == 200

        for lid in (load_b,):
            cr = await integration_scope.client.post(
                "/api/v1/future-movement-plans",
                headers=integration_scope.headers,
                json={"lines": [{"load_id": lid}]},
            )
            assert cr.status_code == 201, cr.text
            plan = cr.json()
            cv = await integration_scope.client.post(
                f"/api/v1/future-movement-plans/{plan['id']}/convert",
                headers=integration_scope.headers,
                json={
                    "driver_id": d0,
                    "truck_id": t0,
                    "trailer_id": r0,
                    "concurrency_version": plan["concurrency_version"],
                },
            )
            assert cv.status_code == 200, cv.text
            _untrack_load(integration_scope, lid)
        _untrack_fleet_bundle(integration_scope, d0, t0, r0)


@pytest.mark.skipif(SKIP, reason="tenant_pytest required")
class TestF01PromotionPath:
    async def test_scheduled_assignment_step_rejects_overlap(
        self, integration_scope
    ) -> None:
        """Same sequence as promotion (create planned → assign) with schedule set before assign."""
        tenant_id = integration_scope.tenant_id
        tenant_url = integration_scope.tenant_url
        d0, t0, r0 = await integration_scope.create_fleet_bundle(f"F01PR-{uuid.uuid4().hex[:6]}")
        now = datetime.now(timezone.utc)
        load_a = await integration_scope.create_ready_load_id(f"F01PR-A-{uuid.uuid4().hex[:4]}")
        load_b = await integration_scope.create_ready_load_id(f"F01PR-B-{uuid.uuid4().hex[:4]}")

        tr_a = await integration_scope.post_planned_trip([load_a])
        trip_a = int(tr_a.json()["id"])
        await integration_scope.client.put(
            f"/api/v1/trips/{trip_a}/schedule",
            headers=integration_scope.headers,
            json={
                "planned_start_at": now.isoformat(),
                "expected_completion_at": (now + timedelta(hours=4)).isoformat(),
            },
        )
        assert (
            await integration_scope.client.put(
                f"/api/v1/trips/{trip_a}/assignment",
                headers=integration_scope.headers,
                json={"driver_id": d0, "truck_id": t0, "trailer_id": r0},
            )
        ).status_code == 200

        engine = create_async_engine(to_async_pg_url(tenant_url), pool_pre_ping=True)
        Session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
        async with Session() as db:
            async with db.begin():
                detail = await create_planned_trip(
                    db,
                    tenant_id,
                    load_ids=[load_b],
                )
                trip_b = int(detail.id)
                await update_trip_schedule(
                    db,
                    tenant_id,
                    trip_b,
                    TripScheduleBody(
                        planned_start_at=now + timedelta(hours=1),
                        expected_completion_at=now + timedelta(hours=5),
                    ),
                )
                with pytest.raises(HTTPException) as exc:
                    await update_trip_assignment(
                        db,
                        tenant_id,
                        trip_b,
                        TripAssignmentBody(driver_id=d0, truck_id=t0, trailer_id=r0),
                        actor_user_id=1,
                        actor_label="test:ome_f01_cp2:promo_stack",
                    )
                assert exc.value.status_code == 409
                assert exc.value.detail.get("code") == TRIP_ASSIGNMENT_COMMITTED_SCHEDULE_OVERLAP
        await engine.dispose()


async def _run_concurrent_fmp_convert_vs_assignment(
    *,
    tenant_id: int,
    tenant_url: str,
    plan_id: int,
    convert_body: FutureMovementConvertBody,
    trip_id: int,
    assignment_body: TripAssignmentBody,
) -> tuple[str, str, bool]:
    engine = create_async_engine(to_async_pg_url(tenant_url), pool_pre_ping=True)
    Session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    a_holding = asyncio.Event()
    b_contending = asyncio.Event()
    release_a = asyncio.Event()
    b_finished = asyncio.Event()
    pids: dict[str, int | None] = {"a": None, "b": None}
    outcomes: dict[str, str] = {}

    async def transaction_a() -> None:
        async with Session() as db:
            trans = await db.begin()
            try:
                pids["a"] = await _backend_pid(db)
                await update_trip_assignment(
                    db,
                    tenant_id,
                    trip_id,
                    assignment_body,
                    actor_user_id=1,
                    actor_label="test:ome_f01_cp2:hold",
                )
                a_holding.set()
                await asyncio.wait_for(release_a.wait(), timeout=10.0)
                await trans.commit()
                outcomes["assignment"] = "ok"
            except HTTPException as exc:
                await trans.rollback()
                code = exc.detail.get("code") if isinstance(exc.detail, dict) else str(exc.status_code)
                outcomes["assignment"] = str(code)
            finally:
                if not release_a.is_set():
                    release_a.set()

    async def transaction_b() -> None:
        await a_holding.wait()
        try:
            async with Session() as db:
                trans = await db.begin()
                pids["b"] = await _backend_pid(db)
                b_contending.set()
                try:
                    await convert_future_movement_plan(
                        db,
                        tenant_id,
                        plan_id,
                        convert_body,
                        actor_user_id=1,
                    )
                    await trans.commit()
                    outcomes["convert"] = "ok"
                except HTTPException as exc:
                    await trans.rollback()
                    code = exc.detail.get("code") if isinstance(exc.detail, dict) else str(exc.status_code)
                    outcomes["convert"] = str(code)
        finally:
            b_finished.set()

    a_task = asyncio.create_task(transaction_a())
    b_task = asyncio.create_task(transaction_b())
    watch_task = asyncio.create_task(
        _wait_until_blocked_by_holder(
            Session,
            pids=pids,
            b_contending=b_contending,
            b_finished=b_finished,
        )
    )
    await a_holding.wait()
    blocked = await watch_task
    assert blocked, (
        f"pg_blocking_pids did not show backend {pids.get('b')} blocked by {pids.get('a')}"
    )
    assert not b_finished.is_set()
    release_a.set()
    await asyncio.gather(a_task, b_task)
    await engine.dispose()
    return (
        outcomes.get("assignment", "missing"),
        outcomes.get("convert", "missing"),
        blocked,
    )


@pytest.mark.skipif(SKIP, reason="tenant_pytest required")
class TestF01ConcurrentFmpConvert:
    async def test_convert_blocks_while_assignment_holds_identity_lock(
        self, integration_scope
    ) -> None:
        d0, t0, r0 = await integration_scope.create_fleet_bundle(f"F01CC-{uuid.uuid4().hex[:6]}")
        now = datetime.now(timezone.utc)
        load_trip = await integration_scope.create_ready_load_id(f"F01CC-T-{uuid.uuid4().hex[:4]}")
        load_fmp = await integration_scope.create_ready_load_id(f"F01CC-F-{uuid.uuid4().hex[:4]}")

        tr = await integration_scope.post_planned_trip([load_trip])
        trip_id = int(tr.json()["id"])
        await integration_scope.client.put(
            f"/api/v1/trips/{trip_id}/schedule",
            headers=integration_scope.headers,
            json={
                "planned_start_at": now.isoformat(),
                "expected_completion_at": (now + timedelta(hours=4)).isoformat(),
            },
        )

        cr = await integration_scope.client.post(
            "/api/v1/future-movement-plans",
            headers=integration_scope.headers,
            json={"lines": [{"load_id": load_fmp}]},
        )
        assert cr.status_code == 201, cr.text
        plan = cr.json()
        ur = await integration_scope.client.put(
            f"/api/v1/future-movement-plans/{plan['id']}",
            headers=integration_scope.headers,
            json={
                "concurrency_version": plan["concurrency_version"],
                "planned_start_at": (now + timedelta(hours=1)).isoformat(),
                "expected_completion_at": (now + timedelta(hours=5)).isoformat(),
            },
        )
        assert ur.status_code == 200, ur.text
        plan = ur.json()

        first, second, blocked = await _run_concurrent_fmp_convert_vs_assignment(
            tenant_id=integration_scope.tenant_id,
            tenant_url=integration_scope.tenant_url,
            plan_id=int(plan["id"]),
            convert_body=FutureMovementConvertBody(
                driver_id=d0,
                truck_id=t0,
                trailer_id=r0,
                concurrency_version=int(plan["concurrency_version"]),
            ),
            trip_id=trip_id,
            assignment_body=TripAssignmentBody(driver_id=d0, truck_id=t0, trailer_id=r0),
        )
        assert blocked
        assert first == "ok"
        assert second == TRIP_ASSIGNMENT_COMMITTED_SCHEDULE_OVERLAP
        _untrack_load(integration_scope, load_fmp)
        _untrack_fleet_bundle(integration_scope, d0, t0, r0)
