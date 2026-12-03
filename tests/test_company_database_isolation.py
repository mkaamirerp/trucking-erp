"""Item 3 Part D: a request only ever reaches its own company's database. Needs two companies, so throwaway group only:
tools/run_tests.sh --throwaway (creates databases). Counts the SQL actually run against each company database."""
from __future__ import annotations

import asyncio
import uuid

import httpx
import pytest
from sqlalchemy import create_engine, delete, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import engine as platform_engine
from app.core.db_url import to_sync_pg_url
from app.deps import tenant_db
from app.main import app
from app.models.person import Person
from app.models.platform import PlatformSubscription, PlatformTenant, SubscriptionPlan, SubscriptionStatus
from app.models.tenant_auth import TenantUser
from app.utils.jwt_auth import create_access_token, create_refresh_token
from tests.test_migration_boundary_db import _alembic, _db_url, pytestmark, scratch_db  # noqa: F401


@pytest.fixture
def companies(scratch_db):  # noqa: F811
    platform = create_engine(to_sync_pg_url(settings.database_url))
    made: dict[str, dict] = {}
    for key in ("a", "b"):
        name = scratch_db()
        url = _db_url(name)
        proc = _alembic("alembic_tenant.ini", "ALEMBIC_TENANT_DATABASE_URL", url, "upgrade", "head")
        assert proc.returncode == 0, proc.stderr[-2000:]
        slug = f"iso{key}{uuid.uuid4().hex[:8]}"
        with Session(platform) as db, db.begin():
            tenant = PlatformTenant(
                name=slug, slug=slug, status="ACTIVE", db_name=name, db_status="READY",
                tenant_auth_mode="tenant", country_code="US",
            )
            db.add(tenant)
            db.flush()
            db.add(PlatformSubscription(
                tenant_id=tenant.id, plan=SubscriptionPlan.TRIAL.value, status=SubscriptionStatus.TRIAL_ACTIVE.value))
            tid = tenant.id
        engine = create_engine(to_sync_pg_url(url))
        with Session(engine) as db, db.begin():
            person = Person(tenant_id=tid, first_name="TEST", last_name=key.upper())
            db.add(person)
            db.flush()
            user = TenantUser(
                tenant_id=tid, email_norm=f"{slug}@example.com", status="ACTIVE", workspace_status="active",
                workspace_role="TENANT_ADMIN", person_id=person.id,
            )
            db.add(user)
            db.flush()
            claims = dict(user_id=user.id, tenant_id=tid, tenant_slug=slug, roles=["TENANT_ADMIN"],
                          sv=int(user.session_version or 1))
        engine.dispose()
        made[key] = {
            "id": tid, "db": name, "host": f"{slug}.{settings.base_domain}",
            "access": create_access_token(**claims), "refresh": create_refresh_token(**claims),
        }
    yield made
    with Session(platform) as db, db.begin():
        ids = [c["id"] for c in made.values()]
        db.execute(delete(PlatformSubscription).where(PlatformSubscription.tenant_id.in_(ids)))
        db.execute(delete(PlatformTenant).where(PlatformTenant.id.in_(ids)))
    platform.dispose()


def _call(companies, method: str, path: str, *, host: str | None, headers: dict):
    """host None = the main domain (no company in the host)."""
    names = {c["db"] for c in companies.values()}
    used: set[str] = set()

    def record(conn, cursor, statement, parameters, context, executemany):
        if conn.engine.url.database in names:
            used.add(conn.engine.url.database)

    async def run():
        platform_engine.sync_engine.dispose(close=False)
        tenant_db._ENGINE_CACHE.clear()
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url=f"https://{companies[host]['host'] if host else settings.base_domain}") as client:
            response = await client.request(method, path, headers=headers, json={} if method == "POST" else None)
        for engine in tenant_db._ENGINE_CACHE.values():
            await engine.dispose()
        tenant_db._ENGINE_CACHE.clear()
        await platform_engine.dispose()
        return response

    event.listen(Engine, "before_cursor_execute", record)
    try:
        return asyncio.run(run()), used
    finally:
        event.remove(Engine, "before_cursor_execute", record)


def _bearer(company) -> dict:
    return {"Authorization": f"Bearer {company['access']}"}


@pytest.mark.parametrize("method,path", [("GET", "/api/v1/brokers"), ("POST", "/api/v1/brokers"), ("GET", "/api/v1/auth/me")])
def test_user_of_a_on_host_b_is_refused_and_b_is_untouched(companies, method, path):
    response, used = _call(companies, method, path, host="b", headers=_bearer(companies["a"]))
    assert response.status_code in (401, 403), (response.status_code, response.text[:300])
    assert companies["b"]["db"] not in used, used


def test_access_token_of_a_cannot_be_used_on_b(companies):
    cookie = {"Cookie": f"access_token={companies['a']['access']}"}
    response, used = _call(companies, "GET", "/api/v1/brokers", host="b", headers=cookie)
    assert response.status_code in (401, 403), (response.status_code, response.text[:300])
    assert companies["b"]["db"] not in used, used


def test_refresh_token_of_a_cannot_be_used_on_b(companies):
    cookie = {"Cookie": f"refresh_token={companies['a']['refresh']}"}
    response, used = _call(companies, "POST", "/api/v1/auth/refresh", host="b", headers=cookie)
    assert response.status_code == 403, (response.status_code, response.text[:300], used)
    assert not used, used


@pytest.mark.parametrize("host", ["a", None])
def test_refresh_on_own_host_and_main_domain_still_works(companies, host):
    cookie = {"Cookie": f"refresh_token={companies['a']['refresh']}"}
    response, used = _call(companies, "POST", "/api/v1/auth/refresh", host=host, headers=cookie)
    assert response.status_code == 200, (response.status_code, response.text[:300])
    assert used == {companies["a"]["db"]}


def test_request_for_a_only_opens_database_a(companies):
    for key in ("a", "b"):
        response, used = _call(companies, "GET", "/api/v1/brokers", host=key, headers=_bearer(companies[key]))
        assert response.status_code == 200, (response.status_code, response.text[:300])
        assert used == {companies[key]["db"]}
