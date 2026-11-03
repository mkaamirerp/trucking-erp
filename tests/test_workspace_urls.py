from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import patch

import pytest
from starlette.requests import Request

from app.core.config import Settings
from app.utils.workspace_urls import build_workspace_url


def _request(scheme: str = "https", hostname: str = "demo.truckerp.me") -> Request:
    scope = {
        "type": "http",
        "method": "POST",
        "path": "/api/v1/auth/login",
        "scheme": scheme,
        "server": (hostname, 443),
        "headers": [(b"host", hostname.encode())],
    }
    return Request(scope)


def test_workspace_url_ec2_matches_historical_output():
    cfg = Settings(
        database_url="postgresql://u:p@db.example.com:5432/app",
        jwt_secret="x" * 32,
        base_domain="truckerp.me",
        cookie_domain=".truckerp.me",
        public_app_port=None,
    )
    req = _request(scheme="https", hostname="demo.truckerp.me")
    with patch("app.utils.workspace_urls.settings", cfg):
        assert build_workspace_url(req, "demo", "/dashboard") == "https://demo.truckerp.me/dashboard"
        assert build_workspace_url(req, "demo", "company-setup") == "https://demo.truckerp.me/company-setup"


def test_workspace_url_localhost_with_public_app_port():
    cfg = Settings(
        database_url="postgresql://u:p@db.example.com:5432/app",
        jwt_secret="x" * 32,
        base_domain="localhost",
        public_app_port="5173",
    )
    req = _request(scheme="http", hostname="demo.localhost:5173")
    with patch("app.utils.workspace_urls.settings", cfg):
        assert build_workspace_url(req, "demo", "/dashboard") == "http://demo.localhost:5173/dashboard"
