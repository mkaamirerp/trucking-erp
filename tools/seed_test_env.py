#!/usr/bin/env python3
"""Seed the throwaway test Postgres (run by tools/run_tests.sh only): builds it from empty (alembic upgrade head) and creates tenant 'pytest'/tenant_pytest."""
from __future__ import annotations

import asyncio
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


async def main() -> int:
    from app.core.integration_db_guard import assert_isolated_test_environment

    assert_isolated_test_environment()
    if os.environ.get("TRUCKERP_TEST_ISOLATED") != "1":
        print("refusing: TRUCKERP_TEST_ISOLATED is not set", file=sys.stderr)
        return 2

    # Build the Platform schema from empty with the canonical command (no copied schema, no stamp).
    subprocess.run(["alembic", "-c", "alembic_platform.ini", "upgrade", "head"], check=True, stdout=subprocess.DEVNULL)
    # ... and load the reference data exactly like a real install does (tools/platform_install.sh).
    subprocess.run([sys.executable, "-m", "app.scripts.seed_platform_reference"], check=True, stdout=subprocess.DEVNULL)

    from sqlalchemy import select

    from app.core.config import settings
    from app.core.database import AsyncSessionLocal
    from app.models.platform import PlatformSubscription, PlatformTenant, SubscriptionPlan, SubscriptionStatus
    from app.services.tenant_provisioning import _create_database_if_not_exists, _run_tenant_migrations

    admin_url = os.environ["POSTGRES_ADMIN_URL"]
    tenant_url = os.environ["TENANT_DATABASE_URL"]
    await _create_database_if_not_exists(admin_url, "tenant_pytest")
    await _run_tenant_migrations(tenant_url, settings.tenant_alembic_target_rev)

    async with AsyncSessionLocal() as db:
        if await db.scalar(select(PlatformTenant).where(PlatformTenant.slug == "pytest")) is None:
            db.add(
                PlatformTenant(
                    name="Pytest Throwaway Co",
                    slug="pytest",
                    status="ACTIVE",
                    db_name="tenant_pytest",
                    db_status="READY",
                    tenant_auth_mode="tenant",
                    country_code="US",
                )
            )
            await db.commit()
        # Feature gates (admin tools, people documents, onboarding) need an active subscription on the tenant.
        tenant = await db.scalar(select(PlatformTenant).where(PlatformTenant.slug == "pytest"))
        if await db.scalar(select(PlatformSubscription).where(PlatformSubscription.tenant_id == tenant.id)) is None:
            db.add(
                PlatformSubscription(
                    tenant_id=tenant.id,
                    plan=SubscriptionPlan.TRIAL.value,
                    status=SubscriptionStatus.TRIAL_ACTIVE.value,
                )
            )
            await db.commit()
    print("test env seeded: platform_test + tenant pytest/tenant_pytest", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
