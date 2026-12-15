"""Password-reset emails must use a server-built origin, never a caller URL."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import BackgroundTasks

from app.core.config import Settings
from app.routers.auth import ForgotPasswordRequest, _hash_reset_token, forgot_password
from app.services.password_reset_links import build_password_reset_link, password_reset_public_origin


def _cfg(**kwargs) -> Settings:
    base = dict(
        database_url="postgresql://u:p@h:5432/db",
        postgres_admin_url=None,
        jwt_secret="test-only-jwt-secret-not-for-production",
        base_domain="truckerp.me",
        environment="test",
    )
    base.update(kwargs)
    return Settings(**base)


def test_attacker_origin_is_not_used_by_builder():
    cfg = _cfg(environment="production", jwt_secret="a" * 32)
    link = build_password_reset_link(
        raw_token="tok123",
        tenant_slug=None,
        cfg=cfg,
    )
    assert link == "https://truckerp.me/reset-password?token=tok123"
    assert "evil" not in link


def test_production_workspace_link_uses_trusted_subdomain():
    cfg = _cfg(environment="production", jwt_secret="a" * 32)
    assert password_reset_public_origin(tenant_slug="demo", cfg=cfg) == "https://demo.truckerp.me"
    link = build_password_reset_link(raw_token="abc", tenant_slug="demo", cfg=cfg)
    assert link == "https://demo.truckerp.me/reset-password?token=abc"


def test_production_ignores_password_reset_public_origin_override():
    cfg = _cfg(
        environment="production",
        jwt_secret="a" * 32,
        password_reset_public_origin="https://evil.example",
    )
    assert password_reset_public_origin(tenant_slug=None, cfg=cfg) == "https://truckerp.me"
    assert password_reset_public_origin(tenant_slug="acme", cfg=cfg) == "https://acme.truckerp.me"


def test_test_env_override_is_deterministic():
    cfg = _cfg(environment="test", password_reset_public_origin="http://127.0.0.1:5173/ignored-path")
    assert password_reset_public_origin(tenant_slug="demo", cfg=cfg) == "http://127.0.0.1:5173"
    link = build_password_reset_link(raw_token="local-token", tenant_slug="demo", cfg=cfg)
    assert link == "http://127.0.0.1:5173/reset-password?token=local-token"


def test_unsafe_slug_does_not_change_apex_origin():
    cfg = _cfg(environment="production", jwt_secret="a" * 32)
    assert password_reset_public_origin(tenant_slug="evil.example", cfg=cfg) == "https://truckerp.me"
    assert password_reset_public_origin(tenant_slug="www", cfg=cfg) == "https://truckerp.me"


def test_forgot_password_schema_drops_caller_reset_base_url():
    payload = ForgotPasswordRequest.model_validate(
        {"email": "owner@example.com", "reset_base_url": "https://evil.example"}
    )
    dumped = payload.model_dump()
    assert dumped["email"] == "owner@example.com"
    assert "reset_base_url" not in dumped


@pytest.mark.asyncio
async def test_forgot_password_tenant_auth_token_stays_on_tenant_and_uses_workspace_origin():
    tenant_row = SimpleNamespace(id=7, tenant_auth_mode="tenant")
    tu = SimpleNamespace(
        id=101,
        tenant_id=7,
        email_norm="owner@example.com",
        password_reset_token_hash=None,
        password_reset_expires_at=None,
    )
    tdb = MagicMock()
    tdb.scalar = AsyncMock(return_value=tu)
    tdb.commit = AsyncMock()

    async def fake_open(_tid: int, **_kw):
        yield tdb

    db = MagicMock()
    db.scalar = AsyncMock(return_value=tenant_row)
    db.commit = AsyncMock()
    request = MagicMock()
    request.state = SimpleNamespace(tenant_id=7, tenant_slug="acme")
    captured: dict = {}
    raw = "tenant-auth-reset-token"

    async def fake_send(*, to, reset_link, expires_minutes=60):  # noqa: ARG001
        captured["to"] = to
        captured["reset_link"] = reset_link

    payload = ForgotPasswordRequest.model_validate(
        {"email": "owner@example.com", "reset_base_url": "https://evil.example"}
    )
    with (
        patch("app.routers.auth.open_tenant_session_by_id", fake_open),
        patch("app.routers.auth.send_password_reset_email", fake_send),
        patch("app.routers.auth.secrets.token_urlsafe", return_value=raw),
        patch("app.services.password_reset_links.settings", _cfg(environment="production", jwt_secret="a" * 32)),
        patch("app.routers.auth.settings") as auth_settings,
    ):
        auth_settings.secure_cookies = True
        bg = BackgroundTasks()
        await forgot_password(payload, request, bg, db)
        await bg()   # the send now runs after the response

    assert captured["reset_link"] == f"https://acme.truckerp.me/reset-password?token={raw}"
    assert captured["to"] == "owner@example.com"
    assert "evil.example" not in captured["reset_link"]
    assert tu.password_reset_token_hash == _hash_reset_token(raw)
    db.commit.assert_not_awaited()
    tdb.commit.assert_awaited()


async def _timed_forgot(user, email):
    """Run forgot_password with a send that takes 2 s. Returns (seconds the caller waited, send calls before the background run, after, message)."""
    import asyncio, time
    from app.utils import rate_limit as rl
    for lim in (rl.forgot_cooldown_per_account, rl.forgot_hourly_per_account, rl.forgot_flood_per_ip):
        lim._timestamps.clear()
    tdb = MagicMock(); tdb.scalar = AsyncMock(return_value=user); tdb.commit = AsyncMock()

    async def fake_open(_tid: int, **_kw):
        yield tdb

    db = MagicMock(); db.scalar = AsyncMock(return_value=SimpleNamespace(id=7, tenant_auth_mode="tenant")); db.commit = AsyncMock()
    request = MagicMock(); request.state = SimpleNamespace(tenant_id=7, tenant_slug="acme"); request.client = SimpleNamespace(host="198.51.100.4")
    calls: list = []

    async def slow_send(*, to, reset_link, expires_minutes=60):  # noqa: ARG001
        calls.append(to); await asyncio.sleep(2)

    with (patch("app.routers.auth.open_tenant_session_by_id", fake_open), patch("app.routers.auth.send_password_reset_email", slow_send),
          patch("app.services.password_reset_links.settings", _cfg(environment="production", jwt_secret="a" * 32)),
          patch("app.routers.auth.settings") as s):
        s.secure_cookies = True
        bg = BackgroundTasks()
        t0 = time.perf_counter()
        out = await forgot_password(ForgotPasswordRequest(email=email), request, bg, db)
        waited = time.perf_counter() - t0
        before = len(calls)
        await bg()
    return waited, before, len(calls), out["message"]


@pytest.mark.asyncio
async def test_forgot_password_replies_before_the_slow_email_is_sent_for_a_real_user():
    tu = SimpleNamespace(id=1, tenant_id=7, email_norm="owner@example.com", password_reset_token_hash=None, password_reset_expires_at=None)
    waited, before, after, msg = await _timed_forgot(tu, "owner@example.com")
    assert waited < 0.5, waited                   # the 2 s send did not delay the answer
    assert (before, after) == (0, 1)              # nothing sent during the request; sent exactly once afterwards


@pytest.mark.asyncio
async def test_forgot_password_unknown_email_same_message_and_no_send():
    tu = SimpleNamespace(id=1, tenant_id=7, email_norm="owner@example.com", password_reset_token_hash=None, password_reset_expires_at=None)
    _w, _b, _a, real_msg = await _timed_forgot(tu, "owner@example.com")
    waited, before, after, msg = await _timed_forgot(None, "ghost@example.com")
    assert waited < 0.5 and (before, after) == (0, 0)
    assert msg == real_msg                        # identical answer for real and unknown addresses
