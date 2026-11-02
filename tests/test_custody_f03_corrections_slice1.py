"""F-03 custody correction — chain replay and API slice."""

from __future__ import annotations

import os
import uuid
from datetime import datetime, timezone

import pytest
from httpx import ASGITransport, AsyncClient

os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("ALLOW_TENANT_RESOLUTION_SHORTCUTS", "true")
if not os.environ.get("DATABASE_URL"):
    os.environ["DATABASE_URL"] = "postgresql://test:test@db.example.invalid:5432/test"

from app.constants.custody import (
    CUSTODY_EVENT_CORRECTION,
    CUSTODY_EVENT_TRIP_ACCEPT,
    CUSTODY_EVENT_YARD_HANDOFF,
    CUSTODY_OWNER_TERMINAL,
    CUSTODY_OWNER_TRIP,
    CUSTODY_PLACEMENT_STAGED,
    CUSTODY_RECONCILIATION_APPLIED,
    CUSTODY_RECONCILIATION_REVIEW_REQUIRED,
)
from app.schemas.custody import CorrectCustodyEventBody
from app.main import app
from app.models.load_custody_event import LoadCustodyEvent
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

REQUIRES_TENANT_DB = not (
    os.environ.get("TENANT_DATABASE_URL") or os.environ.get("ALEMBIC_TENANT_DATABASE_URL")
)
AUTH_HEADERS = {"host": "pytest.truckerp.me"}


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
    t1 = datetime(2026, 1, 1, 14, 0, tzinfo=timezone.utc)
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
        occurred_at=t1,
        owner=CUSTODY_OWNER_TRIP,
        trailer_id=11,
    )
    correction.corrects_event_id = 1
    correction.reconciliation_status = CUSTODY_RECONCILIATION_APPLIED
    derived = custody_reads.derive_custody_snapshot_from_events([accept, correction])
    assert derived.custody_trailer_id == 11
    assert derived.last_custody_event_id == 1


def test_correct_custody_body_requires_reason() -> None:
    with pytest.raises(Exception):
        CorrectCustodyEventBody.model_validate({"trailer_id": 2})


@pytest.mark.skipif(REQUIRES_TENANT_DB, reason="tenant database URL required")
@pytest.mark.asyncio
async def test_custody_correction_applied_without_later_events(
    client: AsyncClient, override_auth_tenant
) -> None:
    """Safe amend with no later chain events updates snapshot; original row unchanged."""
    dr = await client.get("/api/v1/drivers?limit=1", headers=AUTH_HEADERS)
    tr = await client.get("/api/v1/trucks?page=1&size=1", headers=AUTH_HEADERS)
    rr = await client.get("/api/v1/trailers?page=1&size=2", headers=AUTH_HEADERS)
    assert dr.status_code == 200 and tr.status_code == 200 and rr.status_code == 200
    trailers = rr.json().get("items") or []
    if len(trailers) < 2:
        pytest.skip("need two trailers")
    t1, t2 = int(trailers[0]["id"]), int(trailers[1]["id"])
    driver_id = int(dr.json()[0]["id"])
    truck_id = int(tr.json()["items"][0]["id"])

    lr = await client.get("/api/v1/loads?page=1&size=5", headers=AUTH_HEADERS)
    assert lr.status_code == 200
    load_id = int(lr.json()["items"][0]["id"])

    trip_body = {
        "driver_id": driver_id,
        "truck_id": truck_id,
        "trailer_id": t1,
        "load_ids": [load_id],
    }
    cr = await client.post("/api/v1/trips", headers=AUTH_HEADERS, json=trip_body)
    assert cr.status_code == 201, cr.text
    trip_id = int(cr.json()["id"])

    acc = await accept_custody(client, AUTH_HEADERS, trip_id, load_id, reset_unknown=True)
    assert acc.status_code == 200, acc.text
    event_id = int(acc.json()["event"]["id"])
    assert acc.json()["snapshot"]["custody_trailer_id"] == t1

    corr = await client.post(
        f"/api/v1/loads/{load_id}/custody-events/{event_id}/correct",
        headers=AUTH_HEADERS,
        json={
            "reason": "Wrong trailer recorded at pickup",
            "trailer_id": t2,
            "idempotency_key": f"corr-{uuid.uuid4().hex}",
        },
    )
    assert corr.status_code == 200, corr.text
    body = corr.json()
    assert body["reconciliation_status"] == CUSTODY_RECONCILIATION_APPLIED
    assert body["snapshot"]["custody_trailer_id"] == t2
    assert body["original_event"]["trailer_id"] == t1
    assert body["correction_event"]["corrects_event_id"] == event_id
    assert body["correction_event"]["correction_reason"] == "Wrong trailer recorded at pickup"

    hist = await client.get(f"/api/v1/loads/{load_id}/custody-events", headers=AUTH_HEADERS)
    assert hist.status_code == 200
    types = [x["event_type"] for x in hist.json()["items"]]
    assert types.count(CUSTODY_EVENT_TRIP_ACCEPT) == 1
    assert types.count(CUSTODY_EVENT_CORRECTION) == 1


@pytest.mark.skipif(REQUIRES_TENANT_DB, reason="tenant database URL required")
@pytest.mark.asyncio
async def test_custody_correction_review_required_with_later_handoff(
    client: AsyncClient, override_auth_tenant
) -> None:
    dr = await client.get("/api/v1/drivers?limit=1", headers=AUTH_HEADERS)
    tr = await client.get("/api/v1/trucks?page=1&size=1", headers=AUTH_HEADERS)
    rr = await client.get("/api/v1/trailers?page=1&size=2", headers=AUTH_HEADERS)
    assert dr.status_code == 200 and tr.status_code == 200 and rr.status_code == 200
    trailers = rr.json().get("items") or []
    if len(trailers) < 2:
        pytest.skip("need two trailers")
    t1, t2 = int(trailers[0]["id"]), int(trailers[1]["id"])
    driver_id = int(dr.json()[0]["id"])
    truck_id = int(tr.json()["items"][0]["id"])
    terminal_id = await ensure_active_terminal(client, AUTH_HEADERS)

    lr = await client.get("/api/v1/loads?page=1&size=10", headers=AUTH_HEADERS)
    assert lr.status_code == 200
    load_id = int(lr.json()["items"][1]["id"] if len(lr.json()["items"]) > 1 else lr.json()["items"][0]["id"])

    cr = await client.post(
        "/api/v1/trips",
        headers=AUTH_HEADERS,
        json={
            "driver_id": driver_id,
            "truck_id": truck_id,
            "trailer_id": t1,
            "load_ids": [load_id],
        },
    )
    assert cr.status_code == 201, cr.text
    trip_id = int(cr.json()["id"])

    acc = await accept_custody(client, AUTH_HEADERS, trip_id, load_id, reset_unknown=True)
    assert acc.status_code == 200, acc.text
    event_id = int(acc.json()["event"]["id"])
    snap_before = acc.json()["snapshot"]

    start = await client.post(f"/api/v1/trips/{trip_id}/start-execution", headers=AUTH_HEADERS, json={})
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
    assert snap_after_handoff["custody_owner"] == CUSTODY_OWNER_TERMINAL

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
    assert corr.json()["snapshot"]["custody_terminal_id"] == snap_after_handoff["custody_terminal_id"]
    assert corr.json()["original_event"]["trailer_id"] == t1
