"""F-03 custody correction — chain replay and API slice."""

from __future__ import annotations

import os
import uuid

import pytest
from httpx import ASGITransport, AsyncClient

os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("ALLOW_TENANT_RESOLUTION_SHORTCUTS", "true")
if not os.environ.get("DATABASE_URL"):
    os.environ["DATABASE_URL"] = "postgresql://test:test@db.example.invalid:5432/test"

from datetime import datetime, timezone

from app.constants.custody import (
    CUSTODY_EVENT_CORRECTION,
    CUSTODY_EVENT_TRIP_ACCEPT,
    CUSTODY_OWNER_TERMINAL,
    CUSTODY_OWNER_TRIP,
    CUSTODY_PLACEMENT_STAGED,
    CUSTODY_RECONCILIATION_APPLIED,
    CUSTODY_RECONCILIATION_REVIEW_REQUIRED,
)
from app.main import app
from app.models.load_custody_event import LoadCustodyEvent
from app.schemas.custody import CorrectCustodyEventBody
from app.services import load_custody as custody_reads
from tests.support.custody_http import (
    accept_custody,
    ensure_active_terminal,
    yard_handoff,
)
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


def _ev(
    *,
    eid: int,
    load_id: int = 1,
    event_type: str,
    occurred_at: datetime,
    owner: str,
    placement: str = "on_trailer",
    trip_id: int | None = 1,
    terminal_id: int | None = None,
    trailer_id: int | None = 10,
) -> LoadCustodyEvent:
    now = datetime.now(timezone.utc)
    return LoadCustodyEvent(
        id=eid,
        tenant_id=1,
        load_id=load_id,
        event_type=event_type,
        occurred_at=occurred_at,
        recorded_at=now,
        custody_owner_after=owner,
        placement_after=placement,
        trip_id=trip_id,
        terminal_id=terminal_id,
        trailer_id=trailer_id,
        actor_user_id=1,
        source="api",
        notes=None,
        idempotency_key=None,
        corrects_event_id=None,
        correction_reason=None,
        reconciliation_status=None,
        created_at=now,
    )


def test_derive_snapshot_applies_correction_overlay() -> None:
    t0 = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)
    accept = _ev(
        eid=1,
        event_type=CUSTODY_EVENT_TRIP_ACCEPT,
        occurred_at=t0,
        owner=CUSTODY_OWNER_TRIP,
        trailer_id=10,
    )
    correction = _ev(
        eid=2,
        event_type=CUSTODY_EVENT_CORRECTION,
        occurred_at=t0,
        owner=CUSTODY_OWNER_TRIP,
        trailer_id=11,
    )
    correction.corrects_event_id = 1
    correction.reconciliation_status = CUSTODY_RECONCILIATION_APPLIED
    derived = custody_reads.derive_custody_snapshot_from_events([accept, correction])
    assert derived.custody_trailer_id == 11
    assert derived.last_custody_event_id == 1


def test_derive_latest_applied_correction_wins() -> None:
    t0 = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)
    accept = _ev(
        eid=1,
        event_type=CUSTODY_EVENT_TRIP_ACCEPT,
        occurred_at=t0,
        owner=CUSTODY_OWNER_TRIP,
        trailer_id=10,
    )
    first = _ev(
        eid=2,
        event_type=CUSTODY_EVENT_CORRECTION,
        occurred_at=t0,
        owner=CUSTODY_OWNER_TRIP,
        trailer_id=11,
    )
    first.corrects_event_id = 1
    first.reconciliation_status = CUSTODY_RECONCILIATION_APPLIED
    second = _ev(
        eid=3,
        event_type=CUSTODY_EVENT_CORRECTION,
        occurred_at=t0,
        owner=CUSTODY_OWNER_TRIP,
        trailer_id=12,
    )
    second.corrects_event_id = 1
    second.reconciliation_status = CUSTODY_RECONCILIATION_APPLIED
    derived = custody_reads.derive_custody_snapshot_from_events([accept, first, second])
    assert derived.custody_trailer_id == 12


def test_merge_explicit_null_clears_trailer() -> None:
    t0 = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)
    target = _ev(
        eid=1,
        event_type=CUSTODY_EVENT_TRIP_ACCEPT,
        occurred_at=t0,
        owner=CUSTODY_OWNER_TERMINAL,
        placement=CUSTODY_PLACEMENT_STAGED,
        trip_id=None,
        terminal_id=5,
        trailer_id=10,
    )
    baseline = custody_reads.effective_correction_baseline(target, None)
    body = CorrectCustodyEventBody.model_validate(
        {"reason": "clear trailer", "trailer_id": None, "placement_after": "staged"}
    )
    merged = custody_reads.merge_correction_amendments(baseline, body)
    assert merged["trailer_id"] is None


def test_second_correction_uses_latest_applied_baseline() -> None:
    t0 = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)
    t1 = datetime(2026, 1, 1, 13, 30, tzinfo=timezone.utc)
    original = _ev(
        eid=1,
        event_type=CUSTODY_EVENT_TRIP_ACCEPT,
        occurred_at=t0,
        owner=CUSTODY_OWNER_TRIP,
        trailer_id=500,
    )
    correction1 = _ev(
        eid=2,
        event_type=CUSTODY_EVENT_CORRECTION,
        occurred_at=t0,
        owner=CUSTODY_OWNER_TRIP,
        trailer_id=600,
    )
    correction1.corrects_event_id = 1
    correction1.reconciliation_status = CUSTODY_RECONCILIATION_APPLIED
    events = [original, correction1]
    baseline = custody_reads.effective_correction_baseline(
        original,
        custody_reads.latest_applied_correction_for_target(events, 1),
    )
    assert baseline["trailer_id"] == 600
    body2 = CorrectCustodyEventBody.model_validate(
        {"reason": "Fix pickup time only", "occurred_at": t1.isoformat()}
    )
    merged2 = custody_reads.merge_correction_amendments(baseline, body2)
    assert merged2["trailer_id"] == 600
    assert merged2["occurred_at"] == t1
    correction2 = _ev(
        eid=3,
        event_type=CUSTODY_EVENT_CORRECTION,
        occurred_at=t1,
        owner=CUSTODY_OWNER_TRIP,
        trailer_id=600,
    )
    correction2.corrects_event_id = 1
    correction2.reconciliation_status = CUSTODY_RECONCILIATION_APPLIED
    derived = custody_reads.derive_custody_snapshot_from_events(
        [original, correction1, correction2]
    )
    assert derived.custody_trailer_id == 600
    assert derived.custody_since_at == t1


def test_idempotency_replay_a_after_b_uses_pre_a_baseline() -> None:
    """Retry correction A after B exists must validate against baseline at A's creation."""
    t0 = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)
    t1 = datetime(2026, 1, 1, 13, 0, tzinfo=timezone.utc)
    original = _ev(
        eid=1,
        event_type=CUSTODY_EVENT_TRIP_ACCEPT,
        occurred_at=t0,
        owner=CUSTODY_OWNER_TRIP,
        trailer_id=500,
    )
    corr_a = _ev(
        eid=2,
        event_type=CUSTODY_EVENT_CORRECTION,
        occurred_at=t0,
        owner=CUSTODY_OWNER_TRIP,
        trailer_id=600,
    )
    corr_a.corrects_event_id = 1
    corr_a.reconciliation_status = CUSTODY_RECONCILIATION_APPLIED
    corr_a.correction_reason = "Trailer fix"
    corr_b = _ev(
        eid=3,
        event_type=CUSTODY_EVENT_CORRECTION,
        occurred_at=t1,
        owner=CUSTODY_OWNER_TRIP,
        trailer_id=600,
    )
    corr_b.corrects_event_id = 1
    corr_b.reconciliation_status = CUSTODY_RECONCILIATION_APPLIED
    events = [original, corr_a, corr_b]

    baseline_for_a_replay = custody_reads.effective_correction_baseline(
        original,
        custody_reads.latest_applied_correction_for_target(
            events, 1, before_correction_id=2
        ),
    )
    assert baseline_for_a_replay["trailer_id"] == 500

    body_a = CorrectCustodyEventBody.model_validate(
        {"reason": "Trailer fix", "trailer_id": 600}
    )
    replay_merged = custody_reads.merge_correction_amendments(baseline_for_a_replay, body_a)
    assert custody_reads.correction_matches_request(corr_a, replay_merged, reason="Trailer fix")

    body_bad = CorrectCustodyEventBody.model_validate(
        {"reason": "Different reason", "trailer_id": 600}
    )
    replay_bad = custody_reads.merge_correction_amendments(baseline_for_a_replay, body_bad)
    assert not custody_reads.correction_matches_request(
        corr_a, replay_bad, reason="Different reason"
    )


def test_coherence_rejects_trip_owner_with_terminal() -> None:
    with pytest.raises(Exception) as exc:
        custody_reads.validate_custody_event_coherence(
            custody_owner_after=CUSTODY_OWNER_TRIP,
            placement_after="on_trailer",
            trip_id=1,
            terminal_id=99,
            trailer_id=2,
        )
    assert exc.value.status_code == 422


def test_correction_matches_request_requires_same_reason() -> None:
    t0 = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)
    row = _ev(
        eid=2,
        event_type=CUSTODY_EVENT_CORRECTION,
        occurred_at=t0,
        owner=CUSTODY_OWNER_TRIP,
        trailer_id=11,
    )
    row.correction_reason = "first reason"
    merged = {
        "occurred_at": t0,
        "custody_owner_after": CUSTODY_OWNER_TRIP,
        "placement_after": "on_trailer",
        "trip_id": 1,
        "terminal_id": None,
        "trailer_id": 11,
        "notes": None,
    }
    assert custody_reads.correction_matches_request(row, merged, reason="first reason")
    assert not custody_reads.correction_matches_request(row, merged, reason="other reason")


def test_correct_custody_body_requires_reason() -> None:
    with pytest.raises(Exception):
        CorrectCustodyEventBody.model_validate({"trailer_id": 2})


@pytest.fixture
async def integration_scope(client, override_auth_tenant):
    async with integration_scope_context(client, AUTH_HEADERS, "f03_custody") as scope:
        yield scope


async def _create_second_trailer(client: AsyncClient, scope, tag: str) -> int:
    suffix = uuid.uuid4().hex[:10]
    rr = await client.post(
        "/api/v1/trailers",
        headers=AUTH_HEADERS,
        json={
            "unit_number": f"F03-{tag}-{suffix[:6]}",
            "vin": f"3{suffix.upper()}F{uuid.uuid4().hex[:8].upper()}"[:17],
            "ownership_type": "company",
            "plate_number": f"F{suffix[:6]}",
            "plate_region": "ON",
            "year": 2020,
            "make": "Test",
            "status": "active",
        },
    )
    assert rr.status_code == 201, rr.text
    trailer_id = int(rr.json()["id"])
    scope.tracker.track_trailer(trailer_id)
    return trailer_id


async def _create_assigned_trip_for_load(
    client: AsyncClient,
    scope,
    load_id: int,
    *,
    driver_id: int,
    truck_id: int,
    trailer_id: int,
) -> int:
    created = await scope.post_planned_trip([load_id])
    assert created.status_code == 201, created.text
    trip_id = int(created.json()["id"])
    assigned = await client.put(
        f"/api/v1/trips/{trip_id}/assignment",
        headers=AUTH_HEADERS,
        json={"driver_id": driver_id, "truck_id": truck_id, "trailer_id": trailer_id},
    )
    assert assigned.status_code == 200, assigned.text
    return trip_id


@pytest.mark.skipif(REQUIRES_TENANT_DB, reason="tenant database URL required")
@pytest.mark.asyncio
async def test_custody_correction_applied_without_later_events(
    client: AsyncClient, integration_scope
) -> None:
    driver_id, truck_id, t1 = await integration_scope.create_fleet_bundle("F03-A")
    t2 = await _create_second_trailer(client, integration_scope, "B")
    ready = await integration_scope.create_ready_load(f"F03-{uuid.uuid4().hex[:8]}")
    load_id = int(ready["id"])
    trip_id = await _create_assigned_trip_for_load(
        client, integration_scope, load_id,
        driver_id=driver_id, truck_id=truck_id, trailer_id=t1,
    )

    acc = await accept_custody(client, AUTH_HEADERS, trip_id, load_id, reset_unknown=False)
    assert acc.status_code == 200, acc.text
    event_id = int(acc.json()["event"]["id"])

    idem = f"corr-{uuid.uuid4().hex}"
    corr = await client.post(
        f"/api/v1/loads/{load_id}/custody-events/{event_id}/correct",
        headers=AUTH_HEADERS,
        json={
            "reason": "Wrong trailer recorded at pickup",
            "trailer_id": t2,
            "idempotency_key": idem,
        },
    )
    assert corr.status_code == 200, corr.text
    body = corr.json()
    assert body["reconciliation_status"] == CUSTODY_RECONCILIATION_APPLIED
    assert body["snapshot"]["custody_trailer_id"] == t2

    replay = await client.post(
        f"/api/v1/loads/{load_id}/custody-events/{event_id}/correct",
        headers=AUTH_HEADERS,
        json={
            "reason": "Wrong trailer recorded at pickup",
            "trailer_id": t2,
            "idempotency_key": idem,
        },
    )
    assert replay.status_code == 200, replay.text
    assert replay.json()["replayed"] is True

    bad_replay = await client.post(
        f"/api/v1/loads/{load_id}/custody-events/{event_id}/correct",
        headers=AUTH_HEADERS,
        json={
            "reason": "Different reason",
            "trailer_id": t2,
            "idempotency_key": idem,
        },
    )
    assert bad_replay.status_code == 409


@pytest.mark.skipif(REQUIRES_TENANT_DB, reason="tenant database URL required")
@pytest.mark.asyncio
async def test_custody_correction_review_required_with_later_handoff(
    client: AsyncClient, integration_scope
) -> None:
    driver_id, truck_id, t1 = await integration_scope.create_fleet_bundle("F03-HO")
    t2 = await _create_second_trailer(client, integration_scope, "HO2")
    terminal_id = await ensure_active_terminal(client, AUTH_HEADERS)
    ready = await integration_scope.create_ready_load(f"F03-HO-{uuid.uuid4().hex[:8]}")
    load_id = int(ready["id"])
    trip_id = await _create_assigned_trip_for_load(
        client, integration_scope, load_id,
        driver_id=driver_id, truck_id=truck_id, trailer_id=t1,
    )

    acc = await accept_custody(client, AUTH_HEADERS, trip_id, load_id, reset_unknown=False)
    assert acc.status_code == 200, acc.text
    event_id = int(acc.json()["event"]["id"])

    start = await client.post(
        f"/api/v1/trips/{trip_id}/execution-signal",
        headers=AUTH_HEADERS,
        json={"source": "dispatcher_manual", "reason_note": "F-03 review_required setup"},
    )
    assert start.status_code in (200, 409), start.text

    handoff = await yard_handoff(
        client,
        AUTH_HEADERS,
        trip_id,
        load_id,
        terminal_id=terminal_id,
        placement=CUSTODY_PLACEMENT_STAGED,
    )
    assert handoff.status_code == 200, handoff.text
    snap_after_handoff = handoff.json()["snapshot"]

    corr = await client.post(
        f"/api/v1/loads/{load_id}/custody-events/{event_id}/correct",
        headers=AUTH_HEADERS,
        json={
            "reason": "Pickup trailer id was wrong",
            "trailer_id": t2,
            "idempotency_key": f"corr-{uuid.uuid4().hex}",
        },
    )
    assert corr.status_code == 200, corr.text
    assert corr.json()["reconciliation_status"] == CUSTODY_RECONCILIATION_REVIEW_REQUIRED
    assert corr.json()["snapshot"]["custody_owner"] == snap_after_handoff["custody_owner"]
