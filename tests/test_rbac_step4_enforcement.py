"""RBAC Step 4 — stored policy enforcement on pilot gates (disposable DB)."""

from __future__ import annotations

import asyncio
import contextlib

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.authz.enforce import reset_pilot_policy_cache
from app.core.config import settings
from app.core.db_url import to_async_pg_url
from sqlalchemy import create_engine, text

from app.core.db_url import to_sync_pg_url
from tests.support.rbac_admin_api_world import (
    _headers,
    _token,
    admin_headers,
    dispatcher_headers,
    member_headers,
    owner_headers,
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

@contextlib.contextmanager
def _admin_api_setup():
    """The /admin/rbac/* routes have no capability binding yet, so the fail-closed gate denies them while the switch is
    on (row 19/20). Test SETUP goes through them with the switch off; the behaviour under test runs with it on."""
    prev = settings.casbin_enforcement
    settings.casbin_enforcement = False
    try:
        yield
    finally:
        settings.casbin_enforcement = prev


async def _seed_dispatch_numbering(db_url: str, tenant_id: int) -> None:
    engine = create_async_engine(to_async_pg_url(db_url))
    async with engine.begin() as conn:
        await conn.execute(
            text(
                "INSERT INTO tenant_dispatch_numbering "
                "(tenant_id, trip_number_prefix, prefix_locked_at, next_numeric) "
                "VALUES (:tid, 'R4', NOW(), 5000) ON CONFLICT (tenant_id) DO UPDATE "
                "SET trip_number_prefix=EXCLUDED.trip_number_prefix"
            ),
            {"tid": tenant_id},
        )
    await engine.dispose()


@pytest.fixture
def rbac_enforcement_on(rbac_api_world, monkeypatch: pytest.MonkeyPatch):
    asyncio.run(_seed_dispatch_numbering(rbac_api_world["ids"]["home_async"], rbac_api_world["ids"]["home_id"]))
    prev = settings.casbin_enforcement
    monkeypatch.setattr(settings, "casbin_enforcement", True)
    reset_pilot_policy_cache()
    client = rbac_api_world["client"]
    h = admin_headers(rbac_api_world)
    with _admin_api_setup():
        seed = client.post(f"{BASE}/seed", headers=h)
    assert seed.status_code == 200, seed.text
    yield rbac_api_world
    settings.casbin_enforcement = prev
    reset_pilot_policy_cache()


def _policy_id(client, headers, name: str) -> int:
    with _admin_api_setup():
        matrix = client.get(f"{BASE}/matrix", headers=headers).json()
    for p in matrix["policies"]:
        if p["name"] == name:
            return int(p["id"])
    raise AssertionError(f"policy {name} missing")


def _attach_policy(client, headers, member_source: str, member_id: int, policy_id: int) -> None:
    with _admin_api_setup():
        r = client.put(
            f"{BASE}/members/{member_source}/{member_id}/policies",
            headers=headers,
            json={"policy_ids": [policy_id]},
        )
    assert r.status_code == 200, r.text


def _create_trip(client, headers) -> int:
    r = client.post("/api/v1/trips", headers=headers, json={"load_ids": []})
    assert r.status_code == 201, r.text
    return int(r.json()["id"])


def test_flag_off_leaves_casbin_pilot_behavior(rbac_api_world, monkeypatch: pytest.MonkeyPatch):
    asyncio.run(_seed_dispatch_numbering(rbac_api_world["ids"]["home_async"], rbac_api_world["ids"]["home_id"]))
    monkeypatch.setattr(settings, "casbin_enforcement", True)
    reset_pilot_policy_cache()
    client = rbac_api_world["client"]
    ids = rbac_api_world["ids"]
    admin_h = admin_headers(rbac_api_world)
    trip_id = _create_trip(client, admin_h)
    member_h = member_headers(rbac_api_world)
    r = client.put(
        f"/api/v1/trips/{trip_id}/assignment",
        headers=member_h,
        json={"person_id": None, "truck_id": None, "trailer_id": None},
    )
    assert r.status_code == 403
    assert r.json()["detail"]["reason"] == "policy_deny"


def test_flag_on_dispatcher_assignment_allowed(rbac_enforcement_on):
    world = rbac_enforcement_on
    client = world["client"]
    h = admin_headers(world)
    disp_id = _policy_id(client, h, "Dispatcher")
    ids = world["ids"]
    _attach_policy(client, h, "tenant", ids["dispatcher_ptm_id"], disp_id)
    trip_id = _create_trip(client, h)
    r = client.put(
        f"/api/v1/trips/{trip_id}/assignment",
        headers=dispatcher_headers(world),
        json={"person_id": None, "truck_id": None, "trailer_id": None},
    )
    assert r.status_code == 200, r.text


def test_flag_on_read_only_forbidden(rbac_enforcement_on):
    world = rbac_enforcement_on
    client = world["client"]
    h = admin_headers(world)
    ro_id = _policy_id(client, h, "Read only")
    ids = world["ids"]
    _attach_policy(client, h, "tenant", ids["member_ptm_id"], ro_id)
    trip_id = _create_trip(client, h)
    r = client.put(
        f"/api/v1/trips/{trip_id}/assignment",
        headers=member_headers(world),
        json={"person_id": None, "truck_id": None, "trailer_id": None},
    )
    assert r.status_code == 403
    assert r.json()["detail"]["code"] == "AUTHZ_FORBIDDEN"


def test_flag_on_owner_bypass_without_policy(rbac_enforcement_on):
    world = rbac_enforcement_on
    client = world["client"]
    h = owner_headers(world)
    r = client.post("/api/v1/trips", headers=h, json={"load_ids": []})
    assert r.status_code == 201, r.text


def test_flag_on_limit_caps_assignment(rbac_enforcement_on):
    world = rbac_enforcement_on
    client = world["client"]
    h = admin_headers(world)
    disp_id = _policy_id(client, h, "Dispatcher")
    with _admin_api_setup():
        members = client.get(f"{BASE}/members", headers=h).json()
    disp_ptm = next(m for m in members if m["email"] == "rbac-api-dispatcher@example.test")
    mid = disp_ptm["member_id"]
    _attach_policy(client, h, "tenant", mid, disp_id)
    with _admin_api_setup():
        lim = client.put(
            f"{BASE}/members/tenant/{mid}/limits",
            headers=h,
            json={"limits": {"t_assign": "Off"}},
        )
    assert lim.status_code == 200, lim.text
    trip_id = _create_trip(client, h)
    r = client.put(
        f"/api/v1/trips/{trip_id}/assignment",
        headers=dispatcher_headers(world),
        json={"person_id": None, "truck_id": None, "trailer_id": None},
    )
    assert r.status_code == 403
    assert r.json()["detail"]["code"] == "AUTHZ_FORBIDDEN"


def test_flag_on_no_policy_falls_back_to_role_defaults(rbac_enforcement_on):
    world = rbac_enforcement_on
    client = world["client"]
    h = admin_headers(world)
    ids = world["ids"]
    engine = create_engine(to_sync_pg_url(ids["home_sync"]))
    with engine.begin() as conn:
        conn.execute(
            text(
                "DELETE FROM rbac_member_policies WHERE tenant_id = :tid AND member_source = 'tenant' "
                "AND member_id = :mid"
            ),
            {"tid": ids["home_id"], "mid": ids["member_ptm_id"]},
        )
    engine.dispose()
    trip_id = _create_trip(client, h)
    r = client.put(
        f"/api/v1/trips/{trip_id}/assignment",
        headers=member_headers(world),
        json={"person_id": None, "truck_id": None, "trailer_id": None},
    )
    assert r.status_code == 403
    detail = r.json()["detail"]
    # One switch (row 16): no stored policy attached -> the shipped role defaults decide; a read-only member is denied.
    assert detail["code"] == "AUTHZ_FORBIDDEN"
    assert detail["reason"] == "policy_deny"


def test_flag_on_rbac_not_installed_falls_back_to_role_defaults(rbac_api_world, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(settings, "casbin_enforcement", True)
    reset_pilot_policy_cache()
    ids = rbac_api_world["ids"]
    asyncio.run(_seed_dispatch_numbering(ids["norbac_async"], ids["norbac_id"]))
    client = rbac_api_world["client"]
    nh = _headers(
        _token(ids["member_norbac_id"], ids["norbac_id"], slug=rbac_api_world["norbac_slug"], roles=["TENANT_MEMBER"]),
        rbac_api_world["norbac_slug"],
    )
    r = client.post("/api/v1/trips", headers=nh, json={"load_ids": []})
    assert r.status_code == 403
    detail = r.json()["detail"]
    assert isinstance(detail, dict)
    # Access Policies not installed in this company -> role defaults decide (read-only member denied), no 503.
    assert detail["code"] == "AUTHZ_FORBIDDEN"


def test_flag_on_cross_tenant_forbidden(rbac_enforcement_on):
    world = rbac_enforcement_on
    client = world["client"]
    ids = world["ids"]
    admin_h = admin_headers(world)
    trip_id = _create_trip(client, admin_h)
    wrong = _headers(
        _token(ids["admin_id"], ids["home_id"], slug=world["other_slug"], roles=["TENANT_ADMIN"]),
        world["other_slug"],
    )
    r = client.put(
        f"/api/v1/trips/{trip_id}/assignment",
        headers=wrong,
        json={"person_id": None, "truck_id": None, "trailer_id": None},
    )
    assert r.status_code in (403, 404)
    if r.status_code == 403:
        detail = r.json().get("detail")
        if isinstance(detail, dict):
            assert detail["code"] == "AUTHZ_FORBIDDEN"
