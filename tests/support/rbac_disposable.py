"""Disposable DB helpers for RBAC foundation tests (never tenant_demo mutations)."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path
from typing import Iterator
from urllib.parse import urlparse, urlunparse

import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from tests.support.integration_isolation import temporary_check_database

RBAC_TABLES = frozenset(
    {
        "rbac_policies",
        "rbac_policy_cells",
        "rbac_member_policies",
        "rbac_member_limits",
    }
)

RBAC_INDEXES = frozenset(
    {
        "ix_rbac_policies_tenant_id",
        "ix_rbac_member_policies_tenant_id",
        "ix_rbac_member_policies_member",
        "ix_rbac_member_limits_tenant_id",
        "ix_rbac_member_limits_member",
    }
)

RBAC_UNIQUE_CONSTRAINTS = frozenset(
    {
        "uq_rbac_policies_tenant_name",
        "uq_rbac_member_policies_member_policy",
    }
)


def _docker_postgres_host_for_host_side_tests() -> str | None:
    env = (os.environ.get("TRUCKERP_POSTGRES_HOST") or "").strip()
    if env:
        return env
    try:
        proc = subprocess.run(
            [
                "docker",
                "inspect",
                "truckerp-postgres",
                "-f",
                "{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
    except FileNotFoundError:
        return None
    ip = (proc.stdout or "").strip()
    return ip or None


def _host_reachable_database_url(url: str) -> str:
    """Host pytest cannot resolve compose service names; use container IP when needed."""
    parsed = urlparse(url.strip())
    if parsed.hostname not in {"truckerp-postgres", "truckerp-phase4c-postgres"}:
        return url.strip()
    ip = _docker_postgres_host_for_host_side_tests()
    if not ip:
        return url.strip()
    port = parsed.port or 5432
    user = parsed.username or "postgres"
    password = parsed.password or ""
    auth = f"{user}:{password}@" if password else f"{user}@"
    netloc = f"{auth}{ip}:{port}"
    return urlunparse(parsed._replace(netloc=netloc))


def rebind_platform_async_engine(*, database_url: str, postgres_admin_url: str | None = None) -> None:
    """Point platform AsyncSessionLocal at a host-reachable URL after Settings was imported early."""
    from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
    from sqlalchemy.orm import sessionmaker

    import app.core.database as db_mod
    from app.core.config import settings
    from app.core.db_url import to_async_pg_url, to_sync_pg_url

    async_url = to_async_pg_url(database_url)
    os.environ["DATABASE_URL"] = async_url
    settings.database_url = async_url
    if postgres_admin_url:
        sync_admin = to_sync_pg_url(postgres_admin_url)
        os.environ["POSTGRES_ADMIN_URL"] = sync_admin
        settings.postgres_admin_url = sync_admin

    old = db_mod.engine
    if old is not None:
        try:
            old.sync_engine.dispose()
        except Exception:
            pass

    db_mod.engine = create_async_engine(async_url, pool_pre_ping=True)
    db_mod.AsyncSessionLocal = sessionmaker(
        bind=db_mod.engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )
    _sync_stale_async_session_local_imports(db_mod)


def _sync_stale_async_session_local_imports(db_mod) -> None:
    """Modules that bind AsyncSessionLocal at import time must track test rebinds."""
    import importlib

    for mod_name in (
        "app.middleware.tenant_context",
        "app.deps.tenant_db",
        "app.services.domain_event_delivery",
    ):
        mod = importlib.import_module(mod_name)
        mod.AsyncSessionLocal = db_mod.AsyncSessionLocal


def dispose_tenant_engine_cache() -> None:
    """Release asyncpg pools cached by tenant_db (host pytest must not leak connections)."""
    import app.deps.tenant_db as tenant_db_mod

    for eng in list(tenant_db_mod._ENGINE_CACHE.values()):
        try:
            eng.sync_engine.dispose()
        except Exception:
            pass
    tenant_db_mod._ENGINE_CACHE.clear()


def dispose_platform_async_engine() -> None:
    import app.core.database as db_mod

    if db_mod.engine is not None:
        try:
            db_mod.engine.sync_engine.dispose()
        except Exception:
            pass


def resolve_database_url() -> str:
    raw = (os.environ.get("DATABASE_URL") or "").strip()
    if not raw or "db.example.invalid" in raw:
        proc = subprocess.run(
            [
                "docker",
                "exec",
                "truckerp-api",
                "bash",
                "-lc",
                "set -a && . /run/secrets/truckerp.env && set +a && printf '%s' \"$DATABASE_URL\"",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            raw = proc.stdout.strip()
    if not raw:
        raise RuntimeError("DATABASE_URL is unset and could not be read from truckerp-api secrets")
    return _host_reachable_database_url(raw)


def resolve_postgres_admin_url() -> str:
    raw = (os.environ.get("POSTGRES_ADMIN_URL") or "").strip()
    if not raw:
        proc = subprocess.run(
            [
                "docker",
                "exec",
                "truckerp-api",
                "bash",
                "-lc",
                "set -a && . /run/secrets/truckerp.env && set +a && printf '%s' \"$POSTGRES_ADMIN_URL\"",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode != 0 or not proc.stdout.strip():
            raise RuntimeError(
                "POSTGRES_ADMIN_URL is unset and could not be read from truckerp-api secrets "
                f"(stderr={proc.stderr!r})"
            )
        raw = proc.stdout.strip()
    return _host_reachable_database_url(raw)


def _async_tenant_url(sync_url: str) -> str:
    if sync_url.startswith("postgresql+asyncpg://"):
        return sync_url
    return sync_url.replace("postgresql://", "postgresql+asyncpg://", 1)


def _sync_tenant_url(url: str) -> str:
    return url.replace("postgresql+asyncpg://", "postgresql://", 1)


def _repo_root() -> str:
    override = (os.environ.get("TRUCKERP_REPO_ROOT") or "").strip()
    if override:
        return override
    return str(Path(__file__).resolve().parents[2])


def alembic_tenant(env_extra: dict[str, str], *args: str) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env.update(env_extra)
    return subprocess.run(
        ["alembic", "-c", "alembic_tenant.ini", *args],
        cwd=_repo_root(),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def assert_rbac_schema_present(engine: Engine) -> None:
    insp = inspect(engine)
    names = set(insp.get_table_names())
    assert RBAC_TABLES.issubset(names)
    for table in sorted(RBAC_TABLES):
        indexes = {idx["name"] for idx in insp.get_indexes(table)}
        uniques = {u["name"] for u in insp.get_unique_constraints(table)}
        if table == "rbac_policies":
            assert "ix_rbac_policies_tenant_id" in indexes
            assert "uq_rbac_policies_tenant_name" in uniques
        if table == "rbac_member_policies":
            assert "ix_rbac_member_policies_tenant_id" in indexes
            assert "ix_rbac_member_policies_member" in indexes
            assert "uq_rbac_member_policies_member_policy" in uniques
        if table == "rbac_member_limits":
            assert "ix_rbac_member_limits_tenant_id" in indexes
            assert "ix_rbac_member_limits_member" in indexes


def assert_rbac_schema_absent(engine: Engine) -> None:
    insp = inspect(engine)
    names = set(insp.get_table_names())
    assert RBAC_TABLES.isdisjoint(names)


def prove_rbac_migration_lineage(
    admin_url: str,
    revision: str,
    down_revision: str,
) -> None:
    with temporary_check_database(admin_url=admin_url) as tenant_sync_url:
        async_url = _async_tenant_url(tenant_sync_url)
        env = {
            "ALEMBIC_TENANT_DATABASE_URL": async_url,
            "TENANT_DATABASE_URL": async_url,
        }
        up1 = alembic_tenant(env, "upgrade", revision)
        assert up1.returncode == 0, up1.stderr or up1.stdout

        engine = create_engine(tenant_sync_url)
        try:
            assert_rbac_schema_present(engine)
            with engine.connect() as conn:
                current = conn.execute(text("SELECT version_num FROM alembic_version")).scalar()
                assert current == revision
        finally:
            engine.dispose()

        down = alembic_tenant(env, "downgrade", down_revision)
        assert down.returncode == 0, down.stderr or down.stdout

        engine = create_engine(tenant_sync_url)
        try:
            assert_rbac_schema_absent(engine)
        finally:
            engine.dispose()

        up2 = alembic_tenant(env, "upgrade", revision)
        assert up2.returncode == 0, up2.stderr or up2.stdout

        engine = create_engine(tenant_sync_url)
        try:
            assert_rbac_schema_present(engine)
            with engine.connect() as conn:
                current = conn.execute(text("SELECT version_num FROM alembic_version")).scalar()
                assert current == revision
        finally:
            engine.dispose()


@pytest.fixture(scope="module")
def postgres_admin_url() -> str:
    os.environ.setdefault("TRUCKERP_DEV_PLAYGROUND", "1")
    tenant_url = (os.environ.get("TENANT_DATABASE_URL") or "").strip()
    if not tenant_url:
        proc = subprocess.run(
            [
                "docker",
                "exec",
                "truckerp-api",
                "bash",
                "-lc",
                "set -a && . /run/secrets/truckerp.env && set +a && printf '%s' \"$TENANT_DATABASE_URL\"",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            tenant_url = proc.stdout.strip()
    if not tenant_url:
        raise RuntimeError("TENANT_DATABASE_URL is required for RBAC disposable DB tests")
    tenant_url = _host_reachable_database_url(tenant_url)
    if tenant_url.startswith("postgresql+asyncpg://"):
        tenant_url = tenant_url.replace("postgresql+asyncpg://", "postgresql://", 1)
    os.environ["TENANT_DATABASE_URL"] = tenant_url
    admin = resolve_postgres_admin_url()
    os.environ["POSTGRES_ADMIN_URL"] = admin
    return admin


@pytest.fixture
def disposable_tenant_db(postgres_admin_url: str) -> Iterator[tuple[str, sessionmaker[Session]]]:
    with temporary_check_database(admin_url=postgres_admin_url) as tenant_sync_url:
        async_url = _async_tenant_url(tenant_sync_url)
        env = {
            "ALEMBIC_TENANT_DATABASE_URL": async_url,
            "TENANT_DATABASE_URL": async_url,
        }
        result = alembic_tenant(env, "upgrade", "rbac_policy_foundation_fmp")
        assert result.returncode == 0, result.stderr or result.stdout
        engine = create_engine(tenant_sync_url)
        factory = sessionmaker(bind=engine)
        try:
            yield tenant_sync_url, factory
        finally:
            engine.dispose()
