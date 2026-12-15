"""Trial end (owner 2026-12-15 'go at it'): unpaid trial -> 7-day grace with full access -> restricted to owner + recovery (plan request).
Paid, internal-grant and in-trial companies are never touched. Pure unit tests: no database, no network."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services import subscription_state as ss
from app.services.workspace_access import classify, path_allowed, RESTRICTED_MODES

NOW = datetime(2026, 12, 15, 12, 0, tzinfo=timezone.utc)


def sub(status="TRIAL_ACTIVE", ends_in_days: float | None = 5):
    ends = None if ends_in_days is None else NOW + timedelta(days=ends_in_days)
    return SimpleNamespace(status=status, trial_ends_at=ends, trial_started_at=NOW - timedelta(days=9), package_code="BASIC", catalogue_version_id=1)


def grant():
    return SimpleNamespace(id=1, kind="INTERNAL_NON_BILLABLE", reason="demo", review_by=(NOW + timedelta(days=90)).date())


@pytest.mark.parametrize("ends_in, state", [(5, "trial"), (-1, "trial_expired"), (-6.9, "trial_expired"), (-7, "trial_ended"), (-30, "trial_ended")])
def test_view_states_follow_trial_then_grace(ends_in, state):
    assert ss.view(sub(ends_in_days=ends_in), NOW).billing_state == state


def test_grace_end_date_is_reported_and_grant_or_payment_always_wins():
    v = ss.view(sub(ends_in_days=-2), NOW)
    assert v.grace_ends_at == (NOW + timedelta(days=5)).isoformat()
    assert ss.view(sub(ends_in_days=-30), NOW, grant()).billing_state == "internal"
    assert ss.view(sub("ACTIVE", ends_in_days=-30), NOW).billing_state == "paid"


async def _status(s, g=None, at=NOW):
    db = MagicMock(); db.scalar = AsyncMock(return_value=s)
    with patch("app.services.billing_catalogue.active_grant", AsyncMock(return_value=g)):
        return await ss.current_subscription_status(db, 1, at)


@pytest.mark.asyncio
async def test_gate_status_only_becomes_trial_ended_after_grace_with_no_grant_and_no_payment():
    assert await _status(sub(ends_in_days=5)) == "TRIAL_ACTIVE"                 # still in the trial
    assert await _status(sub(ends_in_days=-3)) == "TRIAL_ACTIVE"                # in grace: full access
    assert await _status(sub(ends_in_days=-8)) == "TRIAL_ENDED"                 # past grace
    assert await _status(sub(ends_in_days=-8), g=grant()) == "TRIAL_ACTIVE"     # internal grant (Demo): never restricted
    assert await _status(sub("ACTIVE", ends_in_days=-90)) == "ACTIVE"           # paid
    assert await _status(sub("CANCELLED", ends_in_days=-90)) == "CANCELLED"     # closed stays closed
    assert await _status(sub(ends_in_days=None)) == "TRIAL_ACTIVE"              # no end date recorded: never restricted
    assert await _status(None) is None


def tenant(status="ACTIVE"):
    return SimpleNamespace(status=status, db_status="READY", updated_at=NOW, created_at=NOW)


def test_trial_ended_company_is_restricted_to_the_recovery_area_for_the_owner_only():
    a = classify(tenant(), "TRIAL_ENDED", NOW)
    assert a.mode == "trial_ended" and a.restricted and a.authenticates and a.general_status == "Trial ended"
    assert "trial_ended" in RESTRICTED_MODES
    for ok in ("/api/v1/recovery/status", "/api/v1/recovery/request", "/api/v1/auth/me", "/api/v1/me"):
        assert path_allowed("trial_ended", ok), ok
    for blocked in ("/api/v1/loads", "/api/v1/people", "/api/v1/trips/1", "/api/v1/auth/workspaces"):
        assert not path_allowed("trial_ended", blocked), blocked
    assert classify(tenant(), "TRIAL_ACTIVE", NOW).mode == "full"               # trial or grace: normal access
    assert classify(tenant(), "ACTIVE", NOW).mode == "full"
    assert classify(tenant("SUSPENDED"), "TRIAL_ENDED", NOW).mode == "suspended"  # a suspension still wins over the trial message
