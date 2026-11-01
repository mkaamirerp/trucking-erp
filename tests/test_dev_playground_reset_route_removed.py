"""HTTP bulk load/trip wipe must not be registered (container script only)."""

from __future__ import annotations

import os

os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("ALLOW_TENANT_RESOLUTION_SHORTCUTS", "true")
if not os.environ.get("DATABASE_URL"):
    os.environ["DATABASE_URL"] = "postgresql://test:test@db.example.invalid:5432/test"

from app.authz.routes import ROUTE_BINDINGS
from app.main import app
from app.routers import tenant_admin

_WIPE_PATH = "/api/v1/admin/dev-playground/reset-loads-and-trips"


def test_route_inventory_has_no_dev_playground_reset_binding() -> None:
    assert ("POST", _WIPE_PATH) not in ROUTE_BINDINGS
    router_paths = [getattr(route, "path", "") for route in tenant_admin.router.routes]
    assert _WIPE_PATH not in router_paths


def test_dev_playground_reset_not_on_fastapi_app() -> None:
    paths = [getattr(route, "path", "") for route in app.routes]
    assert _WIPE_PATH not in paths
