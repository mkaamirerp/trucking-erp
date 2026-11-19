"""Pytest fixtures for integration tests (signup → dashboard flow)."""
from __future__ import annotations

import os

# Before Settings() is imported: force safe test env + shortcuts (matches app.core.config policy).
# Do not use setdefault: docker/CI often preloads truckerp.env with ENVIRONMENT=production; setdefault
# would leave production and break TEST_BYPASS_AUTH platform tenant lookup in middleware.
os.environ["ENVIRONMENT"] = "test"
os.environ["ALLOW_TENANT_RESOLUTION_SHORTCUTS"] = "true"
# Database tests run only via tools/run_tests.sh: demo mode (TRUCKERP_TEST_TARGET=demo, default) or --throwaway
# (disposable Postgres, TRUCKERP_TEST_ISOLATED=1); never defaulted here.
# Settings() validates DATABASE_URL at import; many unit tests import app modules without a real DB.
if not os.environ.get("DATABASE_URL"):
    os.environ["DATABASE_URL"] = "postgresql://test:test@db.example.invalid:5432/test"
if not os.environ.get("JWT_SECRET"):
    os.environ["JWT_SECRET"] = "test-only-jwt-secret-not-for-production"

import pytest

# Skip signup-to-dashboard flow tests if no database (CI may run without Postgres)
REQUIRES_DB = not os.environ.get("DATABASE_URL")


def pytest_sessionstart(session):  # noqa: ARG001
    """Fail loudly if playground / tenant URL env is wrong."""
    from tests.support.integration_isolation import (
        IntegrationIsolationError,
        assert_tenant_database_url_allowed,
        assert_test_platform_database_url_allowed,
        pytest_enforce_dev_playground_and_tenant_demo,
        pytest_enforce_platform_database_env,
        pytest_enforce_tenant_database_env,
    )

    try:
        from app.core.integration_db_guard import assert_isolated_test_environment

        assert_isolated_test_environment()  # first, and in every mode: never reach a real database
        if os.environ.get("DISPATCH_S0_AUTHZ_PYTEST") == "1":
            assert_test_platform_database_url_allowed(
                os.environ.get("DATABASE_URL"), context="dispatch_s0_authz_pytest:DATABASE_URL"
            )
            raw = os.environ.get("TENANT_DATABASE_URL") or os.environ.get("ALEMBIC_TENANT_DATABASE_URL")
            if raw:
                assert_tenant_database_url_allowed(raw, context="dispatch_s0_authz_pytest")
            return
        pytest_enforce_dev_playground_and_tenant_demo()
        pytest_enforce_platform_database_env()
        pytest_enforce_tenant_database_env()
    except IntegrationIsolationError as exc:
        pytest.exit(f"INTEGRATION ISOLATION GATE: {exc}", returncode=2)


# ---- Demo mode (tools/run_tests.sh default): tests run on the demo company as the dev admin account. ----------------
# Owner rules: (1) never destructive on demo: DROP / TRUNCATE / ALTER / CREATE TABLE|INDEX|DATABASE, DELETE without
# WHERE, any write to a platform_* table; (2) tests that step migrations, create/drop databases or fake companies are
# listed and skipped (they run with `tools/run_tests.sh --throwaway`); (3) tests that create data clean up or use TEST-.

import re as _re

_DEMO_SQL_BLOCK = _re.compile(
    r"^\s*(?:"
    r"DROP\s+|TRUNCATE\b|ALTER\s+(?:TABLE|DATABASE|SCHEMA|INDEX|SEQUENCE)\b|"
    r"CREATE\s+(?:TABLE|INDEX|UNIQUE\s+INDEX|DATABASE|SCHEMA|EXTENSION)\b"
    r")",
    _re.IGNORECASE,
)
_DEMO_SQL_PLATFORM_WRITE = _re.compile(
    r"^\s*(?:INSERT\s+INTO|UPDATE|DELETE\s+FROM)\s+\"?(?:public\.)?\"?platform_", _re.IGNORECASE
)
_DEMO_SQL_MASS_DELETE = _re.compile(r"^\s*DELETE\s+FROM\s+\S+\s*;?\s*$", _re.IGNORECASE)
_DEMO_SQL_MASS_UPDATE = _re.compile(
    r"^\s*UPDATE\s+\S+\s+SET\b(?:(?!\bWHERE\b).)*$", _re.IGNORECASE | _re.DOTALL
)

# (regex over the test file source, why it cannot run on demo)
_DEMO_UNSAFE_FILE_PATTERNS = (
    (r"\bdowngrade\b", "steps migrations backwards"),
    (r"temporary_check_database|CREATE DATABASE|DROP DATABASE|POSTGRES_ADMIN_URL", "creates or drops databases"),
    (r"_run_tenant_migrations|tenant_upgrade_|alembic_tenant\.ini|alembic_platform\.ini|ScriptDirectory", "runs or inspects migrations"),
    (r"reset_signup|dev_purge_loads_and_trips|\bTRUNCATE\b|DROP TABLE|DROP SCHEMA", "resets a company or drops tables"),
    (r"signup_flow|provision_integration_tenant|disposable_(?:tenant|platform|verification)|rbac_disposable", "creates throwaway companies"),
    (r"DISPATCH_S0_AUTHZ_PYTEST|platform_phase4c|integration_isolation_gate", "tests the throwaway-only isolation guard"),
    (r"custody_http|_first_driver_truck_trailer|_clear_open_memberships", "rewrites existing demo loads/trips and leaves terminals"),
)
_demo_skip_reasons: dict[str, str] = {}


def _demo_mode() -> bool:
    return (os.environ.get("TRUCKERP_TEST_TARGET") or "").strip().lower() == "demo"


def _install_demo_sql_guard() -> None:
    from sqlalchemy import event
    from sqlalchemy.engine import Engine

    from app.core.integration_db_guard import IntegrationIsolationError

    @event.listens_for(Engine, "before_cursor_execute")
    def _guard(conn, cursor, statement, parameters, context, executemany):  # noqa: ARG001
        if _DEMO_SQL_BLOCK.match(statement):
            raise IntegrationIsolationError(f"demo mode refuses destructive SQL: {statement[:80]!r}")
        if _DEMO_SQL_PLATFORM_WRITE.match(statement):
            raise IntegrationIsolationError(f"demo mode refuses writes to platform tables: {statement[:80]!r}")
        if _DEMO_SQL_MASS_DELETE.match(statement):
            raise IntegrationIsolationError(f"demo mode refuses DELETE without WHERE: {statement[:80]!r}")
        if _DEMO_SQL_MASS_UPDATE.match(statement):
            raise IntegrationIsolationError(f"demo mode refuses UPDATE without WHERE: {statement[:80]!r}")


def pytest_configure(config):  # noqa: ARG001
    if _demo_mode():
        _install_demo_sql_guard()


def pytest_collection_modifyitems(config, items):  # noqa: ARG001
    if not _demo_mode():
        return
    cache: dict[str, str | None] = {}
    for item in items:
        path = str(item.fspath)
        if path not in cache:
            try:
                src = open(path, encoding="utf-8").read()
            except OSError:
                src = ""
            cache[path] = next((why for pat, why in _DEMO_UNSAFE_FILE_PATTERNS if _re.search(pat, src)), None)
        why = cache[path]
        if why:
            _demo_skip_reasons[path] = why
            item.add_marker(pytest.mark.skip(reason=f"not on demo ({why}); run tools/run_tests.sh --throwaway"))


def pytest_terminal_summary(terminalreporter):
    if _demo_mode() and _demo_skip_reasons:
        terminalreporter.section("tests skipped on demo (run with --throwaway)")
        for path, why in sorted(_demo_skip_reasons.items()):
            terminalreporter.write_line(f"{os.path.relpath(path)}: {why}")


@pytest.fixture(autouse=True)
def _reset_casbin_load_pilot_between_tests():
    """Pilot enforcement stays off, and a cached enforcer cannot leak across tests."""
    from app.authz.enforce import reset_pilot_policy_cache
    from app.core.config import settings

    reset_pilot_policy_cache()
    previous = settings.casbin_enforcement
    settings.casbin_enforcement = False
    yield
    reset_pilot_policy_cache()
    settings.casbin_enforcement = previous


@pytest.fixture(scope="module")
def app():
    """FastAPI app for TestClient (lazy import so skipped tests don't load Settings)."""
    from app.main import app as _app
    return _app


@pytest.fixture(scope="module")
def client(app):
    """TestClient for the app."""
    from fastapi.testclient import TestClient
    return TestClient(app)
