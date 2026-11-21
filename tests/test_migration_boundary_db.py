"""Database-backed proof of the Platform/Tenant boundary. Runs only under `tools/run_tests.sh --throwaway`
(disposable Postgres in RAM): builds databases from empty, runs autogenerate, provisions companies.

NOTE on the Platform database in this harness: tools/run_tests.sh seeds it by copying the real Platform SCHEMA (no rows),
because the Platform migration chain cannot build an empty database (see test_platform_chain_builds_from_empty). Tests
that need a Platform DB use that copy; they say so.
"""
from __future__ import annotations

import os
import subprocess
import sys
import uuid
from pathlib import Path

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from fastapi import HTTPException
from sqlalchemy import create_engine, inspect, select, text

from app.core.config import settings
from app.core.db_url import to_async_pg_url, to_sync_pg_url
from app.db import table_ownership as reg
from app.db.migration_boundary import make_include_object

ROOT = Path(__file__).resolve().parents[1]

pytestmark = pytest.mark.skipif(
    os.environ.get("TRUCKERP_TEST_ISOLATED") != "1", reason="needs the disposable database (tools/run_tests.sh --throwaway)"
)


def _admin_url() -> str:
    return to_sync_pg_url(os.environ["POSTGRES_ADMIN_URL"])


def _db_url(name: str) -> str:
    from sqlalchemy.engine import make_url

    return make_url(_admin_url()).set(database=name).render_as_string(hide_password=False)


@pytest.fixture
def scratch_db():
    created: list[str] = []
    admin = create_engine(_admin_url(), isolation_level="AUTOCOMMIT")

    def make() -> str:
        name = f"arch_{uuid.uuid4().hex[:10]}"
        with admin.connect() as c:
            c.execute(text(f'CREATE DATABASE "{name}"'))
        created.append(name)
        return name

    yield make
    with admin.connect() as c:
        for name in created:
            c.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
    admin.dispose()


def _alembic(ini: str, env_key: str, url: str, *args: str) -> subprocess.CompletedProcess:
    env = {**os.environ, env_key: to_async_pg_url(url)}
    return subprocess.run(
        [sys.executable, "-m", "alembic", "-c", ini, *args], cwd=ROOT, env=env, capture_output=True, text=True
    )


def _tables(url: str) -> set[str]:
    eng = create_engine(to_sync_pg_url(url))
    try:
        return set(inspect(eng).get_table_names())
    finally:
        eng.dispose()


def _heads(ini: str) -> list[str]:
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    return list(ScriptDirectory.from_config(Config(str(ROOT / ini))).get_heads())


def _version(url: str) -> str:
    eng = create_engine(to_sync_pg_url(url))
    try:
        with eng.connect() as c:
            return c.execute(text("select version_num from alembic_version")).scalar_one()
    finally:
        eng.dispose()


# ---- 2. Tenant builds from empty to one expected head, with exactly the registered tables ---------------------------
def test_tenant_chain_builds_from_empty_to_the_single_expected_head(scratch_db):
    url = _db_url(scratch_db())
    proc = _alembic("alembic_tenant.ini", "ALEMBIC_TENANT_DATABASE_URL", url, "upgrade", "head")
    assert proc.returncode == 0, proc.stderr[-2000:]
    assert _heads("alembic_tenant.ini") == [settings.tenant_alembic_target_rev]
    assert _version(url) == settings.tenant_alembic_target_rev
    tables = _tables(url)
    assert tables - reg.INFRASTRUCTURE_TABLES == set(reg.TENANT_CREATED)
    assert not (tables & reg.PLATFORM_HISTORY), sorted(tables & reg.PLATFORM_HISTORY)  # 6: no Platform table in Tenant


# ---- 7. autogenerate never suggests cross-boundary objects -------------------------------------------------------------
def _diff_tables(diffs) -> set[str]:
    out: set[str] = set()

    def walk(d):
        if isinstance(d, list):
            for x in d:
                walk(x)
            return
        kind = d[0]
        if kind in ("add_table", "remove_table"):
            out.add(d[1].name)
        elif kind.endswith(("_column", "_index", "_constraint", "_fk", "_comment", "_nullable", "_type", "_default")):
            for part in d[1:4]:
                if isinstance(part, str) and part:
                    out.add(part)
                tbl = getattr(part, "table", None)
                if tbl is not None:
                    out.add(tbl.name)
        else:
            raise AssertionError(f"unhandled diff kind {kind}")

    walk(diffs)
    return out


def _compare(url: str, side: str | None):
    import app.models  # noqa: F401
    from app.models.base import Base

    eng = create_engine(to_sync_pg_url(url))
    try:
        with eng.connect() as conn:
            opts = {"compare_type": True}
            if side:
                opts["include_object"] = make_include_object(side)
            return compare_metadata(MigrationContext.configure(conn, opts=opts), Base.metadata)
    finally:
        eng.dispose()


def test_tenant_autogenerate_never_proposes_platform_tables(scratch_db):
    url = _db_url(scratch_db())
    assert _alembic("alembic_tenant.ini", "ALEMBIC_TENANT_DATABASE_URL", url, "upgrade", "head").returncode == 0
    unfiltered = _diff_tables(_compare(url, None))
    assert unfiltered & reg.PLATFORM_ACTIVE, "control: without the filter the Platform tables WOULD be proposed"
    filtered = _diff_tables(_compare(url, "tenant"))
    assert not (filtered & reg.PLATFORM_HISTORY), sorted(filtered & reg.PLATFORM_HISTORY)


def test_platform_autogenerate_never_proposes_tenant_tables():
    """Uses the Platform SCHEMA COPY this harness provides (DATABASE_URL)."""
    url = os.environ["DATABASE_URL"]
    unfiltered = _diff_tables(_compare(url, None))
    assert unfiltered & reg.TENANT_CREATED, "control: without the filter the Tenant tables WOULD be proposed"
    filtered = _diff_tables(_compare(url, "platform"))
    assert not (filtered & reg.TENANT_HISTORY), sorted(filtered & reg.TENANT_HISTORY)
    assert not (filtered & set(reg.PLATFORM_PROTECTED))  # protected orphans are never auto-dropped
    live = _tables(url)
    assert (live - reg.INFRASTRUCTURE_TABLES) <= reg.PLATFORM_TABLES, "5: Platform DB holds only registered Platform tables"


# ---- 1. Platform from empty: KNOWN BLOCKER (strict xfail: turns red the day it is fixed, forcing removal) -----------
@pytest.mark.xfail(
    strict=True,
    reason=(
        "BLOCKER: alembic_platform starts at 0005 and 0011 alters platform_company_profiles, which only the legacy "
        "alembic/ tree (c1e2c9f9cf2a) created; 8 live tables have no creating migration in alembic_platform. "
        "Needs an owner decision (see report)."
    ),
)
def test_platform_chain_builds_from_empty(scratch_db):
    url = _db_url(scratch_db())
    proc = _alembic("alembic_platform.ini", "DATABASE_URL", url, "upgrade", "head")
    assert proc.returncode == 0, proc.stderr[-300:]
    assert (_tables(url) - reg.INFRASTRUCTURE_TABLES) == set(reg.PLATFORM_ACTIVE | set(reg.PLATFORM_PROTECTED))


# ---- 3/4. Full company provisioning, retry, recovery, isolation -----------------------------------------------------
async def _provision(db, slug: str, email: str):
    from app.services.workspace_bootstrap import provision_new_company

    return await provision_new_company(
        db,
        owner_email=email,
        owner_first_name="Test",
        owner_last_name=slug,
        owner_phone="+15555550100",
        owner_password_hash="x",
        normalized_slug=slug,
        company_name=f"TEST-{slug}",
        country_code="US",
    )


@pytest.mark.asyncio
async def test_company_provisioning_retry_recovery_and_isolation(monkeypatch):
    from app.core.database import AsyncSessionLocal
    from app.models.platform import PlatformTenant
    from app.services import tenant_provisioning as tp

    sfx = uuid.uuid4().hex[:6]
    slug_a, slug_b = f"archa{sfx}", f"archb{sfx}"
    admin = create_engine(_admin_url(), isolation_level="AUTOCOMMIT")
    try:
        # A: full provisioning
        async with AsyncSessionLocal() as db:
            ta = await _provision(db, slug_a, f"owner-a-{sfx}@example.test")
            await db.commit()
            assert (ta.db_status, ta.status) == ("READY", "ACTIVE") and ta.db_name == f"tenant_{slug_a}"
        url_a = _db_url(f"tenant_{slug_a}")
        assert _version(url_a) == settings.tenant_alembic_target_rev
        assert (_tables(url_a) - reg.INFRASTRUCTURE_TABLES) == set(reg.TENANT_CREATED)
        eng = create_engine(to_sync_pg_url(url_a))
        with eng.connect() as c:
            assert c.execute(text("select count(*) from tenant_users")).scalar_one() == 1
            assert c.execute(text("select count(*) from people")).scalar_one() == 1
            assert c.execute(text("select count(*) from company_profile")).scalar_one() == 1
        eng.dispose()

        # repeat/retry on a READY company changes nothing and creates no duplicate rows
        async with AsyncSessionLocal() as db:
            tid = (await db.execute(select(PlatformTenant.id).where(PlatformTenant.slug == slug_a))).scalar_one()
            again = await tp.provision_tenant_db(tid, db, activate=True)
            await db.commit()
            assert again.db_status == "READY"
            assert (await db.execute(select(PlatformTenant).where(PlatformTenant.slug == slug_a))).scalars().all().__len__() == 1

        # B: migrations fail halfway -> ERROR, platform rows rolled back by the caller is NOT assumed; retry succeeds
        real = tp._run_tenant_migrations
        calls = {"n": 0}

        async def flaky(url, rev):
            calls["n"] += 1
            if calls["n"] == 1:
                raise RuntimeError("simulated crash while migrating")
            return await real(url, rev)

        monkeypatch.setattr(tp, "_run_tenant_migrations", flaky)
        async with AsyncSessionLocal() as db:
            with pytest.raises(HTTPException):
                await _provision(db, slug_b, f"owner-b-{sfx}@example.test")
            await db.commit()  # the real callers commit the ERROR marker
        async with AsyncSessionLocal() as db:
            tb = (await db.execute(select(PlatformTenant).where(PlatformTenant.slug == slug_b))).scalar_one()
            assert tb.db_status == "ERROR" and "simulated crash" in (tb.db_last_error or "")
            tb = await tp.provision_tenant_db(
                tb.id, db, activate=True, creator_first_name="Test", creator_last_name="B", creator_email=f"owner-b-{sfx}@example.test",
                creator_password_hash="x",
            )
            await db.commit()
            assert tb.db_status == "READY"
            assert (await db.execute(select(PlatformTenant).where(PlatformTenant.slug == slug_b))).scalars().all().__len__() == 1
        url_b = _db_url(f"tenant_{slug_b}")

        # same schema for every provisioned company, and the two databases are isolated
        def dump(u):
            e = create_engine(to_sync_pg_url(u))
            try:
                with e.connect() as c:
                    return sorted(
                        (r[0], r[1], r[2])
                        for r in c.execute(
                            text("select table_name, column_name, data_type from information_schema.columns where table_schema='public'")
                        )
                    )
            finally:
                e.dispose()

        assert dump(url_a) == dump(url_b)
        for url, other_email in ((url_a, f"owner-b-{sfx}@example.test"), (url_b, f"owner-a-{sfx}@example.test")):
            e = create_engine(to_sync_pg_url(url))
            with e.connect() as c:
                assert c.execute(text("select count(*) from tenant_users where email_norm=:e"), {"e": other_email}).scalar_one() == 0
            e.dispose()
    finally:
        with admin.connect() as c:
            for s in (slug_a, slug_b):
                c.execute(text(f'DROP DATABASE IF EXISTS "tenant_{s}" WITH (FORCE)'))
        admin.dispose()


@pytest.mark.asyncio
async def test_operator_provision_endpoint_uses_the_canonical_path_and_recovers():
    """/platform/tenants/{id}/provision and retry-provision delegate to provision_tenant_db (one implementation)."""
    from app.core.database import AsyncSessionLocal
    from app.models.platform import PlatformTenant
    from app.routers import platform_tenants as pt
    from app.services import tenant_provisioning as tp

    slug = f"archc{uuid.uuid4().hex[:6]}"
    admin = create_engine(_admin_url(), isolation_level="AUTOCOMMIT")
    try:
        async with AsyncSessionLocal() as db:
            t = PlatformTenant(name=f"TEST-{slug}", slug=slug, status="PENDING_SETUP", db_status="NOT_CREATED", country_code="US", tenant_auth_mode="tenant")
            db.add(t)
            await db.commit()
            tid = t.id
        async with AsyncSessionLocal() as db:
            out = await pt.provision_tenant(tid, db, None)
        assert out["db_status"] == "READY" and out["status"] == "ACTIVE"
        url = _db_url(f"tenant_{slug}")
        assert _version(url) == settings.tenant_alembic_target_rev
        eng = create_engine(to_sync_pg_url(url))
        with eng.connect() as c:  # the canonical path seeds the company profile; the old router path did not
            assert c.execute(text("select count(*) from company_profile")).scalar_one() == 1
        eng.dispose()
        async with AsyncSessionLocal() as db:  # repeat is a no-op
            assert (await pt.retry_provision(tid, db, None))["db_status"] == "READY"
    finally:
        with admin.connect() as c:
            c.execute(text(f'DROP DATABASE IF EXISTS "tenant_{slug}" WITH (FORCE)'))
        admin.dispose()
