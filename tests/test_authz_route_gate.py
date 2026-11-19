"""One Casbin gate on every bound route (rows 19 and 20): attachment, parity with today's contracts, behavior."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from fastapi.routing import APIRoute
from starlette.requests import Request

import app.main  # noqa: F401  (registers every router and attaches the gate)
from app.authz.catalog import CAPABILITIES
from app.authz.decision import DecisionCode, decide
from app.authz.enforce import reset_pilot_policy_cache
from app.authz.prospective import load_enforced_policy, load_prospective_policy
from app.authz.registry import ADMIN_ROLES
from app.authz.route_gate import GATE_NAME, attach_route_gate, route_capability_gate
from app.authz.routes import ROUTE_BINDINGS
from app.core.config import settings
from app.main import app as fastapi_app

ROLES = ("OWNER", "ADMIN", "TENANT_ADMIN", "TENANT_OWNER", "OPERATIONAL_FULL_ACCESS", "TENANT_MEMBER")


def _allowed(enforcer, role: str, resource: str, action: str) -> bool:
    return decide(enforcer, role=role, domain="17", resource=resource, action=action).code is DecisionCode.ALLOW


def test_every_bound_route_has_the_gate_and_attaching_twice_adds_nothing():
    bound = {path for (_m, path), b in ROUTE_BINDINGS.items() if b.pair is not None}
    routes = [r for r in fastapi_app.routes if isinstance(r, APIRoute) and r.path in bound]
    assert routes, "no bound routes registered"
    for r in routes:
        assert sum(1 for d in r.dependant.dependencies if getattr(d.call, "__name__", "") == GATE_NAME) == 1, r.path
    assert attach_route_gate(fastapi_app) == 0


def test_enforced_defaults_match_todays_contract_for_admin_capabilities():
    enforced = load_enforced_policy().enforcer
    checked = 0
    for spec in CAPABILITIES.values():
        if spec.current_contract not in ("admin", "full_access_same_as_admin"):
            continue
        for role in ROLES:
            assert _allowed(enforced, role, spec.resource, spec.action) == (role in ADMIN_ROLES), (spec.pair, role)
            checked += 1
    assert checked > 100


def test_enforced_defaults_equal_prospective_everywhere_else():
    enforced = load_enforced_policy().enforcer
    prospective = load_prospective_policy().enforcer
    for spec in CAPABILITIES.values():
        if spec.current_contract in ("admin", "full_access_same_as_admin") or spec.enforcement_approval == "owner_required":
            continue
        for role in ROLES:
            assert _allowed(enforced, role, spec.resource, spec.action) == _allowed(
                prospective, role, spec.resource, spec.action
            ), (spec.pair, role)


def _request(method: str, path: str) -> Request:
    return Request({"type": "http", "method": method, "route": SimpleNamespace(path=path), "state": {"tenant_id": 17}, "headers": []})


def _run_gate(monkeypatch, role: str, method: str, path: str):
    async def _user(*_a, **_k):
        return SimpleNamespace(
            role=role, tenant=SimpleNamespace(id=17, tenant_auth_mode="platform"), tenant_user=None, tenant_id=17
        )

    async def _no_stored(*_a, **_k):
        return None

    monkeypatch.setattr("app.authz.route_gate.get_current_user", _user)
    monkeypatch.setattr("app.authz.access_policies.enforcement.stored_policy_decision", _no_stored)
    reset_pilot_policy_cache()
    req = _request(method, path)
    req.state.tenant_id = 17
    return asyncio.run(route_capability_gate(req, db=None))


def test_gate_is_a_no_op_while_the_switch_is_off(monkeypatch):
    monkeypatch.setattr(settings, "casbin_enforcement", False)
    assert _run_gate(monkeypatch, "TENANT_MEMBER", "GET", "/api/v1/fuel/providers") is None


def test_gate_switch_on_admin_allowed_member_denied_on_an_admin_route(monkeypatch):
    monkeypatch.setattr(settings, "casbin_enforcement", True)
    assert _run_gate(monkeypatch, "TENANT_ADMIN", "GET", "/api/v1/fuel/providers") is None
    with pytest.raises(HTTPException) as exc:
        _run_gate(monkeypatch, "TENANT_MEMBER", "GET", "/api/v1/fuel/providers")
    assert exc.value.status_code == 403 and exc.value.detail["code"] == "AUTHZ_FORBIDDEN"


def test_gate_ignores_unbound_routes(monkeypatch):
    monkeypatch.setattr(settings, "casbin_enforcement", True)
    assert _run_gate(monkeypatch, "TENANT_MEMBER", "GET", "/api/v1/healthz") is None
