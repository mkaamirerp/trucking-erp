#!/usr/bin/env python3
"""
One-off script to set a user's password (no "forgot password" flow in app).

Which password is changed depends on who the user is:
  * company user (tenant-mode company): pass the company slug. The password is set in that company's own
    database (tenant_users.password_hash, found by email + slug) and its sessions are invalidated.
    platform_users is never touched for a tenant-mode company.
  * platform admin: no slug. platform_users.password_hash is set, only if the email is in platform_admins.
  Anything else is refused.

Usage (inside the API container, env from /run/secrets/truckerp.env):
  RESET_PASSWORD_EMAIL=owner@example.com RESET_PASSWORD_TENANT_SLUG=acme RESET_PASSWORD_NEW='...' \
      python tools/reset_platform_password.py
  # or: python tools/reset_platform_password.py owner@example.com acme   (password prompted)
  # platform admin: RESET_PASSWORD_EMAIL=admin@example.com python tools/reset_platform_password.py
"""
from __future__ import annotations

import asyncio
import getpass
import os
import sys

TENANT_USER_UPDATE_SQL = (
    "UPDATE tenant_users SET password_hash = :h, session_version = session_version + 1, "
    "password_reset_token_hash = NULL, password_reset_expires_at = NULL, updated_at = now() "
    "WHERE email_norm = :e"
)


class ResetRefused(Exception):
    pass


def decide_target(*, slug: str | None, tenant_auth_mode: str | None, is_platform_admin: bool) -> str:
    """Return 'tenant_users' or 'platform_users', or raise ResetRefused."""
    if slug:
        if tenant_auth_mode is None:
            raise ResetRefused(f"company not found: {slug}")
        if tenant_auth_mode != "tenant":
            raise ResetRefused(
                f"company {slug} is not tenant-mode (tenant_auth_mode={tenant_auth_mode}); "
                "this tool only resets company passwords in the company database"
            )
        return "tenant_users"
    if is_platform_admin:
        return "platform_users"
    raise ResetRefused("not a platform admin: pass the company slug to reset a company user's password")


def set_tenant_user_password(conn, email_norm: str, password_hash: str) -> int:
    """Sync-or-async-agnostic statement runner for tests: executes on a sync SQLAlchemy connection."""
    from sqlalchemy import text

    # sqlite (tests) has no now(); keep the statement portable
    sql = TENANT_USER_UPDATE_SQL
    if conn.dialect.name != "postgresql":
        sql = sql.replace("now()", "CURRENT_TIMESTAMP")
    return conn.execute(text(sql), {"h": password_hash, "e": email_norm}).rowcount


async def main() -> int:
    email = (os.environ.get("RESET_PASSWORD_EMAIL") or (sys.argv[1] if len(sys.argv) > 1 else "")).strip().lower()
    slug = (os.environ.get("RESET_PASSWORD_TENANT_SLUG") or (sys.argv[2] if len(sys.argv) > 2 else "")).strip().lower() or None
    if not email:
        print("Usage: RESET_PASSWORD_EMAIL=user@example.com [RESET_PASSWORD_TENANT_SLUG=slug] python tools/reset_platform_password.py", file=sys.stderr)
        print("   or: python tools/reset_platform_password.py user@example.com [slug]", file=sys.stderr)
        return 1

    password = os.environ.get("RESET_PASSWORD_NEW")
    if not password:
        password = getpass.getpass("New password: ")
    if not password.strip():
        print("Password cannot be empty", file=sys.stderr)
        return 1

    from sqlalchemy import select, update
    from sqlalchemy.ext.asyncio import create_async_engine

    from app.core.config import settings
    from app.core.database import AsyncSessionLocal
    from app.core.db_url import to_async_pg_url
    from app.models.platform import PlatformTenant, PlatformUser
    from app.models.platform_admin import PlatformAdmin
    from app.services.tenant_provisioning import _build_tenant_db_url, _sanitize_db_name
    from app.utils.password import hash_password

    pw_hash = hash_password(password)
    async with AsyncSessionLocal() as session:
        tenant = None
        if slug:
            tenant = (await session.execute(select(PlatformTenant).where(PlatformTenant.slug == slug).limit(1))).scalar_one_or_none()
        is_admin = False
        if not slug:
            is_admin = (
                await session.execute(select(PlatformAdmin.id).where(PlatformAdmin.email == email).limit(1))
            ).first() is not None
        try:
            target = decide_target(
                slug=slug,
                tenant_auth_mode=(tenant.tenant_auth_mode if tenant else None),
                is_platform_admin=is_admin,
            )
        except ResetRefused as exc:
            print(f"Refused: {exc}", file=sys.stderr)
            return 1

        if target == "platform_users":
            result = await session.execute(
                update(PlatformUser).where(PlatformUser.email == email).values(password_hash=pw_hash)
            )
            if result.rowcount == 0:
                print(f"No platform user found with email: {email}", file=sys.stderr)
                return 1
            await session.commit()
            print(f"Platform admin password updated for {email}")
            return 0

    admin_url = to_async_pg_url(settings.postgres_admin_url or settings.database_url)
    from urllib.parse import urlparse

    parsed = urlparse(admin_url)
    user = settings.tenant_db_app_user or parsed.username
    pwd = settings.tenant_db_app_password or parsed.password
    db_name = tenant.db_name or f"tenant_{_sanitize_db_name(tenant.slug)}"
    engine = create_async_engine(to_async_pg_url(_build_tenant_db_url(admin_url, db_name, user, pwd)))
    try:
        async with engine.begin() as conn:
            rowcount = await conn.run_sync(lambda sync_conn: set_tenant_user_password(sync_conn, email, pw_hash))
    finally:
        await engine.dispose()
    if rowcount == 0:
        print(f"No user {email} in company {slug}", file=sys.stderr)
        return 1
    print(f"Company password updated for {email} in {slug} ({db_name}); sessions invalidated")
    return 0


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    exit(asyncio.run(main()))
