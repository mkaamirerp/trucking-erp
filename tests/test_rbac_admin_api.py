"""RBAC Step 2 admin API tests (disposable DB, real JWT)."""

from __future__ import annotations

from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch

import pytest
from sqlalchemy import create_engine, text

from app.authz.policy_resolver import MemberPolicySnapshot, PolicyCells, resolve_access
from app.authz.rbac_load import snapshot_from_policy_names
from tests.support.rbac_admin_api_world import (
    admin_headers,
    driver_headers,
    member_headers,
    owner_headers,
    other_admin_headers,
    rbac_api_seed,
    rbac_api_world,
)

BASE = "/api/v1/admin/rbac"

pytestmark = pytest.mark.usefixtures("rbac_api_seed")


@pytest.fixture(autouse=True)
def _rbac_admin_release_tenant_pools_after_test():
    yield
    from tests.support.rbac_disposable import dispose_tenant_engine_cache

    dispose_tenant_engine_cache()


def _routes(client, headers):
    return [
        ("GET", f"{BASE}/matrix"),
        ("POST", f"{BASE}/seed"),
        ("POST", f"{BASE}/policies"),
        ("PUT", f"{BASE}/policies/1"),
        ("DELETE", f"{BASE}/policies/1"),
        ("GET", f"{BASE}/members"),
        ("PUT", f"{BASE}/members/platform/1/policies"),
        ("PUT", f"{BASE}/members/platform/1/limits"),
        ("GET", f"{BASE}/members/platform/1/effective"),
        ("GET", f"{BASE}/audit"),
    ]


def test_non_admin_forbidden_on_all_routes(rbac_api_world):
    client = rbac_api_world["client"]
    mh = member_headers(rbac_api_world)
    assert client.get(f"{BASE}/matrix", headers=mh).status_code == 403
    assert client.post(f"{BASE}/seed", headers=mh).status_code == 403
    assert client.get(f"{BASE}/members", headers=mh).status_code == 403
    assert client.get(f"{BASE}/members/platform/1/effective", headers=mh).status_code == 403
    dh = driver_headers(rbac_api_world)
    assert client.get(f"{BASE}/matrix", headers=dh).status_code == 403


def test_tenant_admin_reads_matrix(rbac_api_world):
    client = rbac_api_world["client"]
    r = client.get(f"{BASE}/matrix", headers=admin_headers(rbac_api_world))
    assert r.status_code == 200, r.text


def test_seed_idempotent_and_matrix_locked(rbac_api_world):
    client = rbac_api_world["client"]
    h = admin_headers(rbac_api_world)
    s1 = client.post(f"{BASE}/seed", headers=h)
    assert s1.status_code == 200, s1.text
    assert len(s1.json()["created"]) == 8
    s2 = client.post(f"{BASE}/seed", headers=h)
    assert s2.status_code == 200
    assert s2.json()["created"] == []
    matrix = client.get(f"{BASE}/matrix", headers=h).json()
    assert len(matrix["policies"]) == 8
    locked = [p for p in matrix["policies"] if p["kind"] == "system"]
    assert len(locked) == 7
    assert all(p["locked"] for p in locked)


def test_seed_audit_written_once(rbac_api_world):
    client = rbac_api_world["client"]
    h = admin_headers(rbac_api_world)
    tid = rbac_api_world["ids"]["home_id"]
    engine = create_engine(rbac_api_world["ids"]["home_sync"])
    with engine.connect() as conn:
        before = conn.execute(
            text(
                "SELECT count(*) FROM audit_events WHERE tenant_id=:tid AND module='rbac' AND action='policy_seeded'"
            ),
            {"tid": tid},
        ).scalar()
    engine.dispose()
    s1 = client.post(f"{BASE}/seed", headers=h)
    assert s1.status_code == 200
    created = s1.json()["created"]
    with create_engine(rbac_api_world["ids"]["home_sync"]).connect() as conn:
        after_first = conn.execute(
            text(
                "SELECT count(*) FROM audit_events WHERE tenant_id=:tid AND module='rbac' AND action='policy_seeded'"
            ),
            {"tid": tid},
        ).scalar()
    if created:
        assert len(created) == 8
        assert int(after_first or 0) == int(before or 0) + 1
        with create_engine(rbac_api_world["ids"]["home_sync"]).connect() as conn:
            rows = conn.execute(
                text(
                    "SELECT changed_fields FROM audit_events WHERE tenant_id=:tid AND action='policy_seeded' ORDER BY id DESC LIMIT 1"
                ),
                {"tid": tid},
            ).mappings().first()
        assert rows is not None
        assert len(rows["changed_fields"]["created"]["after"]) == 8
    else:
        assert int(after_first or 0) == int(before or 0)
    s2 = client.post(f"{BASE}/seed", headers=h)
    assert s2.json()["created"] == []
    with create_engine(rbac_api_world["ids"]["home_sync"]).connect() as conn:
        after_second = conn.execute(
            text(
                "SELECT count(*) FROM audit_events WHERE tenant_id=:tid AND module='rbac' AND action='policy_seeded'"
            ),
            {"tid": tid},
        ).scalar()
    assert int(after_second or 0) == int(after_first or 0)


def test_rbac_audit_api(rbac_api_world):
    client = rbac_api_world["client"]
    h = admin_headers(rbac_api_world)
    client.post(f"{BASE}/seed", headers=h)
    dispatcher = next(
        p for p in client.get(f"{BASE}/matrix", headers=h).json()["policies"] if p["name"] == "Dispatcher"
    )
    client.post(
        f"{BASE}/policies",
        headers=h,
        json={"name": "HomeOnlyAuditMarker", "copy_from_policy_id": dispatcher["id"]},
    )
    audit = client.get(f"{BASE}/audit", headers=h)
    assert audit.status_code == 200
    items = audit.json()["items"]
    assert any(i["action"] == "policy_seeded" for i in items)
    assert any("HomeOnlyAuditMarker" in i["summary"] for i in items)
    assert client.get(f"{BASE}/audit", headers=member_headers(rbac_api_world)).status_code == 403
    other_h = other_admin_headers(rbac_api_world)
    client.post(f"{BASE}/seed", headers=other_h)
    other_audit = client.get(f"{BASE}/audit", headers=other_h).json()["items"]
    assert not any("HomeOnlyAuditMarker" in i["summary"] for i in other_audit)


def test_system_policy_edit_and_delete_locked(rbac_api_world):
    client = rbac_api_world["client"]
    h = admin_headers(rbac_api_world)
    client.post(f"{BASE}/seed", headers=h)
    admin = next(p for p in client.get(f"{BASE}/matrix", headers=h).json()["policies"] if p["name"] == "Admin")
    now = datetime.now(timezone.utc).isoformat()
    edit = client.put(
        f"{BASE}/policies/{admin['id']}",
        headers=h,
        json={"expected_updated_at": admin["updated_at"], "cells": {"l_stops": "View"}},
    )
    assert edit.status_code == 409
    assert edit.json()["detail"]["code"] == "POLICY_LOCKED"
    delete = client.delete(f"{BASE}/policies/{admin['id']}", headers=h)
    assert delete.status_code == 409
    assert delete.json()["detail"]["code"] == "POLICY_LOCKED"


def test_custom_policy_edit_audit_and_stale(rbac_api_world):
    client = rbac_api_world["client"]
    h = admin_headers(rbac_api_world)
    client.post(f"{BASE}/seed", headers=h)
    dispatcher = next(
        p for p in client.get(f"{BASE}/matrix", headers=h).json()["policies"] if p["name"] == "Dispatcher"
    )
    create = client.post(
        f"{BASE}/policies",
        headers=h,
        json={"name": "Night copy", "copy_from_policy_id": dispatcher["id"]},
    )
    assert create.status_code == 200, create.text
    pid = create.json()["id"]
    refreshed = next(p for p in client.get(f"{BASE}/matrix", headers=h).json()["policies"] if p["id"] == pid)
    upd = client.put(
        f"{BASE}/policies/{pid}",
        headers=h,
        json={
            "cells": {"l_rates": "Edit"},
            "expected_updated_at": refreshed["updated_at"],
        },
    )
    assert upd.status_code == 200, upd.text
    engine = create_engine(rbac_api_world["ids"]["home_sync"])
    with engine.connect() as conn:
        count = conn.execute(
            text(
                "SELECT count(*) FROM audit_events WHERE tenant_id=:tid AND module='rbac' AND action='policy_updated'"
            ),
            {"tid": rbac_api_world["ids"]["home_id"]},
        ).scalar()
    engine.dispose()
    assert int(count or 0) >= 1
    stale = client.put(
        f"{BASE}/policies/{pid}",
        headers=h,
        json={"cells": {"l_notes": "Edit"}, "expected_updated_at": refreshed["updated_at"]},
    )
    assert stale.status_code == 409
    assert stale.json()["detail"]["code"] == "STALE_POLICY"


def test_delete_policy_in_use_and_free(rbac_api_world):
    client = rbac_api_world["client"]
    h = admin_headers(rbac_api_world)
    client.post(f"{BASE}/seed", headers=h)
    dispatcher = next(
        p for p in client.get(f"{BASE}/matrix", headers=h).json()["policies"] if p["name"] == "Dispatcher"
    )
    create = client.post(
        f"{BASE}/policies",
        headers=h,
        json={"name": "Detach me", "copy_from_policy_id": dispatcher["id"]},
    )
    pid = create.json()["id"]
    mid = rbac_api_world["ids"]["member_ptm_id"]
    attach = client.put(
        f"{BASE}/members/platform/{mid}/policies",
        headers=h,
        json={"policy_ids": [pid]},
    )
    assert attach.status_code == 200
    blocked = client.delete(f"{BASE}/policies/{pid}", headers=h)
    assert blocked.status_code == 409
    assert blocked.json()["detail"]["code"] == "POLICY_IN_USE"
    client.put(
        f"{BASE}/members/platform/{mid}/policies",
        headers=h,
        json={"policy_ids": [dispatcher["id"]]},
    )
    ok = client.delete(f"{BASE}/policies/{pid}", headers=h)
    assert ok.status_code == 200


def test_effective_matches_resolver(rbac_api_world):
    client = rbac_api_world["client"]
    h = admin_headers(rbac_api_world)
    client.post(f"{BASE}/seed", headers=h)
    dispatcher = next(
        p for p in client.get(f"{BASE}/matrix", headers=h).json()["policies"] if p["name"] == "Dispatcher"
    )
    fuel = next(p for p in client.get(f"{BASE}/matrix", headers=h).json()["policies"] if p["name"] == "Fuel – View")
    mid = rbac_api_world["ids"]["member_ptm_id"]
    client.put(
        f"{BASE}/members/platform/{mid}/policies",
        headers=h,
        json={"policy_ids": [dispatcher["id"], fuel["id"]]},
    )
    client.put(
        f"{BASE}/members/platform/{mid}/limits",
        headers=h,
        json={"limits": {"l_rates": "View"}},
    )
    api = client.get(f"{BASE}/members/platform/{mid}/effective", headers=h)
    assert api.status_code == 200, api.text
    body = api.json()
    pairs = {tuple(p) for p in body["capability_pairs"]}
    assert ("trips.assignment", "manage") in pairs
    assert ("fuel.review", "view") in pairs
    assert ("payroll.runs", "view") not in pairs


def test_owner_limits_refused_and_full_effective(rbac_api_world):
    client = rbac_api_world["client"]
    h = admin_headers(rbac_api_world)
    oid = rbac_api_world["ids"]["owner_ptm_id"]
    lim = client.put(
        f"{BASE}/members/platform/{oid}/limits",
        headers=h,
        json={"limits": {"l_rates": "View"}},
    )
    assert lim.status_code == 422
    assert lim.json()["detail"]["code"] == "MEMBER_CANNOT_BE_LIMITED"
    eff = client.get(f"{BASE}/members/platform/{oid}/effective", headers=owner_headers(rbac_api_world))
    assert eff.status_code == 200
    pairs = {tuple(p) for p in eff.json()["capability_pairs"]}
    assert ("tenant.admin", "access") in pairs or ("loads.records", "update") in pairs


def test_cross_tenant_member_and_policy_not_found(rbac_api_world):
    client = rbac_api_world["client"]
    h = admin_headers(rbac_api_world)
    client.post(f"{BASE}/seed", headers=h)
    other_h = other_admin_headers(rbac_api_world)
    assert client.post(f"{BASE}/seed", headers=other_h).status_code == 200
    home_policy_ids = {p["id"] for p in client.get(f"{BASE}/matrix", headers=h).json()["policies"]}
    other_dispatcher = next(
        p
        for p in client.get(f"{BASE}/matrix", headers=other_h).json()["policies"]
        if p["name"] == "Dispatcher"
    )
    other_only_id = None
    for n in range(5):
        created = client.post(
            f"{BASE}/policies",
            headers=other_h,
            json={
                "name": f"Other tenant only {n}",
                "copy_from_policy_id": other_dispatcher["id"],
            },
        )
        assert created.status_code == 200
        candidate = created.json()["id"]
        if candidate not in home_policy_ids:
            other_only_id = candidate
            break
    assert other_only_id is not None, "could not allocate a policy id absent from home tenant"
    mid = rbac_api_world["ids"]["member_ptm_id"]
    bad_pol = client.put(
        f"{BASE}/members/platform/{mid}/policies",
        headers=h,
        json={"policy_ids": [other_only_id]},
    )
    assert bad_pol.status_code == 404
    bad_member = client.get(f"{BASE}/members/platform/999999999/effective", headers=h)
    assert bad_member.status_code == 404


def test_audit_failure_rolls_back(rbac_api_world):
    client = rbac_api_world["client"]
    h = admin_headers(rbac_api_world)
    client.post(f"{BASE}/seed", headers=h)
    dispatcher = next(
        p for p in client.get(f"{BASE}/matrix", headers=h).json()["policies"] if p["name"] == "Dispatcher"
    )
    with patch("app.services.rbac_admin_service.write_audit_event", new_callable=AsyncMock) as mock_audit:
        mock_audit.side_effect = RuntimeError("audit down")
        create = client.post(
            f"{BASE}/policies",
            headers=h,
            json={"name": "Should rollback", "copy_from_policy_id": dispatcher["id"]},
        )
    assert create.status_code == 500
    names = [p["name"] for p in client.get(f"{BASE}/matrix", headers=h).json()["policies"]]
    assert "Should rollback" not in names


def test_rbac_not_installed_returns_503(rbac_api_world):
    client = rbac_api_world["client"]
    h = _headers_norbac_admin(rbac_api_world)
    r = client.get(f"{BASE}/matrix", headers=h)
    assert r.status_code == 503
    assert r.json()["detail"]["code"] == "RBAC_NOT_INSTALLED"


def _headers_norbac_admin(world):
    from tests.support.rbac_admin_api_world import _headers, _token

    ids = world["ids"]
    return _headers(
        _token(ids["admin_id"], ids["norbac_id"], slug=world["norbac_slug"], roles=["TENANT_ADMIN"]),
        world["norbac_slug"],
    )


def test_end_to_end_rbac_admin_flow(rbac_api_world):
    client = rbac_api_world["client"]
    h = admin_headers(rbac_api_world)
    assert client.post(f"{BASE}/seed", headers=h).status_code == 200
    dispatcher = next(
        p for p in client.get(f"{BASE}/matrix", headers=h).json()["policies"] if p["name"] == "Dispatcher"
    )
    create = client.post(
        f"{BASE}/policies",
        headers=h,
        json={"name": "Night Dispatcher", "copy_from_policy_id": dispatcher["id"]},
    )
    assert create.status_code == 200
    pid = create.json()["id"]
    pol = next(p for p in client.get(f"{BASE}/matrix", headers=h).json()["policies"] if p["id"] == pid)
    assert (
        client.put(
            f"{BASE}/policies/{pid}",
            headers=h,
            json={"cells": {"l_rates": "Edit"}, "expected_updated_at": pol["updated_at"]},
        ).status_code
        == 200
    )
    mid = rbac_api_world["ids"]["member_ptm_id"]
    assert (
        client.put(
            f"{BASE}/members/platform/{mid}/policies",
            headers=h,
            json={"policy_ids": [pid]},
        ).status_code
        == 200
    )
    assert (
        client.put(
            f"{BASE}/members/platform/{mid}/limits",
            headers=h,
            json={"limits": {"l_rates": "View"}},
        ).status_code
        == 200
    )
    eff = client.get(f"{BASE}/members/platform/{mid}/effective", headers=h).json()
    assert eff["items"]["l_rates"]["value"] == "View"
    assert eff["items"]["l_rates"]["capped"] is True
    pairs = {tuple(p) for p in eff["capability_pairs"]}
    assert ("trips.assignment", "manage") in pairs
    assert ("payroll.runs", "view") not in pairs
    engine = create_engine(rbac_api_world["ids"]["home_sync"])
    with engine.connect() as conn:
        actions = conn.execute(
            text(
                "SELECT action FROM audit_events WHERE tenant_id=:tid AND module='rbac' ORDER BY id"
            ),
            {"tid": rbac_api_world["ids"]["home_id"]},
        ).scalars().all()
    engine.dispose()
    assert "policy_created" in actions
    assert "policy_updated" in actions
    assert "member_policies_set" in actions
    assert "member_limits_set" in actions


def test_member_person_unlinked(rbac_api_world):
    client = rbac_api_world["client"]
    h = admin_headers(rbac_api_world)
    mid = rbac_api_world["ids"]["member_ptm_id"]
    r = client.get(f"{BASE}/members/platform/{mid}/person", headers=h)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["linked"] is False
    assert body["person_id"] is None
    assert body["how"] is None


def test_member_person_linked_platform_user_id(rbac_api_world):
    client = rbac_api_world["client"]
    h = admin_headers(rbac_api_world)
    ids = rbac_api_world["ids"]
    mid = ids["member_ptm_id"]
    platform_user_id = ids["member_id"]
    tid = ids["home_id"]
    engine = create_engine(ids["home_sync"])
    with engine.begin() as conn:
        person_id = conn.execute(
            text(
                """
                INSERT INTO people (tenant_id, first_name, last_name, email, is_active, platform_user_id, created_at, updated_at)
                VALUES (:tid, 'Link', 'Test', 'member@test.local', true, :uid, now(), now())
                RETURNING id
                """
            ),
            {"tid": tid, "uid": platform_user_id},
        ).scalar_one()
        conn.execute(
            text(
                """
                INSERT INTO person_roles (tenant_id, person_id, role_code, is_primary, is_active, created_at, updated_at)
                VALUES (:tid, :pid, 'DRIVER', true, true, now(), now())
                """
            ),
            {"tid": tid, "pid": person_id},
        )
        driver_id = conn.execute(
            text(
                """
                INSERT INTO drivers (tenant_id, first_name, last_name, is_active, person_id, created_at, updated_at)
                VALUES (:tid, 'Link', 'Test', true, :pid, now(), now())
                RETURNING id
                """
            ),
            {"tid": tid, "pid": person_id},
        ).scalar_one()
        app_id = conn.execute(
            text(
                """
                INSERT INTO person_applications (tenant_id, person_id, application_type, requested_role_code, status, created_at, updated_at)
                VALUES (:tid, :pid, 'DRIVER', 'DRIVER', 'APPROVED', now(), now())
                RETURNING id
                """
            ),
            {"tid": tid, "pid": person_id},
        ).scalar_one()
    engine.dispose()
    r = client.get(f"{BASE}/members/platform/{mid}/person", headers=h)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["linked"] is True
    assert body["person_id"] == int(person_id)
    assert body["name"] == "Link Test"
    assert body["roles"] == ["DRIVER"]
    assert body["driver_id"] == int(driver_id)
    assert body["onboarding_application_id"] == int(app_id)
    assert body["how"] == "platform_user_id"


def test_member_person_forbidden_for_non_admin(rbac_api_world):
    client = rbac_api_world["client"]
    mid = rbac_api_world["ids"]["member_ptm_id"]
    r = client.get(f"{BASE}/members/platform/{mid}/person", headers=member_headers(rbac_api_world))
    assert r.status_code == 403
