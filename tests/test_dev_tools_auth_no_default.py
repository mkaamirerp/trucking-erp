"""Dev tools have no built-in password or secret: unset configuration means locked (owner 2026-12-09)."""
import pytest
from fastapi import HTTPException
from starlette.requests import Request

from app.tools import dev_tools_auth as auth


def _request(cookie: str) -> Request:
    return Request({"type": "http", "headers": [(b"cookie", f"{auth.COOKIE_NAME}={cookie}".encode())]})


@pytest.mark.parametrize("missing", ["TOOLS_DEV_PASSWORD", "TOOLS_DEV_SECRET"])
def test_locked_when_not_configured(monkeypatch, missing):
    monkeypatch.setenv("TOOLS_DEV_PASSWORD", "a-private-password")
    monkeypatch.setenv("TOOLS_DEV_SECRET", "a-private-secret")
    cookie = auth.make_cookie_value()
    monkeypatch.delenv(missing)
    assert auth.verify_tools_password("a-private-password") is False
    assert auth.verify_tools_password("") is False
    with pytest.raises(HTTPException):
        auth.require_tools_unlocked(_request(cookie))


def test_configured_password_unlocks(monkeypatch):
    monkeypatch.setenv("TOOLS_DEV_PASSWORD", "a-private-password")
    monkeypatch.setenv("TOOLS_DEV_SECRET", "a-private-secret")
    assert auth.verify_tools_password("a-private-password") is True
    assert auth.verify_tools_password("wrong") is False
    auth.require_tools_unlocked(_request(auth.make_cookie_value()))
