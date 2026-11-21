"""The first signup, for real: intake -> signup -> OTP -> REAL provisioning (no mocked provision_tenant_db) -> login -> /me.

Runs only under `tools/run_tests.sh --throwaway` (creates company databases). Proves that a fresh Platform (built by plain
`alembic upgrade head` + seed) and the canonical tenant chain produce a usable workspace for the first company, and that a
second company is isolated from the first.
"""
from __future__ import annotations

import contextlib
import os
import uuid
from unittest.mock import AsyncMock, patch

import httpx
import pytest
from sqlalchemy import create_engine, inspect, select, text

from app.core.config import settings
from app.core.db_url import to_sync_pg_url
from app.db import table_ownership as reg
from tests.support.signup_flow import COOKIE_DRAFT, WORKSPACE_INTAKE_COOKIE_NAME, continue_cookie, cookie_from_response, signup_body

pytestmark = pytest.mark.skipif(os.environ.get("TRUCKERP_TEST_ISOLATED") != "1", reason="throwaway database only")

OTP = "612088"


def _admin_url() -> str:
    return to_sync_pg_url(os.environ["POSTGRES_ADMIN_URL"])


def _tenant_url(db_name: str) -> str:
    from sqlalchemy.engine import make_url

    return make_url(_admin_url()).set(database=db_name).render_as_string(hide_password=False)


def _patches():
    from app.utils import rate_limit

    return (
        patch.object(rate_limit.verify_otp_per_ip, "allow", return_value=True),
        patch("app.routers.public_signup.send_signup_failure_alert", new_callable=AsyncMock),
        patch("app.routers.public_signup.send_signup_welcome_email", new_callable=AsyncMock),
        patch("app.routers.public_signup.send_otp_email", new_callable=AsyncMock),
        patch("app.routers.public_signup.generate_otp", return_value=OTP),
    )


async def _signup(ac: httpx.AsyncClient, slug: str, email: str, password: str):
    with contextlib.ExitStack() as stack:
        for p in _patches():
            stack.enter_context(p)
        r = await ac.post(
            "/api/v1/public/signup",
            json=signup_body(slug, email),
            headers={"host": "truckerp.me", "Cookie": f"{WORKSPACE_INTAKE_COOKIE_NAME}={continue_cookie(email)}"},
        )
        assert r.status_code == 201, r.text
        draft = cookie_from_response(r, COOKIE_DRAFT)
        assert draft
        v = await ac.post(
            "/api/v1/public/verify-otp",
            json={"email": email, "otp": OTP, "password": password, "confirm_password": password},
            headers={"host": "truckerp.me", "Cookie": f"{COOKIE_DRAFT}={draft}"},
        )
    return v


@pytest.mark.asyncio
async def test_first_signup_creates_a_working_workspace_and_two_companies_are_isolated():
    from app.core.database import AsyncSessionLocal
    from app.main import app
    from app.models.platform import PlatformTenant

    sfx = uuid.uuid4().hex[:8]
    pw = "password123456"
    cos = [(f"first{sfx}", f"first_{sfx}@example.com"), (f"second{sfx}", f"second_{sfx}@example.com")]
    admin = create_engine(_admin_url(), isolation_level="AUTOCOMMIT")
    try:
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as ac:
            tenants = []
            for slug, email in cos:
                v = await _signup(ac, slug, email, pw)
                assert v.status_code == 200, v.text
                body = v.json()
                assert body["verified"] is True and body["slug"] == slug
                async with AsyncSessionLocal() as db:
                    t = (await db.execute(select(PlatformTenant).where(PlatformTenant.slug == slug))).scalar_one()
                    assert (t.db_status, t.status) == ("READY", "ACTIVE") and t.db_name == f"tenant_{slug}"
                    assert t.owner_person_user_id
                    tenants.append((t.id, t.db_name))

                # the company database: canonical schema, owner, profile, starter policies, nothing else seeded
                eng = create_engine(to_sync_pg_url(_tenant_url(t.db_name)))
                with eng.connect() as c:
                    assert c.execute(text("select version_num from alembic_version")).scalar_one() == settings.tenant_alembic_target_rev
                    assert set(inspect(c).get_table_names()) - reg.INFRASTRUCTURE_TABLES == set(reg.TENANT_CREATED)
                    assert c.execute(text("select count(*) from people")).scalar_one() == 1
                    # owner decision 2026-11-21: owner = job role DIRECTOR, Employee ID 300, full (TENANT_ADMIN) access
                    assert [r[0] for r in c.execute(text("select role_code from person_roles"))] == ["DIRECTOR"]
                    assert c.execute(text("select employee_number from people")).scalar_one() == 300
                    assert c.execute(text("select workspace_role from tenant_users")).scalar_one() == "TENANT_ADMIN"
                    assert c.execute(text("select count(*) from tenant_users where email_norm = :e"), {"e": email}).scalar_one() == 1
                    assert c.execute(text("select legal_name from company_profile")).scalar_one()
                    assert c.execute(text("select count(*) from rbac_policies")).scalar_one() >= 1
                    assert {r[0] for r in c.execute(text("select distinct tenant_id from rbac_policies"))} == {t.id}
                eng.dispose()

                login = await ac.post("/api/v1/auth/login", json={"email": email, "password": pw}, headers={"host": f"{slug}.truckerp.me"})
                assert login.status_code == 200, login.text
                me = await ac.get("/api/v1/auth/me", headers={"host": f"{slug}.truckerp.me"})
                assert me.status_code == 200, me.text
                assert me.json()["email"] == email and me.json()["tenant_slug"] == slug and me.json()["tenant_id"] == t.id
                ac.cookies.clear()

            # isolation: company 1's owner cannot sign in to company 2, and each database holds only its own owner
            wrong = await ac.post("/api/v1/auth/login", json={"email": cos[0][1], "password": pw}, headers={"host": f"{cos[1][0]}.truckerp.me"})
            assert wrong.status_code in (400, 401, 403), wrong.text
            for (tid, dbn), (slug, email), (_, other_email) in ((tenants[0], cos[0], cos[1]), (tenants[1], cos[1], cos[0])):
                eng = create_engine(to_sync_pg_url(_tenant_url(dbn)))
                with eng.connect() as c:
                    assert c.execute(text("select count(*) from tenant_users where email_norm = :e"), {"e": other_email}).scalar_one() == 0
                eng.dispose()
            assert tenants[0][0] != tenants[1][0] and tenants[0][1] != tenants[1][1]
    finally:
        with admin.connect() as c:
            for slug, _ in cos:
                c.execute(text(f'DROP DATABASE IF EXISTS "tenant_{slug}" WITH (FORCE)'))
        admin.dispose()
