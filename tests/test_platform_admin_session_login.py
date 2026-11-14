"""Platform admin sign-in (password, then emailed code, then httpOnly cookie) and the /platform/tenants session gate."""

from __future__ import annotations

from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.models.platform_admin import PlatformAdmin
from app.services.platform_admin_session import COOKIE_NAME
from tests.support.platform_admin_helpers import (  # noqa: F401
    PASSWORD,
    admin_env,
    client,
    drop_admin,
    make_admin,
    platform_admin_tables,
    sign_in,
)


async def test_full_sign_in_sets_secure_cookie_and_last_login(admin_env):
    email = await make_admin()
    try:
        async with client() as ac:
            r = await sign_in(ac, email.upper(), admin_env)
            assert r.status_code == 200, r.text
            assert r.json()["email"] == email
            sc = r.headers["set-cookie"].lower()
            assert COOKIE_NAME in sc and "httponly" in sc and "secure" in sc and "samesite=strict" in sc
            assert "max-age=28800" in sc
            assert (await ac.get("/api/v1/platform/auth/me")).status_code == 200
            assert (await ac.get("/api/v1/platform/tenants")).status_code == 200
        async with AsyncSessionLocal() as db:
            row = await db.scalar(select(PlatformAdmin).where(PlatformAdmin.email == email))
            assert row.last_login_at is not None
    finally:
        await drop_admin(email)


async def test_wrong_password_and_unknown_email_get_same_generic_error_and_no_code(admin_env):
    email = await make_admin()
    try:
        async with client() as ac:
            bad_pw = await ac.post("/api/v1/platform/auth/login", json={"email": email, "password": "nope-nope-nope"})
            bad_email = await ac.post(
                "/api/v1/platform/auth/login", json={"email": "nobody@example.test", "password": PASSWORD}
            )
        assert bad_pw.status_code == bad_email.status_code == 401
        assert bad_pw.json() == bad_email.json() == {"detail": "Invalid email or password"}
        assert "set-cookie" not in bad_pw.headers
        assert admin_env == []
    finally:
        await drop_admin(email)


async def test_inactive_admin_gets_same_error_and_no_code(admin_env):
    email = await make_admin(active=False)
    try:
        async with client() as ac:
            r = await ac.post("/api/v1/platform/auth/login", json={"email": email, "password": PASSWORD})
        assert r.status_code == 401
        assert r.json() == {"detail": "Invalid email or password"}
        assert "set-cookie" not in r.headers and admin_env == []
    finally:
        await drop_admin(email)


async def test_tenants_401_without_cookie_200_with_cookie(admin_env):
    email = await make_admin()
    try:
        async with client() as ac:
            assert (await ac.get("/api/v1/platform/tenants")).status_code == 401
            await sign_in(ac, email, admin_env)
            r = await ac.get("/api/v1/platform/tenants")
            assert r.status_code == 200, r.text
            if r.json():
                assert "owner_email" in r.json()[0]
    finally:
        await drop_admin(email)


async def test_logout_clears_cookie_and_session_stops_working(admin_env):
    email = await make_admin()
    try:
        async with client() as ac:
            await sign_in(ac, email, admin_env)
            out = await ac.post("/api/v1/platform/auth/logout")
            assert out.status_code == 200
            sc = out.headers["set-cookie"].lower()
            assert COOKIE_NAME in sc and ("max-age=0" in sc or "expires=" in sc)
            assert (await ac.get("/api/v1/platform/auth/me")).status_code == 401
            assert (await ac.get("/api/v1/platform/tenants")).status_code == 401
    finally:
        await drop_admin(email)


async def test_cookie_stops_working_when_admin_deactivated(admin_env):
    email = await make_admin()
    try:
        async with client() as ac:
            await sign_in(ac, email, admin_env)
            async with AsyncSessionLocal() as db:
                row = await db.scalar(select(PlatformAdmin).where(PlatformAdmin.email == email))
                row.is_active = False
                await db.commit()
            assert (await ac.get("/api/v1/platform/tenants")).status_code == 401
    finally:
        await drop_admin(email)
