"""RBAC Step 4 — member policy backfill (disposable DB)."""

from __future__ import annotations

import pytest
from sqlalchemy import create_engine, text

from app.core.db_url import to_sync_pg_url
from tests.support.rbac_admin_api_world import (
    admin_headers,
    member_headers,
    rbac_api_seed,
    rbac_api_world,
)

BASE = "/api/v1/admin/rbac"

pytestmark = pytest.mark.usefixtures("rbac_api_seed")


@pytest.fixture(autouse=True)
def _release_pools():
    yield
    from tests.support.rbac_disposable import dispose_tenant_engine_cache

    dispose_tenant_engine_cache()


def _seed_policies(client, headers):
    r = client.post(f"{BASE}/seed", headers=headers)
    assert r.status_code == 200, r.text


def test_backfill_dry_run_writes_nothing(rbac_api_world):
    client = rbac_api_world["client"]
    h = admin_headers(rbac_api_world)
    _seed_policies(client, h)
    dry = client.post(f"{BASE}/backfill?dry_run=true", headers=h)
    assert dry.status_code == 200, dry.text
    body = dry.json()
    assert body["dry_run"] is True
    assert body["attached_count"] == 0
    assert len(body["plan"]) >= 3
    roles = {e["role"] for e in body["plan"]}
    assert "DISPATCHER" in roles or "TENANT_MEMBER" in roles
    mapping = {e["role"]: e["policy_name"] for e in body["plan"]}
    assert mapping.get("TENANT_ADMIN") == "Admin"
    assert mapping.get("TENANT_OWNER") == "Admin"
    assert mapping.get("DISPATCHER") == "Dispatcher"
    assert mapping.get("DRIVER") == "Read only"
    assert mapping.get("TENANT_MEMBER") == "Read only"
    engine = create_engine(to_sync_pg_url(rbac_api_world["ids"]["home_sync"]))
    with engine.connect() as conn:
        count = conn.execute(text("SELECT COUNT(*) FROM rbac_member_policies")).scalar()
    engine.dispose()
    assert int(count) == 0


def test_backfill_real_run_then_idempotent(rbac_api_world):
    client = rbac_api_world["client"]
    h = admin_headers(rbac_api_world)
    _seed_policies(client, h)
    run1 = client.post(f"{BASE}/backfill?dry_run=false", headers=h)
    assert run1.status_code == 200, run1.text
    assert run1.json()["attached_count"] == len(run1.json()["plan"])
    run2 = client.post(f"{BASE}/backfill?dry_run=false", headers=h)
    assert run2.status_code == 200
    assert run2.json()["plan"] == []
    assert run2.json()["attached_count"] == 0


def test_backfill_non_admin_forbidden(rbac_api_world):
    client = rbac_api_world["client"]
    h = admin_headers(rbac_api_world)
    _seed_policies(client, h)
    r = client.post(f"{BASE}/backfill", headers=member_headers(rbac_api_world))
    assert r.status_code == 403


def test_backfill_writes_audit(rbac_api_world):
    client = rbac_api_world["client"]
    h = admin_headers(rbac_api_world)
    _seed_policies(client, h)
    client.post(f"{BASE}/backfill?dry_run=false", headers=h)
    audit = client.get(f"{BASE}/audit?limit=20", headers=h)
    assert audit.status_code == 200
    actions = [row["action"] for row in audit.json()["items"]]
    assert "member_policies_backfilled" in actions
