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
from app.authz.routes import PUBLIC_ROUTES, ROUTE_BINDINGS, SELF_SERVICE_ROUTES
from app.core.config import settings
from app.main import app as fastapi_app

ROLES = ("OWNER", "ADMIN", "TENANT_ADMIN", "TENANT_OWNER", "OPERATIONAL_FULL_ACCESS", "TENANT_MEMBER")


def _allowed(enforcer, role: str, resource: str, action: str) -> bool:
    return decide(enforcer, role=role, domain="17", resource=resource, action=action).code is DecisionCode.ALLOW


def test_every_api_route_has_the_gate_and_attaching_twice_adds_nothing():
    routes = [r for r in fastapi_app.routes if isinstance(r, APIRoute)]
    assert routes, "no routes registered"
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


def _run_gate(monkeypatch, role: str, method: str, path: str, tenant=17):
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
    req.state.tenant_id = tenant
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


def _deny(monkeypatch, role, method, path, reason, tenant=17):
    monkeypatch.setattr(settings, "casbin_enforcement", True)
    with pytest.raises(HTTPException) as exc:
        _run_gate(monkeypatch, role, method, path, tenant=tenant)
    assert exc.value.status_code == 403, (method, path)
    assert exc.value.detail == {"code": "AUTHZ_FORBIDDEN", "reason": reason}, (method, path, exc.value.detail)


def test_unbound_route_is_denied_even_for_an_admin(monkeypatch):
    _deny(monkeypatch, "TENANT_ADMIN", "GET", "/api/v1/brokers", "route_not_bound")


def test_unbound_method_on_a_bound_path_is_denied(monkeypatch):
    # GET /api/v1/trucks/{truck_id} and PATCH are bound; DELETE is not registered or bound.
    assert ("GET", "/api/v1/trucks/{truck_id}") in ROUTE_BINDINGS
    assert ("DELETE", "/api/v1/trucks/{truck_id}") not in ROUTE_BINDINGS
    _deny(monkeypatch, "TENANT_ADMIN", "DELETE", "/api/v1/trucks/{truck_id}", "route_not_bound")
    # Exact method + path: a bound GET for the same path is allowed for the same user.
    monkeypatch.setattr(settings, "casbin_enforcement", True)
    assert _run_gate(monkeypatch, "TENANT_ADMIN", "GET", "/api/v1/trucks/{truck_id}") is None


def test_binding_with_no_capability_is_denied_unless_classified(monkeypatch):
    # DELETE /loads/{load_id} is kind domain_policy_unresolved (pair None, not public, not self-service): deny.
    assert ROUTE_BINDINGS[("DELETE", "/api/v1/loads/{load_id}")].pair is None
    _deny(monkeypatch, "TENANT_ADMIN", "DELETE", "/api/v1/loads/{load_id}", "route_not_bound")


def test_unresolved_tenant_is_denied_on_every_kind_of_protected_route(monkeypatch):
    for method, path in (
        ("GET", "/api/v1/fuel/providers"),  # bound
        ("GET", "/api/v1/brokers"),  # unbound
        ("GET", "/api/v1/me"),  # self-service
    ):
        _deny(monkeypatch, "TENANT_ADMIN", method, path, "tenant_unresolved", tenant=None)


def test_public_route_needs_no_tenant_and_no_user(monkeypatch):
    monkeypatch.setattr(settings, "casbin_enforcement", True)

    async def _boom(*_a, **_k):
        raise AssertionError("public route must not load a user")

    monkeypatch.setattr("app.authz.route_gate.get_current_user", _boom)
    for key in (("GET", "/healthz"), ("POST", "/api/v1/auth/login")):
        assert key in PUBLIC_ROUTES
        req = _request(*key)
        req.state.tenant_id = None
        assert asyncio.run(route_capability_gate(req, db=None)) is None


def test_self_service_route_needs_a_user_but_no_capability(monkeypatch):
    monkeypatch.setattr(settings, "casbin_enforcement", True)
    assert ("GET", "/api/v1/me") in SELF_SERVICE_ROUTES
    assert _run_gate(monkeypatch, "TENANT_MEMBER", "GET", "/api/v1/me") is None


def test_public_and_self_service_lists_are_exact_registered_routes_and_disjoint():
    registered = {(m, r.path) for r in fastapi_app.routes if isinstance(r, APIRoute) for m in r.methods}
    assert not (set(PUBLIC_ROUTES) & SELF_SERVICE_ROUTES)
    assert not (set(PUBLIC_ROUTES) - registered), sorted(set(PUBLIC_ROUTES) - registered)
    assert not (SELF_SERVICE_ROUTES - registered)
    assert all(PUBLIC_ROUTES.values()), "every public route needs a documented reason"
    # Anything in the catalog with a capability is never public.
    assert not [k for k in PUBLIC_ROUTES if k in ROUTE_BINDINGS and ROUTE_BINDINGS[k].pair is not None]
