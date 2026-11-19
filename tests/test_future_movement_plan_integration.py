"""§9A Future Movement Plan — isolated tenant DB integration."""

from __future__ import annotations

import os
import uuid

import pytest
from httpx import ASGITransport, AsyncClient

os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("ALLOW_TENANT_RESOLUTION_SHORTCUTS", "true")
if not os.environ.get("DATABASE_URL"):
    os.environ["DATABASE_URL"] = "postgresql://test:test@db.example.invalid:5432/test"

from app.main import app
from tests.support.demo_clone_integration import (
    clear_demo_clone_http_test_overrides,
    install_demo_clone_http_test_overrides,
)
from tests.support.integration_auth import (
    clear_current_user_and_tenant_overrides,
    install_host_aligned_current_user_and_tenant,
)
from tests.support.integration_test_resources import integration_scope_context
from tests.support.integration_isolation import INTEGRATION_AUTH_HOST

REQUIRES_TENANT_DB = not (
    os.environ.get("TENANT_DATABASE_URL") or os.environ.get("ALEMBIC_TENANT_DATABASE_URL")
)
AUTH_HEADERS = {"host": INTEGRATION_AUTH_HOST}


@pytest.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac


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
    install_host_aligned_current_user_and_tenant(app)
    install_demo_clone_http_test_overrides(app)
    yield
    clear_current_user_and_tenant_overrides(app)
    clear_demo_clone_http_test_overrides(app)


@pytest.fixture
async def integration_scope(client, override_auth_tenant):
    async with integration_scope_context(client, AUTH_HEADERS, "fmp_integration") as scope:
        yield scope


def _member_load_ids(trip_body: dict) -> list[int]:
    return [int(x["load_id"]) for x in (trip_body.get("member_loads") or [])]


@pytest.mark.skipif(REQUIRES_TENANT_DB, reason="TENANT_DATABASE_URL required")
@pytest.mark.asyncio
async def test_save_unassigned_no_trip_row(client, integration_scope):
    load_id = await integration_scope.create_ready_load_id("FMP-U")
    r = await client.post(
        "/api/v1/future-movement-plans",
        headers=AUTH_HEADERS,
        json={
            "origin_kind": "follow_up_inbound",
            "lines": [{"load_id": load_id}],
        },
    )
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["status"] == "unassigned"
    assert body["converted_trip_id"] is None
    assert len(body.get("lines") or []) == 1


@pytest.mark.skipif(REQUIRES_TENANT_DB, reason="TENANT_DATABASE_URL required")
@pytest.mark.asyncio
async def test_convert_creates_numbered_trip_and_planned_membership(client, integration_scope):
    load_id = await integration_scope.create_ready_load_id("FMP-C")
    driver_id, _, _ = await integration_scope.create_fleet_bundle("FMP-C")
    cr = await client.post(
        "/api/v1/future-movement-plans",
        headers=AUTH_HEADERS,
        json={"lines": [{"load_id": load_id}]},
    )
    assert cr.status_code == 201, cr.text
    plan = cr.json()
    key = f"idem-{uuid.uuid4().hex}"
    cv = await client.post(
        f"/api/v1/future-movement-plans/{plan['id']}/convert",
        headers=AUTH_HEADERS,
        json={
            "person_id": driver_id,
            "concurrency_version": plan["concurrency_version"],
            "conversion_idempotency_key": key,
        },
    )
    assert cv.status_code == 200, cv.text
    trip = cv.json()
    assert trip.get("trip_number")
    assert trip["status"] in ("planned", "assigned")
    assert load_id in _member_load_ids(trip)
    replay = await client.post(
        f"/api/v1/future-movement-plans/{plan['id']}/convert",
        headers=AUTH_HEADERS,
        json={
            "person_id": driver_id,
            "concurrency_version": plan["concurrency_version"],
            "conversion_idempotency_key": key,
        },
    )
    assert replay.status_code == 200, replay.text
    assert replay.json()["id"] == trip["id"]
    assert len(_member_load_ids(replay.json())) == len(_member_load_ids(trip))


@pytest.mark.skipif(REQUIRES_TENANT_DB, reason="TENANT_DATABASE_URL required")
@pytest.mark.asyncio
async def test_direct_post_trips_blocked_when_fmp_open(client, integration_scope):
    load_id = await integration_scope.create_ready_load_id("FMP-B")
    cr = await client.post(
        "/api/v1/future-movement-plans",
        headers=AUTH_HEADERS,
        json={"lines": [{"load_id": load_id}]},
    )
    assert cr.status_code == 201, cr.text
    tr = await client.post(
        "/api/v1/trips",
        headers=AUTH_HEADERS,
        json={"load_ids": [load_id]},
    )
    assert tr.status_code == 409, tr.text
    assert "LOAD_FUTURE_MOVEMENT_RESERVED" in tr.text


@pytest.mark.skipif(REQUIRES_TENANT_DB, reason="TENANT_DATABASE_URL required")
@pytest.mark.asyncio
async def test_foreign_fmp_blocks_convert(client, integration_scope):
    load_id = await integration_scope.create_ready_load_id("FMP-F")
    driver_id, _, _ = await integration_scope.create_fleet_bundle("FMP-F")
    p1 = await client.post(
        "/api/v1/future-movement-plans",
        headers=AUTH_HEADERS,
        json={"lines": [{"load_id": load_id}]},
    )
    assert p1.status_code == 201, p1.text
    p2 = await client.post(
        "/api/v1/future-movement-plans",
        headers=AUTH_HEADERS,
        json={"lines": [{"load_id": load_id}]},
    )
    assert p2.status_code == 409, p2.text
    plan = p1.json()
    cv = await client.post(
        f"/api/v1/future-movement-plans/{plan['id']}/convert",
        headers=AUTH_HEADERS,
        json={"person_id": driver_id, "concurrency_version": plan["concurrency_version"]},
    )
    assert cv.status_code == 200, cv.text


@pytest.mark.skipif(REQUIRES_TENANT_DB, reason="TENANT_DATABASE_URL required")
@pytest.mark.asyncio
async def test_ltl_four_plus_six_two_plans_one_trip_each(client, integration_scope):
    ids = await integration_scope.create_ready_load_ids(10, tag_prefix="FMP-LTL")
    group_a, group_b = ids[:4], ids[4:]
    driver_a, _, _ = await integration_scope.create_fleet_bundle("FMP-LTL-A")
    driver_b, _, _ = await integration_scope.create_fleet_bundle("FMP-LTL-B")
    pa = await client.post(
        "/api/v1/future-movement-plans",
        headers=AUTH_HEADERS,
        json={"lines": [{"load_id": lid, "sequence_hint": i + 1} for i, lid in enumerate(group_a)]},
    )
    pb = await client.post(
        "/api/v1/future-movement-plans",
        headers=AUTH_HEADERS,
        json={"lines": [{"load_id": lid, "sequence_hint": i + 1} for i, lid in enumerate(group_b)]},
    )
    assert pa.status_code == 201 and pb.status_code == 201, f"{pa.text} {pb.text}"
    ta = await client.post(
        f"/api/v1/future-movement-plans/{pa.json()['id']}/convert",
        headers=AUTH_HEADERS,
        json={"person_id": driver_a, "concurrency_version": pa.json()["concurrency_version"]},
    )
    tb = await client.post(
        f"/api/v1/future-movement-plans/{pb.json()['id']}/convert",
        headers=AUTH_HEADERS,
        json={"person_id": driver_b, "concurrency_version": pb.json()["concurrency_version"]},
    )
    assert ta.status_code == 200 and tb.status_code == 200, f"{ta.text} {tb.text}"
    trip_a, trip_b = ta.json(), tb.json()
    assert trip_a["id"] != trip_b["id"]
    assert trip_a["trip_number"] != trip_b["trip_number"]
    assert set(_member_load_ids(trip_a)) == set(group_a)
    assert set(_member_load_ids(trip_b)) == set(group_b)


@pytest.mark.skipif(REQUIRES_TENANT_DB, reason="TENANT_DATABASE_URL required")
@pytest.mark.asyncio
async def test_update_and_cancel_load_plan_lines(client, integration_scope):
    l1 = await integration_scope.create_ready_load_id("FMP-UC1")
    l2 = await integration_scope.create_ready_load_id("FMP-UC2")
    cr = await client.post(
        "/api/v1/future-movement-plans",
        headers=AUTH_HEADERS,
        json={"lines": [{"load_id": l1}]},
    )
    assert cr.status_code == 201, cr.text
    plan = cr.json()
    up = await client.put(
        f"/api/v1/future-movement-plans/{plan['id']}",
        headers=AUTH_HEADERS,
        json={
            "concurrency_version": plan["concurrency_version"],
            "lines": [{"load_id": l1}, {"load_id": l2, "sequence_hint": 2}],
        },
    )
    assert up.status_code == 200, up.text
    assert len(up.json().get("lines") or []) == 2
    cancel = await client.post(
        f"/api/v1/future-movement-plans/{plan['id']}/cancel",
        headers=AUTH_HEADERS,
        json={"concurrency_version": up.json()["concurrency_version"]},
    )
    assert cancel.status_code == 200, cancel.text
    assert cancel.json()["status"] == "cancelled"


class _FakeFmpLine:
    def __init__(
        self,
        *,
        line_id: int,
        load_id: int,
        sequence_hint: int | None = 0,
        released_at=None,
        converted_at=None,
        inbound_trip_id=None,
    ):
        self.id = line_id
        self.load_id = load_id
        self.sequence_hint = sequence_hint
        self.released_at = released_at
        self.converted_at = converted_at
        self.inbound_trip_id = inbound_trip_id


class _FakeFmpPlan:
    def __init__(self, *, status: str, lines: list, **kwargs):
        self.status = status
        self.lines = lines
        self.id = kwargs.get("id", 1)
        self.tenant_id = kwargs.get("tenant_id", 53)
        self.origin_kind = "manual"
        self.pickup_terminal_id = None
        self.planned_start_at = None
        self.expected_completion_at = None
        self.person_id = None
        self.truck_id = None
        self.trailer_id = None
        self.converted_trip_id = kwargs.get("converted_trip_id")
        self.notes = None
        self.concurrency_version = 1
        default_dt = _dt(2026, 10, 1, 9)
        self.created_at = kwargs.get("created_at", default_dt)
        self.updated_at = kwargs.get("updated_at", default_dt)


def _dt(year: int, month: int, day: int, hour: int = 0) -> "datetime":
    from datetime import datetime, timezone

    return datetime(year, month, day, hour, tzinfo=timezone.utc)


@pytest.mark.asyncio
class TestFmpPlanToOutVisibleLines:
    async def test_edit_to_101_and_103_shows_exactly_those_ids(self):
        from app.services.future_movement_plans import _plan_to_out

        t1 = _dt(2026, 10, 1, 10)
        plan = _FakeFmpPlan(
            status="unassigned",
            lines=[
                _FakeFmpLine(line_id=1, load_id=101, released_at=t1),
                _FakeFmpLine(line_id=2, load_id=102, released_at=t1),
                _FakeFmpLine(line_id=3, load_id=103),
                _FakeFmpLine(line_id=4, load_id=101),
            ],
        )
        db = AsyncMockPlanDb(load_numbers={101: "L-101", 103: "L-103"})
        out = await _plan_to_out(db, plan)
        assert sorted(ln.load_id for ln in out.lines) == [101, 103]

    async def test_edit_plan_shows_only_active_load_ids(self):
        from app.services.future_movement_plans import _plan_to_out

        t1 = _dt(2026, 10, 1, 10)
        plan = _FakeFmpPlan(
            status="unassigned",
            lines=[
                _FakeFmpLine(line_id=1, load_id=101, released_at=t1),
                _FakeFmpLine(line_id=2, load_id=102, released_at=t1),
                _FakeFmpLine(line_id=3, load_id=103),
            ],
        )
        db = AsyncMockPlanDb(load_numbers={103: "L-103"})
        out = await _plan_to_out(db, plan)
        assert [ln.load_id for ln in out.lines] == [103]

    async def test_second_edit_no_stale_or_duplicate_lines(self):
        from app.services.future_movement_plans import _plan_to_out

        t1 = _dt(2026, 10, 1, 10)
        t2 = _dt(2026, 10, 2, 10)
        plan = _FakeFmpPlan(
            status="unassigned",
            lines=[
                _FakeFmpLine(line_id=1, load_id=101, released_at=t1),
                _FakeFmpLine(line_id=2, load_id=102, released_at=t2),
                _FakeFmpLine(line_id=3, load_id=103, released_at=t2),
                _FakeFmpLine(line_id=4, load_id=104),
            ],
        )
        db = AsyncMockPlanDb(load_numbers={104: "L-104"})
        out = await _plan_to_out(db, plan)
        assert [ln.load_id for ln in out.lines] == [104]

    async def test_cancelled_plan_shows_last_active_snapshot(self):
        from app.constants.future_movement import FMP_STATUS_CANCELLED
        from app.services.future_movement_plans import _plan_to_out

        t1 = _dt(2026, 10, 1, 10)
        cancel_at = _dt(2026, 10, 3, 12)
        plan = _FakeFmpPlan(
            status=FMP_STATUS_CANCELLED,
            updated_at=cancel_at,
            lines=[
                _FakeFmpLine(line_id=1, load_id=101, released_at=t1),
                _FakeFmpLine(line_id=2, load_id=102, released_at=t1),
                _FakeFmpLine(line_id=3, load_id=103, released_at=cancel_at),
            ],
        )
        db = AsyncMockPlanDb(load_numbers={103: "L-103"})
        out = await _plan_to_out(db, plan)
        assert [ln.load_id for ln in out.lines] == [103]

    async def test_converted_plan_shows_converted_open_lines(self):
        from app.constants.future_movement import FMP_STATUS_CONVERTED
        from app.services.future_movement_plans import _plan_to_out

        t1 = _dt(2026, 10, 1, 10)
        converted_at = _dt(2026, 10, 4, 8)
        plan = _FakeFmpPlan(
            status=FMP_STATUS_CONVERTED,
            converted_trip_id=900,
            lines=[
                _FakeFmpLine(line_id=1, load_id=101, released_at=t1),
                _FakeFmpLine(line_id=2, load_id=201, converted_at=converted_at),
                _FakeFmpLine(line_id=3, load_id=202, converted_at=converted_at),
            ],
        )
        db = AsyncMockPlanDb(
            load_numbers={201: "L-201", 202: "L-202"},
            trip_number="T900",
        )
        out = await _plan_to_out(db, plan)
        assert {ln.load_id for ln in out.lines} == {201, 202}
        assert out.converted_trip_number == "T900"

    async def test_cancel_with_zero_active_lines_returns_empty(self):
        from app.constants.future_movement import FMP_STATUS_CANCELLED
        from app.services.future_movement_plans import _plan_to_out

        t1 = _dt(2026, 10, 1, 10)
        t2 = _dt(2026, 10, 2, 10)
        cancel_at = _dt(2026, 10, 3, 12)
        plan = _FakeFmpPlan(
            status=FMP_STATUS_CANCELLED,
            updated_at=cancel_at,
            lines=[
                _FakeFmpLine(line_id=1, load_id=101, released_at=t1),
                _FakeFmpLine(line_id=2, load_id=102, released_at=t2),
            ],
        )
        db = AsyncMockPlanDb()
        out = await _plan_to_out(db, plan)
        assert out.lines == []


class AsyncMockPlanDb:
    """Minimal async session stub for _plan_to_out unit tests."""

    def __init__(self, *, load_numbers: dict | None = None, trip_number: str | None = None):
        self._load_numbers = load_numbers or {}
        self._trip_number = trip_number

    async def refresh(self, plan, attribute_names=None):
        return None

    async def scalar(self, stmt):
        return self._trip_number

    async def execute(self, stmt):
        class _Result:
            def all(inner_self):
                return [(lid, num) for lid, num in self._load_numbers.items()]

        return _Result()
