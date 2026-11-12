"""Public workspace intake API: validation (no tenant DB)."""

from __future__ import annotations

from app.models.platform import SubscriptionStatus, TenantStatus
from app.services.workspace_intake import (
    aggregate_intake_owner_outcome,
    workspace_access_bucket,
)


def test_workspace_access_bucket_active_trial():
    assert workspace_access_bucket(tenant_status=TenantStatus.ACTIVE.value, subscription_status=SubscriptionStatus.TRIAL_ACTIVE.value) == "active"


def test_workspace_access_bucket_member_only_not_used_for_bucket():
    assert workspace_access_bucket(tenant_status=TenantStatus.SUSPENDED.value, subscription_status=SubscriptionStatus.ACTIVE.value) == "reactivate"


def test_aggregate_intake_owner_outcome():
    assert aggregate_intake_owner_outcome([]) == "none"
    assert aggregate_intake_owner_outcome(["reactivate"]) == "reactivate"
    assert aggregate_intake_owner_outcome(["reactivate", "active"]) == "active"


def test_workspace_intake_check_email_invalid(client):
    r = client.get("/api/v1/public/workspace-intake/check-email", params={"email": "not-an-email"})
    assert r.status_code == 400


def test_workspace_intake_rejects_unknown_package_code(client):
    r = client.post(
        "/api/v1/public/workspace-intake",
        json={
            "first_name": "Ada",
            "last_name": "Lovelace",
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
