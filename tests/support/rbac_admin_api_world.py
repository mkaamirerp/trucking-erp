"""Platform + disposable tenant DB fixture for RBAC admin API tests."""

from __future__ import annotations

import os
import subprocess
import uuid
from contextlib import ExitStack
from unittest.mock import patch
from urllib.parse import urlparse

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.utils.jwt_auth import create_access_token
from tests.support.rbac_disposable import (
    _host_reachable_database_url,
    alembic_tenant,
    dispose_platform_async_engine,
    dispose_tenant_engine_cache,
    rebind_platform_async_engine,
    resolve_database_url,
    resolve_postgres_admin_url,
    temporary_check_database,
)

_SLUG = "rbacapi"
_OTHER_SLUG = "rbacapiother"
_NO_RBAC_SLUG = "rbacapinorbac"
# Company logins (tenant_users workspace columns, people) exist only on later revisions, so every world database is
# upgraded to the current pin; the "no RBAC" company then has its rbac_* tables dropped.
from app.core.config import settings as _settings

_MIGRATION_RBAC = _settings.tenant_alembic_target_rev
_MIGRATION_PRE_RBAC = _settings.tenant_alembic_target_rev


def _drop_rbac_tables(sync_url: str) -> None:
    """Make a fully migrated company database look like one where RBAC is not installed."""
    from app.core.db_url import to_sync_pg_url

    eng = create_engine(to_sync_pg_url(sync_url))
    try:
        with eng.begin() as conn:
            names = conn.execute(
                text("SELECT table_name FROM information_schema.tables WHERE table_schema='public' AND table_name LIKE 'rbac\\_%'")
            ).scalars().all()
            for n in names:
                conn.execute(text(f'DROP TABLE IF EXISTS "{n}" CASCADE'))
    finally:
        eng.dispose()


def _db_name(url: str) -> str:
    return (urlparse(url).path or "").lstrip("/").split("?", 1)[0]


def _token(user_id: str, tenant_id: int, *, slug: str, roles: list[str]) -> str:
    return create_access_token(
        user_id=user_id,
        tenant_id=tenant_id,
        tenant_slug=slug,
        roles=roles,
        sv=1,
    )


def _headers(token: str, slug: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}", "host": f"{slug}.truckerp.me"}


async def _dispatcher_start_no_sweep(self) -> None:
    self._running = True


async def _dispatcher_stop_quiet(self) -> None:
    self._running = False
    task = self._task
    self._task = None
    if task is not None:
        task.cancel()


@pytest.fixture(scope="module")
def rbac_api_seed():
    """Disposable tenant DBs + platform rows (shared across admin API tests in the module)."""
    if os.environ.get("TEST_BYPASS_AUTH") == "1":
        pytest.fail("RBAC admin API tests must not use TEST_BYPASS_AUTH")
    os.environ.setdefault("TRUCKERP_DEV_PLAYGROUND", "1")
    platform_url = resolve_database_url()
    postgres_admin_url = resolve_postgres_admin_url()
    rebind_platform_async_engine(database_url=platform_url, postgres_admin_url=postgres_admin_url)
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
        tenant_url = proc.stdout.strip() if proc.returncode == 0 else ""
    if not tenant_url:
        pytest.fail("TENANT_DATABASE_URL required")
    tenant_url = _host_reachable_database_url(tenant_url)
    if tenant_url.startswith("postgresql+asyncpg://"):
        tenant_url = tenant_url.replace("postgresql+asyncpg://", "postgresql://", 1)
    saved_tenant_template = os.environ.get("TENANT_DATABASE_URL")
    os.environ["TENANT_DATABASE_URL"] = tenant_url
    os.environ["POSTGRES_ADMIN_URL"] = postgres_admin_url

    with ExitStack() as stack:
        home_sync = stack.enter_context(temporary_check_database(admin_url=postgres_admin_url))
        home_db = _db_name(home_sync)
        home_async = home_sync.replace("postgresql://", "postgresql+asyncpg://", 1)
        env = {"ALEMBIC_TENANT_DATABASE_URL": home_async, "TENANT_DATABASE_URL": home_async}
        assert alembic_tenant(env, "upgrade", _MIGRATION_RBAC).returncode == 0

        other_sync = stack.enter_context(temporary_check_database(admin_url=postgres_admin_url))
        other_db = _db_name(other_sync)
        other_async = other_sync.replace("postgresql://", "postgresql+asyncpg://", 1)
        env_other = {"ALEMBIC_TENANT_DATABASE_URL": other_async, "TENANT_DATABASE_URL": other_async}
        assert alembic_tenant(env_other, "upgrade", _MIGRATION_RBAC).returncode == 0

        norbac_sync = stack.enter_context(temporary_check_database(admin_url=postgres_admin_url))
        norbac_db = _db_name(norbac_sync)
        norbac_async = norbac_sync.replace("postgresql://", "postgresql+asyncpg://", 1)
        env_nr = {"ALEMBIC_TENANT_DATABASE_URL": norbac_async, "TENANT_DATABASE_URL": norbac_async}
        assert alembic_tenant(env_nr, "upgrade", _MIGRATION_PRE_RBAC).returncode == 0
        _drop_rbac_tables(norbac_sync)

        os.environ["TENANT_DATABASE_URL"] = home_async

        from sqlalchemy.pool import NullPool

        import app.deps.tenant_db as tenant_db_mod

        saved_tenant_engine_kwargs = tenant_db_mod._TENANT_ENGINE_KWARGS
        tenant_db_mod._TENANT_ENGINE_KWARGS = {"poolclass": NullPool, "pool_pre_ping": True}

        from app.core.db_url import to_sync_pg_url
        from app.core.db_url import to_sync_pg_url
        from app.models.platform import PlatformTenant

        def _seed_company_users(sync_url: str, tenant_id: int, users: list[tuple[str, str, str, str, str]]) -> dict[str, int]:
            """people + tenant_users rows (the company's own logins). Returns {key: tenant_users.id}."""
            eng = create_engine(to_sync_pg_url(sync_url), pool_pre_ping=True)
            out: dict[str, int] = {}
            try:
                with eng.begin() as conn:
                    for key, email, first, last, role in users:
                        pid = conn.execute(
                            text(
                                "INSERT INTO people (tenant_id, first_name, last_name, email, created_at, updated_at) "
                                "VALUES (:t, :f, :l, :e, now(), now()) RETURNING id"
                            ),
                            {"t": tenant_id, "f": first, "l": last, "e": email},
                        ).scalar_one()
                        out[key] = int(
                            conn.execute(
                                text(
                                    "INSERT INTO tenant_users (tenant_id, email_norm, status, workspace_status, workspace_role, "
                                    "person_id, created_at, updated_at) "
                                    "VALUES (:t, :e, 'ACTIVE', 'active', :r, :p, now(), now()) RETURNING id"
                                ),
                                {"t": tenant_id, "e": email, "r": role, "p": pid},
                            ).scalar_one()
                        )
            finally:
                eng.dispose()
            return out

        def _seed_platform_sync() -> dict:
            engine = create_engine(to_sync_pg_url(platform_url), pool_pre_ping=True)
            Session = sessionmaker(bind=engine)
            try:
                with Session() as db:
                    for slug in (_SLUG, _OTHER_SLUG, _NO_RBAC_SLUG):
                        db.execute(text("DELETE FROM platform_tenants WHERE slug = :s"), {"s": slug})
                    db.commit()
                    home = PlatformTenant(
                        name="rbac api home", slug=_SLUG, status="ACTIVE", db_name=home_db, db_status="READY",
                        tenant_auth_mode="tenant",
                    )
                    other = PlatformTenant(
                        name="rbac api other", slug=_OTHER_SLUG, status="ACTIVE", db_name=other_db, db_status="READY",
                        tenant_auth_mode="tenant",
                    )
                    norbac = PlatformTenant(
                        name="rbac api no rbac", slug=_NO_RBAC_SLUG, status="ACTIVE", db_name=norbac_db, db_status="READY",
                        tenant_auth_mode="tenant",
                    )
                    db.add_all([home, other, norbac])
                    db.commit()
                    home_id, other_id, norbac_id = int(home.id), int(other.id), int(norbac.id)

                home_u = _seed_company_users(
                    home_sync, home_id,
                    [
                        ("admin", "rbac-api-admin@example.test", "RBAC", "Admin", "TENANT_ADMIN"),
                        ("member", "rbac-api-member@example.test", "RBAC", "Member", "TENANT_MEMBER"),
                        ("owner", "rbac-api-owner@example.test", "RBAC", "Owner", "TENANT_OWNER"),
                        ("driver", "rbac-api-driver@example.test", "RBAC", "Driver", "DRIVER"),
                        ("dispatcher", "rbac-api-dispatcher@example.test", "RBAC", "Dispatcher", "DISPATCHER"),
                    ],
                )
                other_u = _seed_company_users(
                    other_sync, other_id,
                    [("admin", "rbac-api-other-admin@example.test", "Other", "Admin", "TENANT_ADMIN")],
                )
                norbac_u = _seed_company_users(
                    norbac_sync, norbac_id,
                    [
                        ("admin", "rbac-api-admin@example.test", "RBAC", "Admin", "TENANT_ADMIN"),
                        ("member", "rbac-api-member@example.test", "RBAC", "Member", "TENANT_MEMBER"),
                    ],
                )
                return {
                    # one id space: tenant_users.id in each company database (no platform user exists)
                    "admin_id": home_u["admin"],
                    "member_id": home_u["member"],
                    "owner_id": home_u["owner"],
                    "driver_id": home_u["driver"],
                    "dispatcher_id": home_u["dispatcher"],
                    "other_admin_id": other_u["admin"],
                    "admin_norbac_id": norbac_u["admin"],
                    "member_norbac_id": norbac_u["member"],
                    "home_id": home_id,
                    "other_id": other_id,
                    "norbac_id": norbac_id,
                    "admin_ptm_id": home_u["admin"],
                    "member_ptm_id": home_u["member"],
                    "owner_ptm_id": home_u["owner"],
                    "dispatcher_ptm_id": home_u["dispatcher"],
                    "norbac_member_ptm_id": norbac_u["member"],
                    "home_db": home_sync,
                    "home_sync": home_sync,
                    "other_sync": other_sync,
                    "home_async": home_async,
                    "norbac_sync": norbac_sync,
                    "norbac_async": norbac_async,
                }
            finally:
                engine.dispose()

        ids = _seed_platform_sync()
        seed = {
            "ids": ids,
            "slug": _SLUG,
            "other_slug": _OTHER_SLUG,
            "norbac_slug": _NO_RBAC_SLUG,
            "platform_url": platform_url,
            "postgres_admin_url": postgres_admin_url,
        }
        yield seed
        dispose_tenant_engine_cache()
        dispose_platform_async_engine()
        tenant_db_mod._TENANT_ENGINE_KWARGS = saved_tenant_engine_kwargs
        if saved_tenant_template is None:
            os.environ.pop("TENANT_DATABASE_URL", None)
        else:
            os.environ["TENANT_DATABASE_URL"] = saved_tenant_template


@pytest.fixture
def rbac_api_world(rbac_api_seed):
    """Fresh TestClient per test (avoids pytest-asyncio session loop cross-talk with other RBAC tests)."""
    from app.deps.auth import get_current_user
    from app.main import app
    from app.services import domain_event_delivery as ded
    from app.services.domain_event_delivery import DomainEventDispatcher

    if app.dependency_overrides.get(get_current_user) is not None:
        pytest.fail("get_current_user must not be overridden")

    rebind_platform_async_engine(
        database_url=rbac_api_seed["platform_url"],
        postgres_admin_url=rbac_api_seed["postgres_admin_url"],
    )
    dispose_tenant_engine_cache()
    ded._dispatcher = None

    with (
        patch.object(DomainEventDispatcher, "start", _dispatcher_start_no_sweep),
        patch.object(DomainEventDispatcher, "stop", _dispatcher_stop_quiet),
    ):
        with TestClient(app, raise_server_exceptions=False) as client:
            yield {
                "client": client,
                **rbac_api_seed,
            }
    dispose_tenant_engine_cache()
    ded._dispatcher = None


def admin_headers(world: dict) -> dict[str, str]:
    ids = world["ids"]
    return _headers(
        _token(ids["admin_id"], ids["home_id"], slug=world["slug"], roles=["TENANT_ADMIN"]),
        world["slug"],
    )


def member_headers(world: dict) -> dict[str, str]:
    ids = world["ids"]
    return _headers(
        _token(ids["member_id"], ids["home_id"], slug=world["slug"], roles=["TENANT_MEMBER"]),
        world["slug"],
    )


def driver_headers(world: dict) -> dict[str, str]:
    ids = world["ids"]
    return _headers(
        _token(ids["driver_id"], ids["home_id"], slug=world["slug"], roles=["DRIVER"]),
        world["slug"],
    )


def owner_headers(world: dict) -> dict[str, str]:
    ids = world["ids"]
    return _headers(
        _token(ids["owner_id"], ids["home_id"], slug=world["slug"], roles=["TENANT_OWNER"]),
        world["slug"],
    )


def dispatcher_headers(world: dict) -> dict[str, str]:
    ids = world["ids"]
    return _headers(
        _token(ids["dispatcher_id"], ids["home_id"], slug=world["slug"], roles=["DISPATCHER"]),
        world["slug"],
    )


def other_admin_headers(world: dict) -> dict[str, str]:
    ids = world["ids"]
    return _headers(
        _token(ids["other_admin_id"], ids["other_id"], slug=world["other_slug"], roles=["TENANT_ADMIN"]),
        world["other_slug"],
    )
