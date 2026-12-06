"""Payroll writes go through the one central audit writer (write_audit_event), in the same transaction.

No database: the writer is replaced by a recorder and the session by a small fake.
"""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.models.pay import TripMiles, WorkHours
from app.services import pay_runs


class FakeDb:
    def __init__(self, *scalars):
        self._scalars = list(scalars)
        self.added = []

    async def scalar(self, *_a, **_k):
        return self._scalars.pop(0)

    def add(self, row):
        self.added.append(row)

    async def flush(self):
        for i, row in enumerate(self.added, start=41):
            if getattr(row, "id", None) is None:
                row.id = i


@pytest.fixture
def audit(monkeypatch):
    rec = AsyncMock()
    monkeypatch.setattr(pay_runs, "write_audit_event", rec)
    return rec


TRIP = SimpleNamespace(id=7, trip_number="T-7", person_id=3)


@pytest.mark.asyncio
async def test_miles_are_audited_with_the_central_writer_and_must_not_swallow_errors(audit):
    db = FakeDb(TRIP)
    await pay_runs.add_miles(db, 1, 7, load_id=None, movement="empty", miles=Decimal("12.5"), origin="A",
                             destination="B", is_sample=False, provenance="odometer", actor=9, actor_label="Dana Admin")
    kw = audit.await_args.kwargs
    assert (kw["module"], kw["entity_type"], kw["action"]) == ("payroll", "trip_miles", "trip_miles_recorded")
    assert kw["tenant_id"] == 1 and kw["actor_user_id"] == 9 and kw["actor_label"] == "Dana Admin"
    assert kw["best_effort"] is False and kw["visibility"] == "finance_sensitive"
    assert kw["context_json"]["miles"] == "12.5" and kw["entity_id"] == db.added[0].id


@pytest.mark.asyncio
async def test_hours_are_audited(audit):
    db = FakeDb(TRIP, None)
    await pay_runs.add_hours(db, 1, 7, started_at=datetime(2026, 12, 1, 8, tzinfo=timezone.utc),
                             ended_at=datetime(2026, 12, 1, 16, tzinfo=timezone.utc), is_sample=False,
                             provenance="dispatch clock", actor=9)
    kw = audit.await_args.kwargs
    assert kw["entity_type"] == "work_hours" and kw["action"] == "work_hours_recorded"
    assert kw["context_json"]["person_id"] == 3


@pytest.mark.asyncio
async def test_pod_review_is_audited_without_copying_the_note(audit):
    db = FakeDb(55)
    await pay_runs.add_pod_review(db, 1, 20, 55, decision="cleared", note="signed copy seen", actor=9)
    kw = audit.await_args.kwargs
    assert kw["entity_type"] == "pod_review" and kw["context_json"] == {
        "load_id": 20, "pod_evidence_id": 55, "decision": "cleared", "has_note": True}


@pytest.mark.asyncio
@pytest.mark.parametrize("model,entity", [(TripMiles, "trip_miles"), (WorkHours, "work_hours")])
async def test_void_is_audited_once_and_a_second_void_changes_nothing(audit, model, entity):
    row = SimpleNamespace(id=5, trip_id=7, voided_at=None)
    db = FakeDb(row, None)
    await pay_runs.void_work(db, 1, model, 5, actor=9)
    kw = audit.await_args.kwargs
    assert kw["entity_type"] == entity and kw["action"] == f"{entity}_voided"
    assert kw["changed_fields"]["voided_at"]["before"] is None
    stamp = row.voided_at
    db2 = FakeDb(row, None)
    await pay_runs.void_work(db2, 1, model, 5, actor=9)
    assert row.voided_at == stamp and audit.await_count == 1


@pytest.mark.asyncio
async def test_a_failed_audit_stops_the_change(audit):
    audit.side_effect = RuntimeError("audit down")
    with pytest.raises(RuntimeError):
        await pay_runs.add_pod_review(FakeDb(55), 1, 20, 55, decision="rejected", note=None, actor=9)
