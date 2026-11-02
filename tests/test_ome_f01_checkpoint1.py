"""OME F-01 checkpoint 1 — resource locks, committed schedule exclusivity, execution T2."""

from __future__ import annotations

import asyncio
import os
import time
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
from tests.support.integration_isolation import integration_auth_headers
from tests.support.integration_test_resources import integration_scope_context

SKIP = "db.example.invalid" in (os.environ.get("DATABASE_URL") or "")

# Cross-tenant F-01 isolation: NOT VERIFIED — requires a valid multi-tenant disposable DB.


async def _backend_pid(session: AsyncSession) -> int:
    return int(await session.scalar(text("SELECT pg_backend_pid()")))


async def _pg_blocked_by_holder(
    monitor: AsyncSession, *, blocked_pid: int, holder_pid: int
) -> bool:
    blockers = await monitor.scalar(
        text("SELECT pg_blocking_pids(:blocked_pid)"),
        {"blocked_pid": blocked_pid},
    )
    if blockers is None:
        return False
    return holder_pid in list(blockers)


async def _wait_until_blocked_by_holder(
    Session: async_sessionmaker,
    *,
    pids: dict[str, int | None],
    b_contending: asyncio.Event,
    b_finished: asyncio.Event,
    timeout_s: float = 3.0,
) -> bool:
    await b_contending.wait()
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline and not b_finished.is_set():
        holder = pids.get("a")
        blocked = pids.get("b")
        if holder is not None and blocked is not None:
            async with Session() as db:
                if await _pg_blocked_by_holder(
                    db, blocked_pid=blocked, holder_pid=holder
                ):
                    return True
        await asyncio.sleep(0.05)
    return False


async def _run_concurrent_assignment_lock_proof(
    *,
    tenant_id: int,
    tenant_url: str,
    trip_a: int,
    trip_b: int,
    body_a: TripAssignmentBody,
    body_b: TripAssignmentBody,
) -> tuple[str, str, int, bool]:
    """Txn A holds locks until release; txn B blocks on A (pg_blocking_pids) then 409."""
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
                    trip_a,
                    body_a,
                    actor_user_id=1,
                    actor_label="test:ome_f01:hold",
                )
                a_holding.set()
                await asyncio.wait_for(release_a.wait(), timeout=10.0)
                await trans.commit()
                outcomes["first"] = "ok"
            except HTTPException as exc:
                await trans.rollback()
                code = exc.detail.get("code") if isinstance(exc.detail, dict) else str(exc.status_code)
                outcomes["first"] = str(code)
            except Exception:
                await trans.rollback()
                raise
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
                    await update_trip_assignment(
                        db,
                        tenant_id,
                        trip_b,
                        body_b,
                        actor_user_id=1,
                        actor_label="test:ome_f01:waiter",
                    )
                    await trans.commit()
                    outcomes["second"] = "ok"
                except HTTPException as exc:
                    await trans.rollback()
                    code = exc.detail.get("code") if isinstance(exc.detail, dict) else str(exc.status_code)
                    outcomes["second"] = str(code)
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
    blocked_while_a_open = await watch_task
    assert blocked_while_a_open, (
        f"pg_blocking_pids did not show backend {pids.get('b')} blocked by {pids.get('a')}"
    )
    assert not b_finished.is_set(), "second txn finished before first commit (not lock-blocked)"
    release_a.set()
    await asyncio.gather(a_task, b_task)

    assigned_count = 0
    async with Session() as db:
        for tid in (trip_a, trip_b):
            row = await db.scalar(
                text("select status from trips where tenant_id=:t and id=:i"),
                {"t": tenant_id, "i": tid},
            )
            if row == TRIP_CONTAINER_STATUS_ASSIGNED:
                assigned_count += 1
    await engine.dispose()
    return (
        outcomes.get("first", "missing"),
        outcomes.get("second", "missing"),
        assigned_count,
        blocked_while_a_open,
    )


async def _run_concurrent_execution_lock_proof(
    *,
    tenant_id: int,
    tenant_url: str,
    trip_a: int,
    trip_b: int,
) -> tuple[str, str, int, bool]:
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
                await start_trip_execution_from_signal(
                    db,
                    tenant_id,
                    trip_a,
                    signal_source="dispatcher_manual",
                    reason_note=None,
                    signal_at=None,
                    actor_user_id=1,
                    actor_label="test:ome_f01:hold",
                )
                a_holding.set()
                await asyncio.wait_for(release_a.wait(), timeout=10.0)
                await trans.commit()
                outcomes["first"] = "ok"
            except HTTPException as exc:
                await trans.rollback()
                code = exc.detail.get("code") if isinstance(exc.detail, dict) else str(exc.status_code)
                outcomes["first"] = str(code)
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
                    await start_trip_execution_from_signal(
                        db,
                        tenant_id,
                        trip_b,
                        signal_source="dispatcher_manual",
                        reason_note=None,
                        signal_at=None,
                        actor_user_id=1,
                        actor_label="test:ome_f01:waiter",
                    )
                    await trans.commit()
                    outcomes["second"] = "ok"
                except HTTPException as exc:
                    await trans.rollback()
                    code = exc.detail.get("code") if isinstance(exc.detail, dict) else str(exc.status_code)
                    outcomes["second"] = str(code)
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
    blocked_while_a_open = await watch_task
    assert blocked_while_a_open, (
        f"pg_blocking_pids did not show backend {pids.get('b')} blocked by {pids.get('a')}"
    )
    assert not b_finished.is_set(), "execution waiter finished before holder commit"
    release_a.set()
    await asyncio.gather(a_task, b_task)

    in_progress = 0
    async with Session() as db:
        for tid in (trip_a, trip_b):
            row = await db.scalar(
                text("select status from trips where tenant_id=:t and id=:i"),
                {"t": tenant_id, "i": tid},
            )
            if row == TRIP_CONTAINER_STATUS_IN_PROGRESS:
                in_progress += 1
    await engine.dispose()
    return (
        outcomes.get("first", "missing"),
        outcomes.get("second", "missing"),
        in_progress,
        blocked_while_a_open,
    )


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
        trip_a = tr_a.json()["id"]
        first = await integration_scope.client.put(
            f"/api/v1/trips/{trip_a}/assignment",
            headers=integration_scope.headers,
            json={"driver_id": d0, "truck_id": t0, "trailer_id": r0},
        )
        assert first.status_code == 200
        trip_b = tr_b.json()["id"]
        second = await integration_scope.client.put(
            f"/api/v1/trips/{trip_b}/assignment",
            headers=integration_scope.headers,
            json={"driver_id": d0, "truck_id": t0, "trailer_id": r0},
        )
        assert second.status_code == 409
        from app.constants.trip_dispatch import TRIP_TRAILER_PEER_ASSIGNMENT

        assert second.json()["detail"]["code"] == TRIP_TRAILER_PEER_ASSIGNMENT
        assert second.json()["detail"].get("override_eligible") is True


    async def test_schedule_update_cannot_bypass_committed_overlap(self, integration_scope) -> None:
        d0, t0, r0 = await integration_scope.create_fleet_bundle(f"F01S-{uuid.uuid4().hex[:6]}")
        now = datetime.now(timezone.utc)
        tr_a = await integration_scope.post_planned_trip([])
        tr_b = await integration_scope.post_planned_trip([])
        trip_a, trip_b = int(tr_a.json()["id"]), int(tr_b.json()["id"])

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

        await integration_scope.client.put(
            f"/api/v1/trips/{trip_b}/schedule",
            headers=integration_scope.headers,
            json={
                "planned_start_at": (now + timedelta(hours=5)).isoformat(),
                "expected_completion_at": (now + timedelta(hours=8)).isoformat(),
            },
        )
        assert (
            await integration_scope.client.put(
                f"/api/v1/trips/{trip_b}/assignment",
                headers=integration_scope.headers,
                json={"driver_id": d0, "truck_id": t0, "trailer_id": r0},
            )
        ).status_code == 200

        bad = await integration_scope.client.put(
            f"/api/v1/trips/{trip_b}/schedule",
            headers=integration_scope.headers,
            json={
                "planned_start_at": (now + timedelta(hours=1)).isoformat(),
                "expected_completion_at": (now + timedelta(hours=5)).isoformat(),
            },
        )
        assert bad.status_code == 409
        assert bad.json()["detail"]["code"] == TRIP_ASSIGNMENT_COMMITTED_SCHEDULE_OVERLAP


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

        body = TripAssignmentBody(driver_id=d0, truck_id=t0, trailer_id=r0)
        first, second, assigned_count, blocked = await _run_concurrent_assignment_lock_proof(
            tenant_id=tenant_id,
            tenant_url=tenant_url,
            trip_a=trip_a,
            trip_b=trip_b,
            body_a=body,
            body_b=body,
        )
        assert blocked, "expected pg_blocking_pids(holder) while assignment holder open"
        assert first == "ok"
        assert second == TRIP_ASSIGNMENT_COMMITTED_SCHEDULE_OVERLAP
        assert assigned_count == 1

    async def test_concurrent_overlapping_driver_assignment_one_wins(self, integration_scope) -> None:
        d0, t0, r0 = await integration_scope.create_fleet_bundle(f"F01CD-{uuid.uuid4().hex[:6]}")
        d1, t1, r1 = await integration_scope.create_fleet_bundle(f"F01CD2-{uuid.uuid4().hex[:6]}")
        tenant_id = integration_scope.tenant_id
        tenant_url = integration_scope.tenant_url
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
        first, second, assigned_count, blocked = await _run_concurrent_assignment_lock_proof(
            tenant_id=tenant_id,
            tenant_url=tenant_url,
            trip_a=trip_a,
            trip_b=trip_b,
            body_a=TripAssignmentBody(driver_id=d0, truck_id=t0, trailer_id=r0),
            body_b=TripAssignmentBody(driver_id=d0, truck_id=t1, trailer_id=r1),
        )
        assert blocked, "expected pg_blocking_pids(holder) while assignment holder open"
        assert first == "ok"
        assert second == TRIP_ASSIGNMENT_COMMITTED_SCHEDULE_OVERLAP
        assert assigned_count == 1

    async def test_concurrent_overlapping_truck_assignment_one_wins(self, integration_scope) -> None:
        d0, t0, r0 = await integration_scope.create_fleet_bundle(f"F01CT-{uuid.uuid4().hex[:6]}")
        d1, _, r1 = await integration_scope.create_fleet_bundle(f"F01CT2-{uuid.uuid4().hex[:6]}")
        tenant_id = integration_scope.tenant_id
        tenant_url = integration_scope.tenant_url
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
        first, second, assigned_count, blocked = await _run_concurrent_assignment_lock_proof(
            tenant_id=tenant_id,
            tenant_url=tenant_url,
            trip_a=trip_a,
            trip_b=trip_b,
            body_a=TripAssignmentBody(driver_id=d0, truck_id=t0, trailer_id=r0),
            body_b=TripAssignmentBody(driver_id=d1, truck_id=t0, trailer_id=r1),
        )
        assert blocked, "expected pg_blocking_pids(holder) while assignment holder open"
        assert first == "ok"
        assert second == TRIP_ASSIGNMENT_COMMITTED_SCHEDULE_OVERLAP
        assert assigned_count == 1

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

        first, second, in_progress, blocked = await _run_concurrent_execution_lock_proof(
            tenant_id=tenant_id,
            tenant_url=tenant_url,
            trip_a=trip_a,
            trip_b=trip_b,
        )
        assert blocked, "expected pg_blocking_pids(holder) during concurrent execution start"
        assert first == "ok"
        assert second == TRIP_EXECUTION_RESOURCE_CONFLICT
        assert in_progress == 1

