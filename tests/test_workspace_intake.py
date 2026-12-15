"""Public workspace intake API: validation (no tenant DB)."""

from __future__ import annotations

from app.models.platform import SubscriptionStatus, TenantDBStatus, TenantStatus
import pytest

from app.services.workspace_intake import (
    aggregate_intake_owner_outcome,
    ensure_platform_owner_profile,
    workspace_access_bucket,
)


def test_workspace_access_bucket_active_trial():
    assert (
        workspace_access_bucket(
            tenant_status=TenantStatus.ACTIVE.value,
            subscription_status=SubscriptionStatus.TRIAL_ACTIVE.value,
            db_status=TenantDBStatus.READY.value,
        )
        == "active"
    )


def test_workspace_access_bucket_stuck_provisioning_incomplete():
    assert (
        workspace_access_bucket(
            tenant_status=TenantStatus.PROVISIONING.value,
            subscription_status=SubscriptionStatus.TRIAL_ACTIVE.value,
            db_status=TenantDBStatus.NOT_CREATED.value,
        )
        == "incomplete"
    )


def test_workspace_access_bucket_suspended():
    assert (
        workspace_access_bucket(
            tenant_status=TenantStatus.SUSPENDED.value,
            subscription_status=SubscriptionStatus.ACTIVE.value,
            db_status=TenantDBStatus.READY.value,
        )
        == "suspended"
    )


def test_workspace_access_bucket_cancelled_subscription():
    assert (
        workspace_access_bucket(
            tenant_status=TenantStatus.ACTIVE.value,
            subscription_status=SubscriptionStatus.CANCELLED.value,
            db_status=TenantDBStatus.READY.value,
        )
        == "closed"
    )


def test_aggregate_intake_owner_outcome():
    assert aggregate_intake_owner_outcome([]) == "none"
    assert aggregate_intake_owner_outcome(["incomplete"]) == "incomplete"  # owner 2026-12-15: an unfinished company blocks too
    assert aggregate_intake_owner_outcome(["closed"]) == "closed"
    assert aggregate_intake_owner_outcome(["suspended"]) == "suspended"
    assert aggregate_intake_owner_outcome(["closed", "active"]) == "active"
    assert aggregate_intake_owner_outcome(["suspended", "active"]) == "active"
    assert aggregate_intake_owner_outcome(["incomplete", "active"]) == "active"


@pytest.mark.asyncio
async def test_ensure_platform_owner_profile_rejects_placeholder_fields():
    class _FakeDb:
        async def scalar(self, *_a, **_k):
            return None

        async def flush(self):
            return None

        def add(self, _):
            return None

    with pytest.raises(ValueError, match="owner_profile_missing_field"):
        await ensure_platform_owner_profile(
            _FakeDb(),
            email="a@example.com",
            first_name="",
            last_name="Lo",
            phone="+15550100",
            email_verified=True,
            now=__import__("datetime").datetime.now(__import__("datetime").timezone.utc),
        )


def test_workspace_intake_check_email_invalid(client):
    r = client.get("/api/v1/public/workspace-intake/check-email", params={"email": "not-an-email"})
    assert r.status_code == 400


def test_workspace_intake_rejects_unknown_package_code(client):
    r = client.post(
        "/api/v1/public/workspace-intake",
        json={
            "first_name": "Ada",
            "last_name": "Lovelace",
            "company_name": "Ada Freight Inc",
            "email": "ada@example.com",
            "confirm_email": "ada@example.com",
            "phone_number": "+1 555 0100",
            "selected_package_code": "GOLD_PLAN",
        },
    )
    assert r.status_code == 422


def test_workspace_intake_rejects_email_mismatch(client):
    r = client.post(
        "/api/v1/public/workspace-intake",
        json={
            "first_name": "Ada",
            "last_name": "Lovelace",
            "company_name": "Ada Freight Inc",
            "email": "ada@example.com",
            "confirm_email": "other@example.com",
            "phone_number": "+1 555 0100",
            "selected_package_code": "FREE_TRIAL",
        },
    )
    assert r.status_code == 422


def test_workspace_intake_consume_unknown_token(client):
    r = client.post(
        "/api/v1/public/workspace-intake/consume",
        json={"intake_token": "not-a-real-token-but-long-enough-12345"},
    )
    assert r.status_code == 400


def test_workspace_intake_requires_company_name(client):
    base = {
        "first_name": "Ada",
        "last_name": "Lovelace",
        "email": "ada@example.com",
        "confirm_email": "ada@example.com",
        "phone_number": "+1 555 0100",
        "selected_package_code": "FREE_TRIAL",
    }
    assert client.post("/api/v1/public/workspace-intake", json=base).status_code == 422
    assert client.post("/api/v1/public/workspace-intake", json={**base, "company_name": "   "}).status_code == 422
