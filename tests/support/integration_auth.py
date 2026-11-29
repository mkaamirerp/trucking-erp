"""
FastAPI dependency_overrides for integration tests only.

What this does:
  • `install_host_aligned_*` — fake user + require_tenant track `request.state.tenant_id` from Host + TEST_BYPASS.
    Matches how entitlements use `CurrentUser.tenant_id` with the same workspace the middleware resolved.

What this does NOT do:
  • Replace JWT/session logic, RBAC, or subscription rules — it bypasses auth and must be paired with
    `TEST_BYPASS_AUTH=1`, `ENVIRONMENT=test`, and `ALLOW_TENANT_RESOLUTION_SHORTCUTS=true` where required.

Do not add helpers here that encode product behavior; keep overrides thin.
"""

from __future__ import annotations

import os
from collections.abc import AsyncGenerator
from typing import Any
from unittest.mock import MagicMock

from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.db_url import to_async_pg_url
from app.core.integration_db_guard import assert_integration_db_name_allowed, database_name_from_url
from app.deps.auth import get_current_user
from app.deps.tenant import require_tenant
from app.deps.tenant_db import get_tenant_db


def install_host_aligned_current_user_and_tenant(app: Any, *, role: str = "TENANT_ADMIN") -> None:
    """
    Overrides get_current_user + require_tenant for TEST_BYPASS + subdomain Host (e.g. pytest).

    Entitlement deps (admin_sensitive, email_inbox, …) read CurrentUser.tenant_id — it must match
    the subscription row for the same workspace as request.state.tenant_id.
    """

    async def _fake_current_user(request: Request) -> MagicMock:
        tid = getattr(request.state, "tenant_id", None)
        if tid is None:
            raise RuntimeError(
                "request.state.tenant_id missing — use TEST_BYPASS_AUTH=1 and a tenant Host header "
                "(e.g. pytest.truckerp.me)"
            )
        fake_user = MagicMock()
        # Demo mode (tools/run_tests.sh): act as the dev admin account, so audit rows name that account.
        actor_id = int(os.environ.get("TRUCKERP_TEST_ACTOR_MEMBER_ID") or 1)
        actor_email = os.environ.get("TRUCKERP_TEST_ACTOR_EMAIL") or "test@example.com"
        # Integer id: loads/audit_events.actor_user_id is BIGINT.
        fake_user.user_id = actor_id
        fake_user.email = actor_email
        fake_user.tenant_id = int(tid)
        fake_user.role = role
        # Admin onboarding routes (e.g. PersonApplication approve) persist reviewed_by / approved_by.
        fake_user.member_id = actor_id
        fake_user.tenant_user = None
        platform_user = MagicMock()
        platform_user.first_name = ""
        platform_user.last_name = ""
        fake_user.user = platform_user
        return fake_user

    def _tenant_from_request(request: Request) -> int:
        tid = getattr(request.state, "tenant_id", None)
        if tid is None:
            raise RuntimeError(
                "request.state.tenant_id missing — use TEST_BYPASS_AUTH=1 and a tenant Host header"
            )
        return int(tid)

    app.dependency_overrides[get_current_user] = _fake_current_user
    app.dependency_overrides[require_tenant] = _tenant_from_request


def install_mutable_tenant_current_user_and_tenant(
    app: Any,
    holder: dict[str, int],
    *,
    role: str = "TENANT_ADMIN",
    user_id: int | str | None = None,
    email: str = "test@example.com",
) -> None:
    """
    Same as host-aligned, but tenant id comes from holder[\"tenant_id\"] (cross-tenant isolation tests).

    Request Host should be the dedicated integration host (pytest); dependency layer may simulate
    a different workspace id.
    """

    async def _fake_current_user(request: Request) -> MagicMock:
        tid = int(holder["tenant_id"])
        fake_user = MagicMock()
        fake_user.user_id = int(os.environ.get("TRUCKERP_TEST_ACTOR_MEMBER_ID") or 1) if user_id is None else user_id
        fake_user.email = email
        fake_user.tenant_id = tid
        fake_user.role = role
        fake_user.member_id = int(os.environ.get("TRUCKERP_TEST_ACTOR_MEMBER_ID") or 1)
        fake_user.tenant_user = None
        platform_user = MagicMock()
        platform_user.first_name = ""
        platform_user.last_name = ""
        fake_user.user = platform_user
        return fake_user

    def _tenant_from_holder(request: Request) -> int:  # noqa: ARG001
        return int(holder["tenant_id"])

    app.dependency_overrides[get_current_user] = _fake_current_user
    app.dependency_overrides[require_tenant] = _tenant_from_holder


def install_integration_tenant_database_override(app: Any) -> None:
    """Route get_tenant_db to TENANT_DATABASE_URL when set (isolated integration DB)."""
    raw = os.environ.get("TENANT_DATABASE_URL") or os.environ.get("ALEMBIC_TENANT_DATABASE_URL")
    if not raw:
        return
    tenant_url = to_async_pg_url(raw)
    db_name = database_name_from_url(raw)
    assert_integration_db_name_allowed(db_name, context="integration_tenant_database_override")

    async def _tenant_db(_request: Request) -> AsyncGenerator[AsyncSession, None]:
        engine = create_async_engine(tenant_url, pool_pre_ping=True)
        session_factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
        async with session_factory() as session:
            yield session
        await engine.dispose()

    app.dependency_overrides[get_tenant_db] = _tenant_db


def clear_current_user_and_tenant_overrides(app: Any) -> None:
    app.dependency_overrides.pop(get_current_user, None)
    app.dependency_overrides.pop(require_tenant, None)
    app.dependency_overrides.pop(get_tenant_db, None)
