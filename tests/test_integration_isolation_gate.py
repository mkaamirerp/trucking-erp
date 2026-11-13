"""Focused tests: integration isolation gate (playground → tenant_demo / demo)."""

from __future__ import annotations

import os
import subprocess
import sys
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import psycopg2

from app.core.integration_db_guard import (
    IntegrationIsolationError,
    assert_environment_allows_integration_mutation,
    assert_integration_db_name_allowed,
    assert_integration_host_allowed,
    assert_integration_tenant_slug_allowed,
    assert_tenant_database_url_allowed,
    database_name_from_url,
)
from tests.support.integration_isolation import (
    assert_mutating_integration_allowed,
    require_integration_tenant_database_url,
    temporary_check_database,
)
from tests.support.legacy_dispatch_test_seed import seed_load_dispatched_legacy_state


class TestIntegrationDbGuardUnit:
    def test_database_name_from_url_strips_path(self) -> None:
        assert database_name_from_url("postgresql://u:p@host:5432/tenant_demo") == "tenant_demo"
        assert database_name_from_url("postgresql+asyncpg://u:p@h/tenant_pytest") == "tenant_pytest"

    def test_tenant_demo_url_fails(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("TRUCKERP_DEV_PLAYGROUND", "0")
        with pytest.raises(IntegrationIsolationError, match="tenant_demo"):
            assert_tenant_database_url_allowed(
                "postgresql://u:p@db:5432/tenant_demo", context="unit"
            )

    def test_production_environment_fails(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("ENVIRONMENT", "production")
        with pytest.raises(IntegrationIsolationError, match="production"):
            assert_environment_allows_integration_mutation(context="unit")

    def test_demo_slug_fails(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("TRUCKERP_DEV_PLAYGROUND", "0")
        with pytest.raises(IntegrationIsolationError, match="demo"):
            assert_integration_tenant_slug_allowed("demo", context="unit")

    def test_demo_host_fails(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("TRUCKERP_DEV_PLAYGROUND", "0")
        with pytest.raises(IntegrationIsolationError, match="demo"):
            assert_integration_host_allowed("demo.truckerp.me", context="unit")

    def test_pytest_db_and_host_allowed(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("ENVIRONMENT", "test")
        monkeypatch.setenv("TRUCKERP_DEV_PLAYGROUND", "0")
        monkeypatch.setenv("TRUCKERP_INTEGRATION_TENANT_SLUG", "pytest")
        monkeypatch.setenv("TRUCKERP_INTEGRATION_TENANT_DB", "tenant_pytest")
        assert_environment_allows_integration_mutation(context="unit")
        assert_integration_db_name_allowed("tenant_pytest", context="unit")
        assert_integration_tenant_slug_allowed("pytest", context="unit")
        assert_integration_host_allowed("pytest.truckerp.me", context="unit")
        assert_tenant_database_url_allowed(
            "postgresql://u:p@db:5432/tenant_pytest", context="unit"
        )

    def test_demo_and_production_are_refused_even_in_isolated_mode(self, monkeypatch: pytest.MonkeyPatch) -> None:
        from app.core.integration_db_guard import (
            assert_isolated_test_environment,
            assert_test_platform_database_url_allowed,
        )

        monkeypatch.setenv("ENVIRONMENT", "test")
        monkeypatch.setenv("TRUCKERP_TEST_ISOLATED", "1")
        with pytest.raises(IntegrationIsolationError, match="tenant_demo"):
            assert_integration_db_name_allowed("tenant_demo", context="unit")
        with pytest.raises(IntegrationIsolationError, match="demo"):
            assert_integration_tenant_slug_allowed("demo", context="unit")
        with pytest.raises(IntegrationIsolationError, match="demo"):
            assert_integration_host_allowed("demo.truckerp.me", context="unit")
        with pytest.raises(IntegrationIsolationError, match="production platform"):
            assert_test_platform_database_url_allowed(
                "postgresql+asyncpg://u:p@truckerp-postgres:5432/trucking_erp", context="unit"
            )
        assert_test_platform_database_url_allowed(
            "postgresql+asyncpg://u:p@truckerp-test-db:5432/platform_test", context="unit"
        )
        assert_isolated_test_environment(
            {
                "TRUCKERP_TEST_ISOLATED": "1",
                "DATABASE_URL": "postgresql+asyncpg://u:p@truckerp-test-db:5432/platform_test",
                "TENANT_DATABASE_URL": "postgresql+asyncpg://u:p@truckerp-test-db:5432/tenant_pytest",
            }
        )

    @pytest.mark.parametrize(
        "env",
        [
            {"DATABASE_URL": "postgresql://u:p@truckerp-postgres:5432/trucking_erp"},
            {"TRUCKERP_TEST_ISOLATED": "1", "DATABASE_URL": "postgresql://u:p@truckerp-postgres:5432/platform_test"},
            {"TRUCKERP_TEST_ISOLATED": "1", "DATABASE_URL": "postgresql://u:p@truckerp-test-db:5432/trucking_erp"},
            {"TRUCKERP_TEST_ISOLATED": "1", "TENANT_DATABASE_URL": "postgresql://u:p@truckerp-test-db:5432/tenant_demo"},
            {"TRUCKERP_TEST_ISOLATED": "1", "POSTGRES_ADMIN_URL": "postgresql://u:p@172.29.0.4:5432/postgres"},
            {"TRUCKERP_TEST_ISOLATED": "1", "DATABASE_URL": "postgresql://u:p@some-other-host:5432/platform_test"},
            {"DATABASE_URL": "postgresql://u:p@truckerp-test-db:5432/platform_test"},
        ],
    )
    def test_session_refuses_any_real_or_unmarked_database(self, env: dict[str, str]) -> None:
        from app.core.integration_db_guard import assert_isolated_test_environment

        with pytest.raises(IntegrationIsolationError):
            assert_isolated_test_environment(env)

    def test_production_platform_url_fails(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("TRUCKERP_DEV_PLAYGROUND", "0")
        from app.core.integration_db_guard import assert_test_platform_database_url_allowed

        with pytest.raises(IntegrationIsolationError, match="production platform"):
            assert_test_platform_database_url_allowed(
                "postgresql+asyncpg://u:p@truckerp-postgres:5432/trucking_erp",
                context="unit",
            )
        with pytest.raises(IntegrationIsolationError, match="production platform"):
            assert_test_platform_database_url_allowed(
                "postgresql://u:p@172.29.0.4:5432/platform_phase4c",
                context="unit",
            )
        with pytest.raises(IntegrationIsolationError, match="production platform"):
            assert_test_platform_database_url_allowed(
                "postgresql://u:p@172.24.0.2:5432/trucking_erp",
                context="unit",
            )

    def test_isolated_platform_url_is_allowed(self) -> None:
        from app.core.integration_db_guard import assert_test_platform_database_url_allowed

        assert_test_platform_database_url_allowed(
            "postgresql+asyncpg://phase4c:secret@172.24.0.2:5432/platform_phase4c",
            context="unit",
        )
        assert_test_platform_database_url_allowed(
            "postgresql://test:test@db.example.invalid:5432/test",
            context="unit",
        )
        assert_test_platform_database_url_allowed(
            "postgresql://phase4c:secret@truckerp-phase4c-postgres:5432/platform_phase4c",
            context="unit",
        )

    def test_platform_alias_and_query_overrides_fail_closed(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("TRUCKERP_DEV_PLAYGROUND", "0")
        from app.core.integration_db_guard import assert_test_platform_database_url_allowed

        refused = (
            "postgresql://u:p@localhost:5432/trucking_erp",
            "postgresql://u:p@truckerp-postgres.trucking_erp_default:5432/trucking_erp",
            "postgresql://u:p@db.internal:5432/platform_phase4c",
            "postgresql://u:p@172.24.0.2:5432/platform_phase4c?host=172.29.0.4",
            "postgresql://u:p@172.24.0.2:5432/platform_phase4c?hostaddr=172.29.0.4",
            "postgresql://u:p@172.24.0.2:5432/platform_phase4c?dbname=trucking_erp",
            "postgresql://u:p@172.24.0.2,172.29.0.4:5432/platform_phase4c",
            "host=truckerp-postgres dbname=trucking_erp",
        )
        for url in refused:
            with pytest.raises(IntegrationIsolationError, match="production platform"):
                assert_test_platform_database_url_allowed(url, context="unit")

    def test_session_gate_refuses_production_platform_env(self, monkeypatch: pytest.MonkeyPatch) -> None:
        from tests.support.integration_isolation import pytest_enforce_platform_database_env

        monkeypatch.setenv("TRUCKERP_DEV_PLAYGROUND", "0")
        monkeypatch.setenv(
            "DATABASE_URL",
            "postgresql+asyncpg://u:p@172.29.0.4:5432/trucking_erp",
        )
        with pytest.raises(IntegrationIsolationError, match="production platform"):
            pytest_enforce_platform_database_env()

    def test_session_gate_allows_isolated_platform_env(self, monkeypatch: pytest.MonkeyPatch) -> None:
        from tests.support.integration_isolation import pytest_enforce_platform_database_env

        monkeypatch.setenv(
            "DATABASE_URL",
            "postgresql+asyncpg://phase4c:secret@172.24.0.2:5432/platform_phase4c",
        )
        monkeypatch.setenv(
            "POSTGRES_ADMIN_URL",
            "postgresql://phase4c:secret@172.24.0.2:5432/postgres",
        )
        pytest_enforce_platform_database_env()

    def test_require_url_rejects_demo(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("ENVIRONMENT", "test")
        monkeypatch.setenv("TRUCKERP_DEV_PLAYGROUND", "0")
        monkeypatch.setenv("TENANT_DATABASE_URL", "postgresql://u:p@db:5432/tenant_demo")
        with pytest.raises(IntegrationIsolationError, match="tenant_demo"):
            require_integration_tenant_database_url(context="unit")

    def test_require_url_accepts_pytest(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("ENVIRONMENT", "test")
        monkeypatch.setenv("TRUCKERP_DEV_PLAYGROUND", "0")
        monkeypatch.setenv("TRUCKERP_INTEGRATION_TENANT_DB", "tenant_pytest")
        monkeypatch.setenv("TENANT_DATABASE_URL", "postgresql://u:p@db:5432/tenant_pytest")
        assert "tenant_pytest" in require_integration_tenant_database_url(context="unit")


@pytest.mark.asyncio
async def test_seed_helper_cannot_bypass_with_demo_tenant_id(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ENVIRONMENT", "test")
    monkeypatch.setenv("TRUCKERP_DEV_PLAYGROUND", "0")
    monkeypatch.setenv("TENANT_DATABASE_URL", "postgresql://u:p@db:5432/tenant_demo")

    db = AsyncMock()
    with pytest.raises(IntegrationIsolationError, match="tenant_demo"):
        await seed_load_dispatched_legacy_state(db, tenant_id=53, load_id=1)
    db.commit.assert_not_called()


@pytest.mark.asyncio
async def test_seed_helper_rejects_demo_tenant_id_even_with_pytest_url(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ENVIRONMENT", "test")
    monkeypatch.setenv("TRUCKERP_DEV_PLAYGROUND", "0")
    monkeypatch.setenv("TRUCKERP_INTEGRATION_TENANT_SLUG", "pytest")
    monkeypatch.setenv("TRUCKERP_INTEGRATION_TENANT_DB", "tenant_pytest")
    monkeypatch.setenv("TENANT_DATABASE_URL", "postgresql://u:p@db:5432/tenant_pytest")

    fake_tenant = MagicMock()
    fake_tenant.slug = "demo"
    fake_tenant.db_name = "tenant_demo"

    session = MagicMock()
    session.__aenter__ = AsyncMock(return_value=session)
    session.__aexit__ = AsyncMock(return_value=None)
    session.scalar = AsyncMock(return_value=fake_tenant)

    with patch("app.core.database.AsyncSessionLocal", return_value=session):
        db = AsyncMock()
        with pytest.raises(IntegrationIsolationError, match="demo"):
            await seed_load_dispatched_legacy_state(db, tenant_id=53, load_id=1)
        db.commit.assert_not_called()


@pytest.mark.asyncio
async def test_asgi_test_bypass_rejects_demo_host(monkeypatch: pytest.MonkeyPatch) -> None:
    """TEST_BYPASS_AUTH + Host demo.truckerp.me blocked when strict isolation is on."""
    monkeypatch.setenv("ENVIRONMENT", "test")
    monkeypatch.setenv("TRUCKERP_DEV_PLAYGROUND", "0")
    monkeypatch.setenv("ALLOW_TENANT_RESOLUTION_SHORTCUTS", "true")
    monkeypatch.setenv("TEST_BYPASS_AUTH", "1")
    monkeypatch.delenv("TENANT_DATABASE_URL", raising=False)
    monkeypatch.delenv("ALEMBIC_TENANT_DATABASE_URL", raising=False)

    from httpx import ASGITransport, AsyncClient

    from app.main import app

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        r = await client.get("/api/v1/loads?page=1&size=1", headers={"host": "demo.truckerp.me"})
    assert r.status_code == 403
    body = r.json()
    assert body.get("code") == "INTEGRATION_ISOLATION_FORBIDDEN_TENANT"
    assert "Integration isolation" in str(body.get("detail"))


def test_pytest_session_exits_when_tenant_db_not_demo() -> None:
    env = os.environ.copy()
    env["TRUCKERP_TEST_ISOLATED"] = "1"
    env["ENVIRONMENT"] = "test"
    env["TENANT_DATABASE_URL"] = "postgresql://u:p@truckerp-test-db:5432/tenant_demo"
    env.pop("ALEMBIC_TENANT_DATABASE_URL", None)
    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "--collect-only",
            "-q",
            f"{__file__}::TestIntegrationDbGuardUnit::test_database_name_from_url_strips_path",
        ],
        env=env,
        capture_output=True,
        text=True,
        cwd=os.path.dirname(os.path.dirname(__file__)),
    )
    assert proc.returncode == 2
    assert "INTEGRATION ISOLATION GATE" in proc.stdout + proc.stderr
    assert "tenant_demo" in proc.stdout + proc.stderr


def test_temporary_check_database_drops_after_exception() -> None:
    admin = os.environ.get("POSTGRES_ADMIN_URL", "").strip()
    tenant = os.environ.get("TENANT_DATABASE_URL", "").strip()
    if not admin or "tenant_pytest" not in tenant:
        pytest.skip("POSTGRES_ADMIN_URL and TENANT_DATABASE_URL→tenant_pytest required (tools/run_tests.sh)")
    if os.environ.get("TRUCKERP_TEST_ISOLATED", "").strip().lower() not in {"1", "true", "yes"}:
        pytest.skip("TRUCKERP_TEST_ISOLATED=1 required")

    dropped_name: str | None = None
    try:
        with pytest.raises(RuntimeError, match="boom"):
            with temporary_check_database(admin_url=admin) as url:
                dropped_name = url.rsplit("/", 1)[-1]
                raise RuntimeError("boom")
    except psycopg2.OperationalError as exc:
        pytest.skip(f"Postgres not reachable from host: {exc}")

    assert dropped_name and dropped_name.startswith("tmp_check_")
    from urllib.parse import urlparse, urlunparse

    p = urlparse(admin)
    admin_pg = urlunparse(p._replace(path="/postgres"))
    conn = psycopg2.connect(admin_pg)
    conn.autocommit = True
    cur = conn.cursor()
    cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (dropped_name,))
    assert cur.fetchone() is None
    cur.close()
    conn.close()

