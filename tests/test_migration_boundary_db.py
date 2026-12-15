"""Database-backed proof of the Platform/Tenant boundary. Runs only under `tools/run_tests.sh --throwaway`
(disposable Postgres in RAM): builds databases from empty, runs autogenerate, provisions companies.

The Platform database of this harness is built from EMPTY with `alembic -c alembic_platform.ini upgrade head`
(tools/seed_test_env.py); nothing is copied from a real database.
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
    diffs = _compare(url, "tenant")
    assert not (_diff_tables(diffs) & reg.PLATFORM_HISTORY)
    # 7: and the Tenant models agree with the Tenant migrations: autogenerate has nothing to propose
    assert diffs == [], diffs


def test_platform_autogenerate_never_proposes_tenant_tables(scratch_db):
    """Fresh Platform database built by plain `alembic upgrade head`."""
    url = _db_url(scratch_db())
    assert _alembic("alembic_platform.ini", "DATABASE_URL", url, "upgrade", "head").returncode == 0
    unfiltered = _diff_tables(_compare(url, None))
    assert unfiltered & reg.TENANT_CREATED, "control: without the filter the Tenant tables WOULD be proposed"
    diffs = _compare(url, "platform")
    assert not (_diff_tables(diffs) & reg.TENANT_HISTORY)
    assert diffs == [], diffs  # Platform models agree with the baseline: autogenerate has nothing to propose
    live = _tables(url)
    assert (live - reg.INFRASTRUCTURE_TABLES) <= reg.PLATFORM_TABLES, "5: Platform DB holds only registered Platform tables"


# ---- 1. Platform builds from empty with a plain `upgrade head` ---------------------------------------------------------
BASELINE = "platform_baseline_0050"
HEAD = "pf06_admin_session_version"  # latest Platform migration (pf01, pf02 2026-12-07; pf03 2026-12-14; pf04 subscription package + trial start, pf05 catalogue + grants, pf06 admin session version 2026-12-15)
# The ONLY differences between a fresh Platform build and the existing installation's schema at the former revision 0050.
# They are residue of the retired signup flow: unused by any model or code (see platform_baseline_0050.py docstring).
RESIDUE_COLUMNS = {
    "platform_tenants.signup_attempt_id",
    "platform_tenants.provision_started_at",
    "platform_tenants.provision_error",
    "platform_tenants.created_from_claim_id",
    "platform_otp_tokens.failed_attempts",
}
RESIDUE_CONSTRAINTS = {"platform_tenants.fk_platform_tenants_created_from_claim"}
RESIDUE_INDEXES = {"platform_tenants.ix_platform_tenants_signup_attempt_id"}


def _platform_fingerprint(url: str) -> dict:
    from app.db.schema_fingerprint import fingerprint

    eng = create_engine(to_sync_pg_url(url))
    try:
        with eng.connect() as c:
            return fingerprint(c, reg.PLATFORM_ACTIVE)
    finally:
        eng.dispose()


def test_platform_chain_builds_from_empty_with_plain_upgrade_head(scratch_db):
    url = _db_url(scratch_db())
    proc = _alembic("alembic_platform.ini", "DATABASE_URL", url, "upgrade", "head")
    assert proc.returncode == 0, proc.stderr[-2000:]
    assert _heads("alembic_platform.ini") == [HEAD]
    assert _version(url) == HEAD
    tables = _tables(url)
    assert tables - reg.INFRASTRUCTURE_TABLES == set(reg.PLATFORM_ACTIVE)  # 5: only authorized Platform tables
    assert not (tables & reg.TENANT_HISTORY)
    assert not (tables & set(reg.PLATFORM_PROTECTED)), "fresh installs must not recreate the protected legacy/orphan tables"


def test_fresh_platform_schema_matches_the_existing_installation_except_documented_residue(scratch_db):
    """Compares every column, constraint, index and sequence against a fingerprint captured read-only from the existing
    Platform database at 0050 (tests/data/platform_0050_live_fingerprint.json). Nothing is copied into the fresh database."""
    import json

    url = _db_url(scratch_db())
    assert _alembic("alembic_platform.ini", "DATABASE_URL", url, "upgrade", BASELINE).returncode == 0
    fresh = _platform_fingerprint(url)
    ref = json.loads((ROOT / "tests/data/platform_0050_live_fingerprint.json").read_text())
    active = set(reg.PLATFORM_ACTIVE)
    expected = {
        "columns": {k: v for k, v in ref["columns"].items() if k.split(".")[0] in active and k not in RESIDUE_COLUMNS},
        "constraints": {k: v for k, v in ref["constraints"].items() if k.split(".")[0] in active and k not in RESIDUE_CONSTRAINTS},
        "indexes": {k: v for k, v in ref["indexes"].items() if k.split(".")[0] in active and k not in RESIDUE_INDEXES},
        "sequences": {k: v for k, v in ref["sequences"].items() if v[-1].split(".")[0] in active},
    }
    # the documented residue must really exist in the reference (so this list cannot silently go stale)
    assert RESIDUE_COLUMNS <= set(ref["columns"]) and RESIDUE_CONSTRAINTS <= set(ref["constraints"]) and RESIDUE_INDEXES <= set(ref["indexes"])
    for section in ("columns", "constraints", "indexes", "sequences"):
        assert set(fresh[section]) == set(expected[section]), (
            section, sorted(set(fresh[section]) ^ set(expected[section])))
        changed = {k for k in fresh[section] if fresh[section][k] != expected[section][k]}
        assert not changed, (section, {k: (fresh[section][k], expected[section][k]) for k in sorted(changed)[:3]})
    assert len(fresh["columns"]) == 264 and len(fresh["constraints"]) == 65 and len(fresh["indexes"]) == 96 and len(fresh["sequences"]) == 23


def test_future_platform_migration_chains_on_the_baseline_and_existing_installations_upgrade_normally(scratch_db, tmp_path):
    import shutil

    work = tmp_path / "alembic_platform"
    shutil.copytree(ROOT / "alembic_platform", work, ignore=shutil.ignore_patterns("history", "__pycache__"))
    (work / "versions" / "platform_9001_future.py").write_text(
        "from alembic import op\nimport sqlalchemy as sa\n"
        "revision = 'platform_9001_future'\ndown_revision = 'pf06_admin_session_version'\nbranch_labels = None\ndepends_on = None\n"
        "def upgrade():\n    op.add_column('platform_tenants', sa.Column('future_col', sa.Integer(), nullable=True))\n"
    )
    ini = (ROOT / "alembic_platform.ini").read_text().replace("%(here)s/alembic_platform", str(work))
    (tmp_path / "alembic_platform.ini").write_text(ini)
    url = _db_url(scratch_db())
    # an "existing installation" = a database already at the baseline revision, built by the canonical command
    assert _alembic("alembic_platform.ini", "DATABASE_URL", url, "upgrade", BASELINE).returncode == 0
    proc = _alembic(str(tmp_path / "alembic_platform.ini"), "DATABASE_URL", url, "upgrade", "head")
    assert proc.returncode == 0, proc.stderr[-1500:]
    assert _version(url) == "platform_9001_future"
    eng = create_engine(to_sync_pg_url(url))
    with eng.connect() as c:
        assert c.execute(text("select count(*) from information_schema.columns where table_name='platform_tenants' and column_name='future_col'")).scalar_one() == 1
    eng.dispose()


# ---- Platform reference data: loaded by the seed script on every fresh install -------------------------------------------
def test_platform_reference_seed_loads_global_brokers_idempotently_and_keeps_edits(scratch_db):
    import json

    from app.scripts.seed_platform_reference import SEED_FILE, seed

    url = _db_url(scratch_db())
    assert _alembic("alembic_platform.ini", "DATABASE_URL", url, "upgrade", "head").returncode == 0
    data = json.loads(SEED_FILE.read_text())
    expected = {k: len(v) for k, v in data.items()}
    assert expected["global_booking_brokers"] == 38 and expected["global_booking_broker_known_senders"] == 114
    eng = create_engine(to_sync_pg_url(url))
    with eng.begin() as c:
        assert seed(c) == expected
    with eng.begin() as c:
        c.execute(text("update global_booking_brokers set notes = 'operator edit' where id = 38"))
        assert seed(c) == {k: 0 for k in expected}  # re-run inserts nothing and never overwrites
    with eng.connect() as c:
        for table, n in expected.items():
            assert c.execute(text(f"select count(*) from {table}")).scalar_one() == n
        assert c.execute(text("select notes from global_booking_brokers where id = 38")).scalar_one() == "operator edit"
        # foreign keys hold, no orphan children, and the sequence continues past the loaded ids
        assert c.execute(text("select count(*) from global_booking_broker_known_senders k left join global_booking_brokers b on b.id = k.global_broker_id where b.id is null")).scalar_one() == 0
        nid = c.execute(text("insert into global_booking_brokers (name, canonical_status) values ('TEST new', 'pending') returning id")).scalar_one()
        assert nid > 75
        c.rollback()
    eng.dispose()


def test_the_harness_platform_database_was_seeded_like_a_real_install():
    eng = create_engine(to_sync_pg_url(os.environ["DATABASE_URL"]))
    with eng.connect() as c:
        assert c.execute(text("select count(*) from global_booking_brokers where id >= 38")).scalar_one() >= 38
    eng.dispose()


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
    plat = create_engine(to_sync_pg_url(os.environ["DATABASE_URL"]), isolation_level="AUTOCOMMIT")
    with plat.connect() as c:  # company ids must not be 1, so a hard-coded tenant_id=1 cannot hide
        c.execute(text("select setval('platform_tenants_id_seq', greatest((select coalesce(max(id),0) from platform_tenants), 4999))"))
    plat.dispose()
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
        # roles/permissions for the new company: starter policies under ITS id, none under tenant_id=1 (no hard-coding)
        from app.authz.access_policies.starter_specs import STARTER_POLICY_SPECS

        eng = create_engine(to_sync_pg_url(url_a))
        with eng.connect() as c:
            ids = {r[0] for r in c.execute(text("select distinct tenant_id from rbac_policies"))}
            n = c.execute(text("select count(*) from rbac_policies")).scalar_one()
            cells = c.execute(text("select count(*) from rbac_policy_cells")).scalar_one()
            assert ids == {ta.id} and ta.id != 1, (ids, ta.id)
            assert n == len(STARTER_POLICY_SPECS) and cells > 0
            assert {"roles", "permissions", "role_permissions"}.isdisjoint(inspect(c).get_table_names())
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
        eng = create_engine(to_sync_pg_url(url_b))
        with eng.connect() as c:
            ids_b = {r[0] for r in c.execute(text("select distinct tenant_id from rbac_policies"))}
            assert ids_b == {tb.id} and tb.id != ta.id, (ids_b, tb.id)
        eng.dispose()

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


@pytest.mark.asyncio
async def test_signup_retry_after_a_crash_between_database_seed_and_platform_commit(monkeypatch):
    """The company id comes from a sequence, so a setup killed after the company database was seeded (platform rows never
    committed) gets a NEW id on retry and meets the old rows in the existing database. The retry must succeed, clean the
    residue, and never touch a registered company's data or real business data (10: recovery from interruption)."""
    from app.core.database import AsyncSessionLocal
    from app.models.platform import PlatformTenant
    from app.services import tenant_provisioning as tp
    from app.authz.access_policies.starter_specs import STARTER_POLICY_SPECS

    sfx = uuid.uuid4().hex[:6]
    slug = f"archr{sfx}"
    email = f"owner-r-{sfx}@example.test"
    admin = create_engine(_admin_url(), isolation_level="AUTOCOMMIT")
    try:
        # attempt 1: provisioning completes in the company database, then the process dies before the platform commit
        async with AsyncSessionLocal() as db:
            first = await _provision(db, slug, email)
            first_id = first.id
            await db.rollback()  # <- the crash: nothing of the platform side is committed
        async with AsyncSessionLocal() as db:
            assert (await db.execute(select(PlatformTenant).where(PlatformTenant.slug == slug))).scalar_one_or_none() is None
        url = _db_url(f"tenant_{slug}")
        eng = create_engine(to_sync_pg_url(url))
        with eng.connect() as c:
            assert {r[0] for r in c.execute(text("select distinct tenant_id from people"))} == {first_id}  # residue exists

        # attempt 2: the user retries the same signup
        async with AsyncSessionLocal() as db:
            second = await _provision(db, slug, email)
            await db.commit()
            assert second.id != first_id and second.db_status == "READY"
        with eng.connect() as c:
            for table in ("people", "tenant_users", "company_profile", "rbac_policies"):
                assert {r[0] for r in c.execute(text(f"select distinct tenant_id from {table}"))} == {second.id}, table
            assert c.execute(text("select count(*) from people")).scalar_one() == 1
            assert c.execute(text("select count(*) from tenant_users")).scalar_one() == 1
            # even after a retried setup used up sequence values the owner is DIRECTOR with Employee ID 300
            assert c.execute(text("select employee_number from people")).scalar_one() == 300
            assert [r[0] for r in c.execute(text("select role_code from person_roles"))] == ["DIRECTOR"]
            assert c.execute(text("select nextval('people_employee_number_seq')")).scalar_one() == 301
            assert c.execute(text("select count(*) from rbac_policies")).scalar_one() == len(STARTER_POLICY_SPECS)
            assert c.execute(text("select count(*) from rbac_policy_cells")).scalar_one() > 0

        # a leftover id that owns REAL business data is refused, not deleted
        with eng.begin() as c:
            c.execute(text("insert into tenant_dispatch_numbering (tenant_id, trip_number_prefix, prefix_locked_at, next_numeric) values (987654, 'PYT', now(), 10001)"))
            c.execute(text("insert into company_profile (tenant_id, legal_name) values (987654, 'ghost')"))
        async with AsyncSessionLocal() as db:
            with pytest.raises(tp.InterruptedSetupConflict):
                await tp._reclaim_interrupted_setup_rows(url, second.id, db)
        with eng.connect() as c:
            assert c.execute(text("select count(*) from company_profile where tenant_id = 987654")).scalar_one() == 1
        with eng.begin() as c:
            c.execute(text("delete from tenant_dispatch_numbering where tenant_id = 987654"))
            c.execute(text("delete from company_profile where tenant_id = 987654"))

        # a leftover id that belongs to a REGISTERED company is refused
        async with AsyncSessionLocal() as db:
            other = PlatformTenant(name=f"TEST-{slug}-other", slug=f"{slug}x", status="ACTIVE", db_status="READY", country_code="US", tenant_auth_mode="tenant")
            db.add(other)
            await db.commit()
            other_id = other.id
        with eng.begin() as c:
            c.execute(text("insert into company_profile (tenant_id, legal_name) values (:t, 'registered')"), {"t": other_id})
        async with AsyncSessionLocal() as db:
            with pytest.raises(tp.InterruptedSetupConflict):
                await tp._reclaim_interrupted_setup_rows(url, second.id, db)
        with eng.connect() as c:
            assert c.execute(text("select count(*) from company_profile where tenant_id = :t"), {"t": other_id}).scalar_one() == 1
        eng.dispose()
    finally:
        with admin.connect() as c:
            c.execute(text(f'DROP DATABASE IF EXISTS "tenant_{slug}" WITH (FORCE)'))
        admin.dispose()


@pytest.mark.asyncio
async def test_every_new_company_gets_its_own_roles_and_permissions_and_none_under_tenant_1():
    """Roles = the starter access policies (Admin, Full access, Dispatcher, ...); permissions = their matrix cells.
    Provisioning seeds them for EVERY new company under that company's own id (company ids are forced away from 1)."""
    from app.authz.access_policies.starter_specs import STARTER_POLICY_SPECS
    from app.core.database import AsyncSessionLocal

    sfx = uuid.uuid4().hex[:6]
    cos = [(f"archp{sfx}", f"p1-{sfx}@example.test"), (f"archq{sfx}", f"p2-{sfx}@example.test")]
    admin = create_engine(_admin_url(), isolation_level="AUTOCOMMIT")
    plat = create_engine(to_sync_pg_url(os.environ["DATABASE_URL"]), isolation_level="AUTOCOMMIT")
    with plat.connect() as c:
        c.execute(text("select setval('platform_tenants_id_seq', greatest((select coalesce(max(id),0) from platform_tenants), 6999))"))
    plat.dispose()
    expected = {s.name: dict(s.cells) for s in STARTER_POLICY_SPECS}
    try:
        ids = []
        for slug, email in cos:
            async with AsyncSessionLocal() as db:
                t = await _provision(db, slug, email)
                await db.commit()
                ids.append(t.id)
        assert len(set(ids)) == 2 and 1 not in ids
        for (slug, _), tid in zip(cos, ids):
            eng = create_engine(to_sync_pg_url(_db_url(f"tenant_{slug}")))
            with eng.connect() as c:
                policies = {r.name: r.id for r in c.execute(text("select id, name from rbac_policies where tenant_id = :t"), {"t": tid})}
                assert set(policies) == set(expected), (slug, sorted(set(expected) ^ set(policies)))  # every role present
                for name, pid in policies.items():  # every permission cell present, value for value
                    cells = {r.item_id: r.value for r in c.execute(text("select item_id, value from rbac_policy_cells where policy_id = :p"), {"p": pid})}
                    assert cells == expected[name], (slug, name)
                assert c.execute(text("select count(*) from rbac_policies where tenant_id <> :t"), {"t": tid}).scalar_one() == 0
                assert c.execute(text("select count(*) from rbac_policies where tenant_id = 1")).scalar_one() == 0
                assert c.execute(text("select workspace_role from tenant_users where tenant_id = :t"), {"t": tid}).scalar_one() == "TENANT_ADMIN"
            eng.dispose()
    finally:
        with admin.connect() as c:
            for slug, _ in cos:
                c.execute(text(f'DROP DATABASE IF EXISTS "tenant_{slug}" WITH (FORCE)'))
        admin.dispose()


def test_db_integrity_check_is_clean_on_fresh_databases_and_flags_unauthorized_or_missing_tables(scratch_db):
    from tools.db_integrity_check import check

    plat_url, ten_url = _db_url(scratch_db()), _db_url(scratch_db())
    assert _alembic("alembic_platform.ini", "DATABASE_URL", plat_url, "upgrade", "head").returncode == 0
    assert _alembic("alembic_tenant.ini", "ALEMBIC_TENANT_DATABASE_URL", ten_url, "upgrade", "head").returncode == 0
    assert check(plat_url, "platform") == [] and check(ten_url, "tenant") == []
    pe, te = create_engine(to_sync_pg_url(plat_url)), create_engine(to_sync_pg_url(ten_url))
    with pe.begin() as c:
        c.execute(text("create table loads (id int)"))  # Tenant table in Platform
        c.execute(text("create table brand_new (id int)"))  # unclassified
        c.execute(text("drop table platform_gmail_mailbox_index"))  # missing
    with te.begin() as c:
        c.execute(text("create table platform_tenants (id int)"))  # Platform table in Tenant
        c.execute(text("update alembic_version set version_num = 'old'"))
    joined_p, joined_t = " | ".join(check(plat_url, "platform")), " | ".join(check(ten_url, "tenant"))
    assert "tenant-owned table 'loads' found in a platform database" in joined_p
    assert "unclassified table 'brand_new'" in joined_p and "missing table 'platform_gmail_mailbox_index'" in joined_p
    assert "platform-owned table 'platform_tenants' found in a tenant database" in joined_t and "alembic revision ['old']" in joined_t
    pe.dispose(); te.dispose()
