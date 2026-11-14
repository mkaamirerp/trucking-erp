"""The X-Platform-Admin-Key path is gone: every /api/v1/platform control-plane route needs the admin session cookie."""

from __future__ import annotations

from app.core import config
from app.main import app

_AUTH_PREFIX = "/api/v1/platform/auth/"


def _control_plane_routes():
    for r in app.routes:
        path = getattr(r, "path", "")
        if path.startswith("/api/v1/platform/") and not path.startswith(_AUTH_PREFIX):
            for method in sorted(getattr(r, "methods", set()) - {"HEAD", "OPTIONS"}):
                yield method, path


def test_old_key_is_rejected_on_every_platform_route(client, monkeypatch):
    monkeypatch.setattr(config.settings, "platform_admin_api_key", "still-set-in-env")
    headers = {"X-Platform-Admin-Key": "still-set-in-env", "X-TruckERP-Platform-Admin-Key": "still-set-in-env"}
    routes = list(_control_plane_routes())
    assert len(routes) >= 15
    for method, path in routes:
        url = path.replace("{tenant_id}", "1")
        r = client.request(method, url, headers=headers, json={})
        assert r.status_code == 401, (method, path, r.status_code)


def test_no_credentials_is_401_not_503(client, monkeypatch):
    monkeypatch.setattr(config.settings, "platform_admin_api_key", None)
    r = client.get("/api/v1/platform/tenants")
    assert r.status_code == 401
    assert r.json().get("detail") == "Unauthorized"
