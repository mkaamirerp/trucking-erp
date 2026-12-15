"""Shared helpers for platform admin sign-in tests (throwaway test database only)."""

from __future__ import annotations

import asyncio
import os
import uuid

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete, select, text
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from app.core import config
from app.core.database import AsyncSessionLocal
from app.main import app
from app.models.platform import PlatformUser
from app.models.platform_admin import (
    PlatformAdmin,
    PlatformAdminAuthEvent,
    PlatformAdminLoginFailStreak,
)
from app.services.login_failure_audit import email_fingerprint
from app.utils import rate_limit as rl
from app.utils.password import hash_password

PASSWORD = "correct-horse-battery-1"


async def _assert_tables() -> None:
    from app.core.db_url import to_async_pg_url

    engine = create_async_engine(to_async_pg_url(os.environ["DATABASE_URL"]), poolclass=NullPool)
    try:
        async with engine.connect() as conn:
            found = (await conn.execute(text("select to_regclass('public.platform_admin_login_challenges')"))).scalar()
    finally:
        await engine.dispose()
    assert found is not None, "0050 not applied: tools/seed_test_env.py runs alembic_platform upgrade head"


@pytest.fixture(scope="session")
def platform_admin_tables():
    """tools/run_tests.sh applies alembic_platform head (incl. 0050) to the throwaway DB; this only checks it."""
    asyncio.run(_assert_tables())


_LIMITERS = (
    rl.login_per_ip,
    rl.login_per_tenant_email,
    rl.login_step_up_issue_per_ip,
    rl.login_step_up_issue_per_tenant_email,
    rl.login_step_up_verify_per_ip,
    rl.login_step_up_verify_per_tenant_email,
)


@pytest_asyncio.fixture
async def admin_env(platform_admin_tables, monkeypatch):
    """Clean limiters, no Turnstile, and a captured outbox instead of real email. Yields the outbox: [(to, code)]."""
    for lim in _LIMITERS:
        lim._timestamps.clear()
    monkeypatch.setattr(config.settings, "turnstile_secret_key", None)
    monkeypatch.setattr(config.settings, "turnstile_site_key", None)
    outbox: list[tuple[str, str]] = []

    async def fake_send(to: str, otp: str, *, purpose: str) -> None:
        outbox.append((to, otp))

    monkeypatch.setattr("app.services.platform_admin_login.send_otp_email_for_purpose", fake_send)
    yield outbox
    for lim in _LIMITERS:
        lim._timestamps.clear()
    from app.core.database import engine

    await engine.dispose()  # no pooled connection may outlive this test's event loop


def client() -> AsyncClient:
    return AsyncClient(transport=ASGITransport(app=app), base_url="https://testserver")


async def make_admin(*, active: bool = True, super_admin: bool = False) -> str:
    email = f"pa-{uuid.uuid4().hex[:10]}@example.test"
    uid = str(uuid.uuid4())
    async with AsyncSessionLocal() as db:
        db.add(PlatformUser(id=uid, email=email, is_email_verified=True, status="ACTIVE"))
        await db.flush()
        db.add(PlatformAdmin(platform_user_id=uid, email=email, password_hash=hash_password(PASSWORD), is_active=active, is_super_admin=super_admin))
        await db.commit()
    return email


async def drop_admin(email: str) -> None:
    fp = email_fingerprint(email)
    async with AsyncSessionLocal() as db:
        await db.execute(delete(PlatformAdmin).where(PlatformAdmin.email == email))
        await db.execute(delete(PlatformUser).where(PlatformUser.email == email))
        await db.execute(delete(PlatformAdminLoginFailStreak).where(PlatformAdminLoginFailStreak.email_fingerprint == fp))
        await db.execute(delete(PlatformAdminAuthEvent).where(PlatformAdminAuthEvent.email_fingerprint == fp))
        await db.commit()


async def events_for(email: str) -> list[str]:
    async with AsyncSessionLocal() as db:
        rows = await db.scalars(
            select(PlatformAdminAuthEvent.event)
            .where(PlatformAdminAuthEvent.email_fingerprint == email_fingerprint(email))
            .order_by(PlatformAdminAuthEvent.id)
        )
        return list(rows)


async def sign_in(ac: AsyncClient, email: str, outbox: list[tuple[str, str]]):
    """Both steps with the real code from the captured email. Returns the verify-code response."""
    r = await ac.post("/api/v1/platform/auth/login", json={"email": email, "password": PASSWORD})
    assert r.status_code == 200, r.text
    return await ac.post(
        "/api/v1/platform/auth/verify-code", json={"challenge_id": r.json()["challenge_id"], "code": outbox[-1][1]}
    )
