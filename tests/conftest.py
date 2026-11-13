"""Pytest fixtures for integration tests (signup → dashboard flow)."""
from __future__ import annotations

import os

# Before Settings() is imported: force safe test env + shortcuts (matches app.core.config policy).
# Do not use setdefault: docker/CI often preloads truckerp.env with ENVIRONMENT=production; setdefault
# would leave production and break TEST_BYPASS_AUTH platform tenant lookup in middleware.
os.environ["ENVIRONMENT"] = "test"
os.environ["ALLOW_TENANT_RESOLUTION_SHORTCUTS"] = "true"
# Database tests run only via tools/run_tests.sh (throwaway Postgres, TRUCKERP_TEST_ISOLATED=1); never defaulted here.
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


@pytest.fixture(autouse=True)
def _reset_casbin_load_pilot_between_tests():
    """Pilot enforcement stays off, and a cached enforcer cannot leak across tests."""
    from app.authz.enforce import reset_pilot_policy_cache
    from app.core.config import settings

    reset_pilot_policy_cache()
    previous = settings.casbin_load_pilot_enforcement
    settings.casbin_load_pilot_enforcement = False
    yield
    reset_pilot_policy_cache()
    settings.casbin_load_pilot_enforcement = previous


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
