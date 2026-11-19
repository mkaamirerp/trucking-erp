"""Integration-test isolation: dev playground uses tenant_demo / demo only.

Import AUTH_HEADERS / require_* helpers from here instead of hardcoding hosts.
"""

from __future__ import annotations

import os
import secrets
from contextlib import contextmanager
from typing import Any, Iterator
from urllib.parse import urlparse, urlunparse

import psycopg2
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT

from app.core.integration_db_guard import (
    DEFAULT_INTEGRATION_TENANT_DB_NAME,
    DEFAULT_INTEGRATION_TENANT_SLUG,
    ENV_DEV_PLAYGROUND,
    ENV_INTEGRATION_DB,
    ENV_INTEGRATION_SLUG,
    FORBIDDEN_INTEGRATION_TENANT_DB_NAMES,
    FORBIDDEN_INTEGRATION_TENANT_SLUGS,
    PLAYGROUND_DEFAULT_DB,
    PLAYGROUND_DEFAULT_SLUG,
    TMP_CHECK_DB_PREFIX,
    IntegrationIsolationError,
    allowed_integration_db_names,
    allowed_integration_slugs,
    demo_target_enabled,
    assert_environment_allows_integration_mutation,
    assert_integration_db_name_allowed,
    assert_integration_host_allowed,
    assert_integration_tenant_slug_allowed,
    assert_tenant_database_url_allowed,
    assert_test_platform_database_url_allowed,
    database_name_from_url,
    dev_playground_enabled,
    integration_tenant_db_name,
    integration_tenant_slug,
    is_tmp_check_database_name,
)

__all__ = [
    "AUTH_HEADERS",
    "DEFAULT_INTEGRATION_TENANT_DB_NAME",
    "DEFAULT_INTEGRATION_TENANT_SLUG",
    "FORBIDDEN_INTEGRATION_TENANT_DB_NAMES",
    "FORBIDDEN_INTEGRATION_TENANT_SLUGS",
    "INTEGRATION_AUTH_HOST",
    "IntegrationIsolationError",
    "allowed_integration_db_names",
    "allowed_integration_slugs",
    "assert_environment_allows_integration_mutation",
    "assert_integration_db_name_allowed",
    "assert_integration_host_allowed",
    "assert_integration_tenant_identity_allowed",
    "assert_integration_tenant_slug_allowed",
    "assert_mutating_integration_allowed",
    "assert_tenant_database_url_allowed",
    "assert_test_platform_database_url_allowed",
    "database_name_from_url",
    "integration_auth_headers",
    "integration_tenant_db_name",
    "integration_tenant_slug",
    "require_integration_tenant_database_url",
    "temporary_check_database",
    "is_tmp_check_database_name",
    "TMP_CHECK_DB_PREFIX",
]


def integration_auth_host() -> str:
    return f"{integration_tenant_slug()}.truckerp.me"


def integration_auth_headers() -> dict[str, str]:
    host = integration_auth_host()
    assert_integration_host_allowed(host, context="integration_auth_headers")
    return {"host": host}


# Eager headers for modules that assign AUTH_HEADERS = ... at import time.
# Pytest session gate requires TRUCKERP_TEST_ISOLATED=1 (tools/run_tests.sh) → throwaway tenant host.
AUTH_HEADERS = {"host": f"{integration_tenant_slug() or PLAYGROUND_DEFAULT_SLUG}.truckerp.me"}
INTEGRATION_AUTH_HOST = f"{integration_tenant_slug() or PLAYGROUND_DEFAULT_SLUG}.truckerp.me"

def require_integration_tenant_database_url(*, context: str = "tenant_database_url") -> str:
    """Return TENANT_DATABASE_URL / ALEMBIC_TENANT_DATABASE_URL after hard isolation checks."""
    assert_environment_allows_integration_mutation(context=context)
    raw = os.environ.get("TENANT_DATABASE_URL") or os.environ.get("ALEMBIC_TENANT_DATABASE_URL")
    assert_tenant_database_url_allowed(raw, context=context)
    return str(raw).strip()


def assert_integration_tenant_identity_allowed(
    *,
    slug: str | None = None,
    db_name: str | None = None,
    tenant_id: int | None = None,
    context: str = "tenant_identity",
) -> None:
    assert_environment_allows_integration_mutation(context=context)
    if slug is not None:
        assert_integration_tenant_slug_allowed(slug, context=context)
    if db_name is not None:
        assert_integration_db_name_allowed(db_name, context=context)
    if tenant_id is not None:
        # Resolve via platform when available; sync denylist of known demo id is insufficient alone.
        # Callers that only have tenant_id should use assert_mutating_integration_allowed.
        pass


async def assert_mutating_integration_allowed(
    *,
    tenant_id: int | None = None,
    host: str | None = None,
    context: str = "mutating_integration",
) -> None:
    """Hard gate before ORM/HTTP mutations. Fails on demo / non-dedicated tenant."""
    assert_environment_allows_integration_mutation(context=context)

    raw = os.environ.get("TENANT_DATABASE_URL") or os.environ.get("ALEMBIC_TENANT_DATABASE_URL")
    if raw:
        assert_tenant_database_url_allowed(raw, context=context)

    if host is not None:
        assert_integration_host_allowed(host, context=context)

    if tenant_id is None:
        return

    from sqlalchemy import select

    from app.core.database import AsyncSessionLocal
    from app.models.platform import PlatformTenant

    async with AsyncSessionLocal() as session:
        row = await session.scalar(select(PlatformTenant).where(PlatformTenant.id == int(tenant_id)))
    if row is None:
        raise IntegrationIsolationError(
            f"Integration isolation: tenant_id={tenant_id} not found in platform registry ({context})."
        )
    assert_integration_tenant_slug_allowed(row.slug, context=f"{context}:tenant_id={tenant_id}")
    assert_integration_db_name_allowed(row.db_name, context=f"{context}:tenant_id={tenant_id}")


def _admin_postgres_url(admin_url: str) -> str:
    parsed = urlparse(admin_url.strip())
    path = "/postgres"
    return urlunparse(parsed._replace(path=path))


def _tenant_url_with_db_name(base_url: str, db_name: str) -> str:
    parsed = urlparse(base_url.strip())
    return urlunparse(parsed._replace(path=f"/{db_name}"))


@contextmanager
def temporary_check_database(
    *,
    admin_url: str | None = None,
) -> Iterator[str]:
    """Create tmp_check_<random>, yield a tenant URL, DROP even on failure."""
    if demo_target_enabled() or not dev_playground_enabled():
        raise IntegrationIsolationError(
            "temporary_check_database needs the throwaway database: run tools/run_tests.sh --throwaway "
            "(never on demo)."
        )
    db_name = f"{TMP_CHECK_DB_PREFIX}{secrets.token_hex(8)}"
    if not is_tmp_check_database_name(db_name):
        raise IntegrationIsolationError(
            f"temporary_check_database produced invalid name {db_name!r}."
        )

    raw_admin = (admin_url or os.environ.get("POSTGRES_ADMIN_URL") or "").strip()
    if not raw_admin:
        raise IntegrationIsolationError(
            "temporary_check_database requires POSTGRES_ADMIN_URL (or admin_url=)."
        )

    base_tenant = (
        os.environ.get("TENANT_DATABASE_URL")
        or os.environ.get("ALEMBIC_TENANT_DATABASE_URL")
        or ""
    ).strip()
    if not base_tenant:
        raise IntegrationIsolationError(
            "temporary_check_database requires TENANT_DATABASE_URL as URL template."
        )
    if database_name_from_url(base_tenant) != PLAYGROUND_DEFAULT_DB:
        raise IntegrationIsolationError(
            "temporary_check_database requires session TENANT_DATABASE_URL on "
            f"{PLAYGROUND_DEFAULT_DB!r}."
        )

    conn = psycopg2.connect(_admin_postgres_url(raw_admin))
    conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
    cur = conn.cursor()
    created = False
    try:
        cur.execute(f'CREATE DATABASE "{db_name}"')
        created = True
        yield _tenant_url_with_db_name(base_tenant, db_name)
    finally:
        if created:
            cur.execute(f'DROP DATABASE IF EXISTS "{db_name}" WITH (FORCE)')
        cur.close()
        conn.close()


def pytest_enforce_dev_playground_and_tenant_demo() -> None:
    """Fail the pytest session unless it runs in the isolated environment on the throwaway tenant DB.

    Kept under its old name for callers; there is no live-demo mode any more.
    """
    from app.core.integration_db_guard import assert_isolated_test_environment

    assert_isolated_test_environment()
    if demo_target_enabled():
        return  # demo mode: assert_isolated_test_environment already pinned the databases to demo
    if not dev_playground_enabled():
        # Offline run (no database): only the placeholder URL is acceptable, which the call above enforces.
        return
    explicit_db = (os.environ.get(ENV_INTEGRATION_DB) or "").strip().lower()
    if explicit_db and explicit_db != PLAYGROUND_DEFAULT_DB:
        raise IntegrationIsolationError(
            f"Pytest tenant DB must be {PLAYGROUND_DEFAULT_DB!r}; {ENV_INTEGRATION_DB}={explicit_db!r} is not allowed."
        )
    explicit_slug = (os.environ.get(ENV_INTEGRATION_SLUG) or "").strip().lower()
    if explicit_slug and explicit_slug != PLAYGROUND_DEFAULT_SLUG:
        raise IntegrationIsolationError(
            f"Pytest tenant slug must be {PLAYGROUND_DEFAULT_SLUG!r}; {ENV_INTEGRATION_SLUG}={explicit_slug!r} is not allowed."
        )
    for key in ("TENANT_DATABASE_URL", "ALEMBIC_TENANT_DATABASE_URL"):
        raw = os.environ.get(key)
        if not raw or not str(raw).strip():
            continue
        name = database_name_from_url(str(raw))
        if name != PLAYGROUND_DEFAULT_DB:
            raise IntegrationIsolationError(
                f"Pytest tenant database must be {PLAYGROUND_DEFAULT_DB!r}; {key} points at {name!r}."
            )


def pytest_enforce_tenant_database_env() -> None:
    """Call from pytest_sessionstart when tenant URL env is present."""
    raw = os.environ.get("TENANT_DATABASE_URL") or os.environ.get("ALEMBIC_TENANT_DATABASE_URL")
    if not raw:
        return
    assert_tenant_database_url_allowed(raw, context="pytest_sessionstart")


def pytest_enforce_platform_database_env() -> None:
    """Fail closed before tests can read or write the production platform database."""
    for key in ("DATABASE_URL", "POSTGRES_ADMIN_URL"):
        raw = os.environ.get(key)
        if not raw or not str(raw).strip():
            continue
        assert_test_platform_database_url_allowed(raw, context=f"pytest_sessionstart:{key}")
