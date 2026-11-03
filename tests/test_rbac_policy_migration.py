"""RBAC policy tables migrate on a disposable tmp_check database (never tenant_demo)."""

from __future__ import annotations

import os
import subprocess

import pytest
from sqlalchemy import create_engine, inspect, text

from app.core.integration_db_guard import dev_playground_enabled
from tests.support.integration_isolation import temporary_check_database

pytestmark = pytest.mark.skipif(
    not dev_playground_enabled(),
    reason="requires TRUCKERP_DEV_PLAYGROUND=1 and POSTGRES_ADMIN_URL",
)


def _sync_url(async_url: str) -> str:
    return async_url.replace("postgresql+asyncpg://", "postgresql://", 1)


def test_rbac_policy_foundation_migration_on_disposable_db() -> None:
    admin = (os.environ.get("POSTGRES_ADMIN_URL") or "").strip()
    if not admin:
        pytest.skip("POSTGRES_ADMIN_URL required")

    with temporary_check_database(admin_url=admin) as tenant_url:
        env = os.environ.copy()
        env["ALEMBIC_TENANT_DATABASE_URL"] = tenant_url.replace(
            "postgresql://", "postgresql+asyncpg://", 1
        )
        env["TENANT_DATABASE_URL"] = env["ALEMBIC_TENANT_DATABASE_URL"]
        result = subprocess.run(
            [
                "alembic",
                "-c",
                "alembic_tenant.ini",
                "upgrade",
                "rbac_policy_foundation_fmp",
            ],
            cwd="/home/admin/trucking_erp",
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 0, result.stderr or result.stdout

        engine = create_engine(_sync_url(tenant_url))
        try:
            insp = inspect(engine)
            tables = {
                "rbac_policies",
                "rbac_policy_cells",
                "rbac_member_policies",
                "rbac_member_limits",
            }
            assert tables.issubset(set(insp.get_table_names()))
            with engine.connect() as conn:
                current = conn.execute(text("SELECT version_num FROM alembic_version")).scalar()
                assert current == "rbac_policy_foundation_fmp"
        finally:
            engine.dispose()
