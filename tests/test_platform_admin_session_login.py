"""Platform admin email+password sign-in (httpOnly cookie) and the /platform/tenants session gate."""

from __future__ import annotations

import uuid

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete, select

from app.core import config
from app.core.database import AsyncSessionLocal
from app.main import app
from app.models.platform import PlatformUser
from app.models.platform_admin import PlatformAdmin
from app.services.platform_admin_session import COOKIE_NAME
from app.utils.password import hash_password
from app.utils.rate_limit import login_per_ip, login_per_tenant_email

PASSWORD = "correct-horse-battery-1"


@pytest.fixture(autouse=True)
def _fresh_limiters(monkeypatch):
    login_per_ip._timestamps.clear()
    login_per_tenant_email._timestamps.clear()
    monkeypatch.setattr(config.settings, "platform_admin_api_key", "legacy-key-for-test")
    yield
    login_per_ip._timestamps.clear()
    login_per_tenant_email._timestamps.clear()


async def _make_admin(*, active: bool = True) -> str:
    email = f"pa-{uuid.uuid4().hex[:10]}@example.test"
    uid = str(uuid.uuid4())
    async with AsyncSessionLocal() as db:
        db.add(PlatformUser(id=uid, email=email, is_email_verified=True, status="ACTIVE"))
        await db.flush()
        db.add(
            PlatformAdmin(
                platform_user_id=uid, email=email, password_hash=hash_password(PASSWORD), is_active=active
            )
        )
        await db.commit()
    return email


async def _drop_admin(email: str) -> None:
    async with AsyncSessionLocal() as db:
        await db.execute(delete(PlatformAdmin).where(PlatformAdmin.email == email))
        await db.execute(delete(PlatformUser).where(PlatformUser.email == email))
        await db.commit()


def _client() -> AsyncClient:
    return AsyncClient(transport=ASGITransport(app=app), base_url="https://testserver")


async def test_login_ok_sets_secure_cookie_and_last_login():
    email = await _make_admin()
    try:
        async with _client() as ac:
            r = await ac.post("/api/v1/platform/auth/login", json={"email": email.upper(), "password": PASSWORD})
            assert r.status_code == 200, r.text
            assert r.json()["email"] == email
            sc = r.headers["set-cookie"].lower()
            assert COOKIE_NAME in sc and "httponly" in sc and "secure" in sc and "samesite=strict" in sc
            assert "max-age=28800" in sc
            me = await ac.get("/api/v1/platform/auth/me")
            assert me.status_code == 200 and me.json()["email"] == email
        async with AsyncSessionLocal() as db:
            row = await db.scalar(select(PlatformAdmin).where(PlatformAdmin.email == email))
            assert row.last_login_at is not None
    finally:
        await _drop_admin(email)


async def test_wrong_password_and_unknown_email_get_same_generic_error():
    email = await _make_admin()
    try:
        async with _client() as ac:
            bad_pw = await ac.post("/api/v1/platform/auth/login", json={"email": email, "password": "nope-nope-nope"})
            bad_email = await ac.post(
                "/api/v1/platform/auth/login", json={"email": "nobody@example.test", "password": PASSWORD}
            )
        assert bad_pw.status_code == bad_email.status_code == 401
        assert bad_pw.json() == bad_email.json()
        assert "set-cookie" not in bad_pw.headers
    finally:
        await _drop_admin(email)


async def test_inactive_admin_rejected_with_same_error():
    email = await _make_admin(active=False)
    try:
        async with _client() as ac:
            r = await ac.post("/api/v1/platform/auth/login", json={"email": email, "password": PASSWORD})
        assert r.status_code == 401
        assert r.json() == {"detail": "Invalid email or password"}
        assert "set-cookie" not in r.headers
    finally:
        await _drop_admin(email)


async def test_tenants_401_without_cookie_and_200_with_cookie():
    email = await _make_admin()
    try:
        async with _client() as ac:
            assert (await ac.get("/api/v1/platform/tenants")).status_code == 401
            await ac.post("/api/v1/platform/auth/login", json={"email": email, "password": PASSWORD})
            r = await ac.get("/api/v1/platform/tenants")
            assert r.status_code == 200, r.text
            assert isinstance(r.json(), list)
            if r.json():
                assert "owner_email" in r.json()[0]
    finally:
        await _drop_admin(email)


async def test_legacy_key_still_works_on_tenants():
    async with _client() as ac:
        r = await ac.get("/api/v1/platform/tenants", headers={"X-Platform-Admin-Key": "legacy-key-for-test"})
    assert r.status_code == 200


async def test_logout_clears_cookie_and_session_stops_working():
    email = await _make_admin()
    try:
        async with _client() as ac:
            await ac.post("/api/v1/platform/auth/login", json={"email": email, "password": PASSWORD})
            out = await ac.post("/api/v1/platform/auth/logout")
            assert out.status_code == 200
            sc = out.headers["set-cookie"].lower()
            assert COOKIE_NAME in sc and ("max-age=0" in sc or "expires=" in sc)
            assert (await ac.get("/api/v1/platform/auth/me")).status_code == 401
            assert (await ac.get("/api/v1/platform/tenants")).status_code == 401
    finally:
        await _drop_admin(email)


async def test_cookie_stops_working_when_admin_deactivated():
    email = await _make_admin()
    try:
        async with _client() as ac:
            await ac.post("/api/v1/platform/auth/login", json={"email": email, "password": PASSWORD})
            async with AsyncSessionLocal() as db:
                row = await db.scalar(select(PlatformAdmin).where(PlatformAdmin.email == email))
                row.is_active = False
                await db.commit()
            assert (await ac.get("/api/v1/platform/tenants")).status_code == 401
    finally:
        await _drop_admin(email)
