"""F16 HTTP guard contracts. No database or live provider operations."""
import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from starlette.requests import Request

from app.authz import route_gate as gate


class WorkspaceRestrictionTests(unittest.TestCase):
    def setUp(self):
        self.user = SimpleNamespace(tenant_id=17, role="TENANT_ADMIN")
        self.actor = AsyncMock(return_value=self.user)
        self.permission = AsyncMock()
        self.patches = [
            patch.object(gate, "get_current_user", self.actor),
            patch.object(gate, "authorize_capability", self.permission),
            patch.object(gate.settings, "casbin_enforcement", False),
        ]
        for p in self.patches:
            p.start()
            self.addCleanup(p.stop)

    def request(self, method="POST", path="/api/v1/loads", mode="read_only", tenant=17):
        state = {"tenant_id": tenant}
        if mode is not None:
            state["access_mode"] = mode
        return Request({"type": "http", "method": method, "path": path,
                        "route": SimpleNamespace(path=path), "state": state, "headers": []})

    def run_gate(self, **kw):
        return asyncio.run(gate.route_capability_gate(self.request(**kw), db=None))

    def denied(self, **kw):
        with self.assertRaises(HTTPException) as exc:
            self.run_gate(**kw)
        self.assertEqual(exc.exception.status_code, 403)
        return exc.exception

    def test_restriction_blocks_admin_with_either_switch_value(self):
        for enabled in (False, True):
            with self.subTest(enabled=enabled):
                gate.settings.casbin_enforcement = enabled
                self.assertEqual(self.denied().detail["code"], "WORKSPACE_RESTRICTED")
        self.permission.assert_not_awaited()

    def test_all_operational_write_methods_are_blocked(self):
        for method in ("POST", "PUT", "PATCH", "DELETE"):
            with self.subTest(method=method):
                self.denied(method=method)

    def test_get_classified_as_write_is_blocked(self):
        self.denied(method="GET", path="/api/v1/trucks/vin-lookup/{vin}")

    def test_unknown_get_and_post_routes_are_blocked(self):
        for method in ("GET", "POST"):
            with self.subTest(method=method):
                self.denied(method=method, path="/api/v1/new-business-route")

    def test_public_operational_route_has_no_blanket_exemption(self):
        self.denied(path="/api/v1/dev-lab/upload")

    def test_workspace_creation_is_not_recovery(self):
        self.denied(path="/api/v1/auth/workspaces")

    def test_history_requires_permission_even_with_global_switch_off(self):
        self.run_gate(method="GET", path="/api/v1/loads/{load_id}")
        self.permission.assert_awaited_once_with(self.user, 17, "loads.records", "view")

    def test_person_denial_is_preserved_with_either_switch_value(self):
        self.permission.side_effect = HTTPException(403, {"code": "AUTHZ_FORBIDDEN"})
        for enabled in (False, True):
            with self.subTest(enabled=enabled):
                gate.settings.casbin_enforcement = enabled
                self.assertEqual(self.denied(method="GET", path="/api/v1/loads").detail["code"],
                                 "AUTHZ_FORBIDDEN")

    def test_missing_tenant_is_denied_in_read_only_mode(self):
        self.denied(method="GET", path="/api/v1/loads", tenant=None)

    def test_unresolved_route_is_denied(self):
        req = self.request()
        req.scope.pop("route")
        with self.assertRaises(HTTPException):
            asyncio.run(gate.route_capability_gate(req, db=None))

    def test_me_requires_authenticated_user(self):
        self.actor.side_effect = HTTPException(401, "Invalid session")
        with self.assertRaises(HTTPException) as exc:
            self.run_gate(method="GET", path="/api/v1/me")
        self.assertEqual(exc.exception.status_code, 401)

    def test_me_rejects_cross_tenant_user(self):
        self.user.tenant_id = 18
        self.denied(method="GET", path="/api/v1/me")

    def test_all_historical_routes_reach_permission_check(self):
        from app.authz.workspace_restrictions import HISTORICAL_READ_ROUTES
        for method, path in HISTORICAL_READ_ROUTES:
            with self.subTest(path=path):
                self.permission.reset_mock()
                self.run_gate(method=method, path=path)
                self.permission.assert_awaited_once()

    def test_permission_service_failure_does_not_allow_history(self):
        self.permission.side_effect = HTTPException(403, {"code": "AUTHZ_UNAVAILABLE"})
        self.assertEqual(self.denied(method="GET", path="/api/v1/loads").detail["code"],
                         "AUTHZ_UNAVAILABLE")

    def test_logout_keeps_its_own_authentication_contract(self):
        self.run_gate(path="/api/v1/auth/logout")
        self.actor.assert_not_awaited()
        self.permission.assert_not_awaited()

    def test_full_mode_keeps_existing_switch_off_behavior(self):
        self.run_gate(mode="full")
        self.actor.assert_not_awaited()
        self.permission.assert_not_awaited()

    def test_absent_mode_keeps_existing_switch_off_behavior(self):
        self.run_gate(mode=None)
        self.actor.assert_not_awaited()
        self.permission.assert_not_awaited()

    def test_client_header_cannot_override_server_restriction(self):
        req = self.request()
        req.scope["headers"] = [(b"x-access-mode", b"full")]
        with self.assertRaises(HTTPException):
            asyncio.run(gate.route_capability_gate(req, db=None))

    def test_read_allowlist_requires_current_catalog_binding(self):
        with patch.dict(gate.ROUTE_BINDINGS, {("GET", "/api/v1/loads"): None}):
            self.denied(method="GET", path="/api/v1/loads")

    def test_http_guard_runs_before_handler_and_keeps_downstream_checks(self):
        app = FastAPI()
        called = []
        mode = ["read_only"]
        @app.middleware("http")
        async def context(request, call_next):
            request.state.access_mode = mode[0]
            request.state.tenant_id = 17
            return await call_next(request)
        @app.post("/api/v1/loads")
        async def write():
            called.append("write")
            return {"saved": True}
        @app.get("/api/v1/loads")
        async def read():
            called.append("read")
            raise HTTPException(403, "object scope denied")
        async def fake_db():
            yield None
        app.dependency_overrides[gate.get_db] = fake_db
        self.assertEqual(gate.attach_route_gate(app), 2)
        self.assertEqual(gate.attach_route_gate(app), 0)
        with TestClient(app) as client:
            self.assertEqual(client.post("/api/v1/loads").status_code, 403)
            self.assertEqual(called, [])
            self.assertEqual(client.get("/api/v1/loads").json()["detail"], "object scope denied")
            mode[0] = "full"
            self.assertEqual(client.post("/api/v1/loads").status_code, 200)
        self.assertEqual(called, ["read", "write"])


if __name__ == "__main__":
    unittest.main()
