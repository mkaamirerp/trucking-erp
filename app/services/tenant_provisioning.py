from __future__ import annotations

import asyncio
import logging
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse, urlsplit, urlunsplit

from fastapi import HTTPException, status
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.services import text_normalize
from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.core.db_url import to_async_pg_url
from app.models.platform import PlatformTenant
from app.services.tenant_schema_validation import validate_tenant_schema_strict

PROJECT_ROOT = Path(__file__).resolve().parents[2]
logger = logging.getLogger(__name__)


async def provision_tenant_db(
    tenant_id: int,
    db: AsyncSession,
    *,
    activate: bool = True,
    creator_first_name: Optional[str] = None,
    creator_last_name: Optional[str] = None,
    creator_email: Optional[str] = None,
    creator_password_hash: Optional[str] = None,
    creator_address: Optional[dict] = None,
    creator_mobile_phone: Optional[str] = None,
    creator_work_phone: Optional[str] = None,
) -> PlatformTenant:
    raw_admin_url = settings.postgres_admin_url or settings.database_url
    admin_url = to_async_pg_url(raw_admin_url)
    if not admin_url:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="POSTGRES_ADMIN_URL is required for provisioning.",
        )

    app_user = settings.tenant_db_app_user
    app_pass = settings.tenant_db_app_password
    if not app_user or not app_pass:
        parsed_admin = urlparse(admin_url)
        admin_username = parsed_admin.username
        admin_password = parsed_admin.password
        if admin_username and admin_password:
            app_user = app_user or admin_username
            app_pass = app_pass or admin_password
    if not app_user or not app_pass:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Tenant DB app user credentials are required.",
        )

    # Use the session without starting a new transaction (caller may already have one open, e.g. verify_otp).
    tenant = (
        await db.execute(
            select(PlatformTenant).where(PlatformTenant.id == tenant_id).with_for_update()
        )
    ).scalar_one_or_none()
    if not tenant:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tenant not found")
    if tenant.db_status == "READY":
        if activate and tenant.status != "ACTIVE":
            tenant.status = "ACTIVE"
            if tenant.provisioned_at is None:
                tenant.provisioned_at = datetime.now(timezone.utc)
        tenant.db_last_error = None
        tenant.db_last_error_at = None
        return tenant
    if tenant.db_status == "PROVISIONING":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Provisioning already in progress")

    safe_slug = _sanitize_db_name(tenant.slug)
    if not safe_slug:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid tenant slug for DB name")
    db_name = f"tenant_{safe_slug}"
    parsed = urlparse(admin_url)

    tenant.db_status = "PROVISIONING"
    tenant.db_last_error = None
    tenant.db_last_error_at = None
    tenant.db_name = db_name
    tenant.db_host = parsed.hostname
    tenant.db_port = parsed.port
    tenant.db_user = app_user
    await db.flush()

    tenant_db_url = to_async_pg_url(_build_tenant_db_url(admin_url, db_name, app_user, app_pass))

    try:
        await _create_database_if_not_exists(admin_url, db_name)
        await _run_tenant_migrations(tenant_db_url, settings.tenant_alembic_target_rev)

        # Validate schema after migrations (fail-closed: catch migration conflicts/drift early)
        validate_tenant_schema_strict(tenant_db_url)

        await _reclaim_interrupted_setup_rows(tenant_db_url, int(tenant_id), db)

        await _seed_company_profile(tenant_db_url, int(tenant_id), tenant.name)
        await _seed_rbac_starter_policies(tenant_db_url, int(tenant_id))

        tenant_user_id: int | None = None
        if creator_email and creator_first_name is not None and creator_last_name is not None:
            tenant_user_id = await _seed_tenant_creator(
                tenant_db_url=tenant_db_url,
                tenant_id=tenant_id,
                first_name=creator_first_name or "",
                last_name=creator_last_name or "",
                email=creator_email,
                password_hash=creator_password_hash,
                address=creator_address,
                mobile_phone=creator_mobile_phone,
                work_phone=creator_work_phone,
            )
        owner_person_user_id: str | None = None
        if tenant_user_id is not None:
            owner_person_user_id = await _owner_person_user_id(tenant_db_url, int(tenant_id), creator_email)
        # Re-fetch tenant and set READY (same session; caller will commit)
        tenant = (
            await db.execute(
                select(PlatformTenant).where(PlatformTenant.id == tenant_id).with_for_update()
            )
        ).scalar_one()
        tenant.db_status = "READY"
        if owner_person_user_id and not tenant.owner_person_user_id:
            tenant.owner_person_user_id = owner_person_user_id
        if activate:
            tenant.status = "ACTIVE"
        tenant.db_last_error = None
        tenant.db_last_error_at = None
        tenant.provisioned_at = datetime.now(timezone.utc)
    except InterruptedSetupConflict as exc:
        tenant = (
            await db.execute(select(PlatformTenant).where(PlatformTenant.id == tenant_id).with_for_update())
        ).scalar_one()
        tenant.db_status = "ERROR"
        tenant.db_last_error = str(exc)
        tenant.db_last_error_at = datetime.now(timezone.utc)
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Workspace setup cannot reuse the existing company database: {exc}",
        ) from exc
    except ValueError as exc:
        if str(exc) == "people_email_taken":
            tenant = (
                await db.execute(
                    select(PlatformTenant).where(PlatformTenant.id == tenant_id).with_for_update()
                )
            ).scalar_one()
            tenant.db_status = "ERROR"
            tenant.db_last_error = str(exc)
            tenant.db_last_error_at = datetime.now(timezone.utc)
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Workspace setup failed: that email is already used by another person in this database.",
            ) from exc
        raise
    except Exception as exc:
        # Re-fetch and mark ERROR (same session; caller may commit or roll back)
        tenant = (
            await db.execute(
                select(PlatformTenant).where(PlatformTenant.id == tenant_id).with_for_update()
            )
        ).scalar_one()
        tenant.db_status = "ERROR"
        tenant.db_last_error = str(exc)
        tenant.db_last_error_at = datetime.now(timezone.utc)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Provisioning failed: {exc}")

    return tenant


async def _seed_tenant_creator(
    tenant_db_url: str,
    tenant_id: int,
    first_name: str,
    last_name: str,
    email: str,
    *,
    password_hash: str | None = None,
    session_version: int = 1,
    address: dict | None = None,
    mobile_phone: str | None = None,
    work_phone: str | None = None,
) -> int | None:
    """
    Insert the company owner as a people row and a tenant_users login (active admin, full access). No platform user
    exists for company people: the person is found by email. Idempotent: upserts the login; creates the person only if
    missing. Owner decision 2026-11-21 (docs/people/MASTER.md, person_roles): the owner's job role is DIRECTOR (the 9th
    code) and the owner's Employee ID is 300 (the first number of people_employee_number_seq; the next person gets 301).
    The login's workspace_role (TENANT_ADMIN) is the access shortcut, not a job role (People SoT plan §1–§2).
    Returns tenant_users.id, or None if email_norm is empty.
    """
    from app.utils.auth_identity import normalize_auth_email

    email_norm = normalize_auth_email(email)
    if not email_norm:
        return None

    engine = create_async_engine(to_async_pg_url(tenant_db_url))
    async with engine.begin() as conn:
        res = await conn.execute(
            text("SELECT id FROM people WHERE tenant_id = :tid AND lower(btrim(email)) = :enorm LIMIT 1"),
            {"tid": tenant_id, "enorm": email_norm},
        )
        person_id = res.scalar_one_or_none()
        if person_id is None:
            email_trim = (email or "").strip() or None
            # Raw SQL skips the before_flush listener, so the same FIELD_RULES are applied here.
            person, _ = text_normalize.normalize_row("people", {
                "first_name": first_name, "last_name": last_name, "email": email_trim,
                "street_address": (address or {}).get("street"), "city": (address or {}).get("city"),
                "region": (address or {}).get("region"), "postal_code": (address or {}).get("postal_code"),
                "country": (address or {}).get("country"),
            })
            try:
                result = await conn.execute(
                    text(
                        """
                        INSERT INTO people (
                            tenant_id, first_name, last_name, email, status,
                            created_at, updated_at, employee_number, employee_id_series,
                            street_address, city, region, postal_code, country,
                            mobile_phone, work_phone
                        )
                        VALUES (
                            :tenant_id, :first_name, :last_name, :email, 'ACTIVE',
                            now(), now(), 300, 'E',
                            :street_address, :city, :region, :postal_code, :country,
                            :mobile_phone, :work_phone
                        )
                        RETURNING id
                        """
                    ),
                    {
                        "tenant_id": tenant_id,
                        **person,
                        "mobile_phone": mobile_phone,
                        "work_phone": work_phone,
                    },
                )
                person_id = result.scalar_one()
                # the next person after the owner must get 301, even after a retried setup used up sequence values
                await conn.execute(
                    text(
                        "SELECT setval('people_employee_number_seq', "
                        "GREATEST((SELECT COALESCE(MAX(employee_number), 299) FROM people), 300), true)"
                    )
                )
            except IntegrityError as exc:
                if "uq_people_tenant_email_norm" in str(exc.orig or exc):
                    raise ValueError("people_email_taken") from exc
                raise

        await conn.execute(
            text(
                "INSERT INTO person_roles (tenant_id, person_id, role_code, is_primary, is_active) "
                "VALUES (:tenant_id, :person_id, 'DIRECTOR', true, true) ON CONFLICT DO NOTHING"
            ),
            {"tenant_id": tenant_id, "person_id": person_id},
        )

        tu_res = await conn.execute(
            text(
                """
                INSERT INTO tenant_users (
                    tenant_id, email_norm, password_hash, session_version,
                    status, workspace_status, workspace_role, person_id, created_at, updated_at
                )
                VALUES (
                    :tenant_id, :email_norm, :password_hash, :session_version,
                    'ACTIVE', 'active', 'TENANT_ADMIN', :person_id, now(), now()
                )
                ON CONFLICT (tenant_id, email_norm)
                DO UPDATE SET
                    password_hash = COALESCE(EXCLUDED.password_hash, tenant_users.password_hash),
                    session_version = EXCLUDED.session_version,
                    person_id = COALESCE(EXCLUDED.person_id, tenant_users.person_id),
                    workspace_status = 'active',
                    workspace_role = EXCLUDED.workspace_role,
                    updated_at = now()
                RETURNING id
                """
            ),
            {
                "tenant_id": tenant_id,
                "email_norm": email_norm,
                "password_hash": password_hash,
                "session_version": session_version,
                "person_id": person_id,
            },
        )
        tenant_user_id = int(tu_res.scalar_one())

    await engine.dispose()
    return tenant_user_id


async def _seed_company_profile(tenant_db_url: str, tenant_id: int, legal_name: str) -> None:
    """The company's profile row exists from provisioning (legal name = company name; everything else empty)."""
    engine = create_async_engine(to_async_pg_url(tenant_db_url))
    try:
        async with engine.begin() as conn:
            await conn.execute(
                text(
                    "INSERT INTO company_profile (tenant_id, legal_name) VALUES (:tid, :name) "
                    "ON CONFLICT (tenant_id) DO NOTHING"
                ),
                {"tid": tenant_id,
                 "name": text_normalize.normalize_row("company_profile", {"legal_name": legal_name})[0]["legal_name"]},
            )
    finally:
        await engine.dispose()


# Tables that provisioning itself fills for a new company (everything else belongs to the company's real work).
_PROVISIONING_SEED_TABLES = ("tenant_users", "person_roles", "people", "company_profile", "rbac_policy_cells", "rbac_policies")


class InterruptedSetupConflict(Exception):
    pass


async def _reclaim_interrupted_setup_rows(tenant_db_url: str, tenant_id: int, db: AsyncSession) -> int:
    """Make a retry after an interrupted setup safe.

    A company id comes from a sequence, so a setup that died after the company database was seeded but before the
    platform rows were committed leaves rows for an id that no registered company owns. On the retry the company has a
    NEW id and finds those rows in the (already existing) database. Rows of ids that are not registered companies and
    consist ONLY of what provisioning itself seeds (owner login, owner person + DIRECTOR role, company profile, starter policies) are
    removed. Anything else is refused with a clear error: the data of a registered company, or real business data,
    is never touched. Returns the number of stale company ids cleaned."""
    engine = create_async_engine(to_async_pg_url(tenant_db_url))
    try:
        async with engine.begin() as conn:
            stale: set[int] = set()
            for table in ("company_profile", "people", "tenant_users"):
                rows = await conn.execute(
                    text(f"SELECT DISTINCT tenant_id FROM {table} WHERE tenant_id <> :tid"), {"tid": tenant_id}
                )
                stale |= {int(r[0]) for r in rows}
            if not stale:
                return 0
            registered = (
                await db.execute(select(PlatformTenant.id).where(PlatformTenant.id.in_(stale)))
            ).scalars().all()
            if registered:
                raise InterruptedSetupConflict(
                    f"this database already holds data of registered company id(s) {sorted(registered)}; refusing to reuse it"
                )
            tenant_tables = [
                r[0]
                for r in await conn.execute(
                    text(
                        "SELECT table_name FROM information_schema.columns "
                        "WHERE table_schema = 'public' AND column_name = 'tenant_id' ORDER BY table_name"
                    )
                )
            ]
            for table in tenant_tables:
                if table in _PROVISIONING_SEED_TABLES:
                    continue
                n = (
                    await conn.execute(
                        text(f"SELECT count(*) FROM {table} WHERE tenant_id = ANY(:ids)"), {"ids": sorted(stale)}
                    )
                ).scalar_one()
                if n:
                    raise InterruptedSetupConflict(
                        f"leftover company id(s) {sorted(stale)} own {n} row(s) in {table}: real data, not provisioning residue"
                    )
            ids = sorted(stale)
            await conn.execute(
                text(
                    "DELETE FROM rbac_policy_cells WHERE policy_id IN (SELECT id FROM rbac_policies WHERE tenant_id = ANY(:ids))"
                ),
                {"ids": ids},
            )
            for table in ("rbac_policies", "tenant_users", "person_roles", "people", "company_profile"):
                await conn.execute(text(f"DELETE FROM {table} WHERE tenant_id = ANY(:ids)"), {"ids": ids})
            logger.warning("provisioning: removed residue of interrupted setup for company id(s) %s", ids)
            return len(ids)
    finally:
        await engine.dispose()


async def _seed_rbac_starter_policies(tenant_db_url: str, tenant_id: int) -> int:
    """Every new company gets the starter access policies (Admin, Dispatcher, ...) under ITS OWN tenant_id.
    Idempotent (retry-safe): existing policies are never changed. Returns the number of starter policies present."""

    def _run() -> int:
        from sqlalchemy import create_engine
        from sqlalchemy.orm import Session

        from app.authz.access_policies.seed import seed_system_policies
        from app.core.db_url import to_sync_pg_url

        engine = create_engine(to_sync_pg_url(tenant_db_url))
        try:
            with Session(engine) as session:
                ids = seed_system_policies(session, int(tenant_id))
                session.commit()
                return len(ids)
        finally:
            engine.dispose()

    return await asyncio.to_thread(_run)


async def _owner_person_user_id(tenant_db_url: str, tenant_id: int, email: str) -> str | None:
    """people.user_id (24-char external id) of the owner's person row in the company database (found by email)."""
    from app.utils.auth_identity import normalize_auth_email

    engine = create_async_engine(to_async_pg_url(tenant_db_url))
    try:
        async with engine.connect() as conn:
            res = await conn.execute(
                text("SELECT user_id FROM people WHERE tenant_id = :tid AND lower(btrim(email)) = :enorm LIMIT 1"),
                {"tid": tenant_id, "enorm": normalize_auth_email(email)},
            )
            value = res.scalar_one_or_none()
    finally:
        await engine.dispose()
    return str(value).strip() if value else None


async def _create_database_if_not_exists(admin_url: str, db_name: str) -> None:
    engine = create_async_engine(to_async_pg_url(admin_url), isolation_level="AUTOCOMMIT")
    async with engine.connect() as conn:
        try:
            await conn.execute(text(f'CREATE DATABASE "{db_name}"'))
        except Exception as exc:
            if "already exists" not in str(exc):
                raise
    await engine.dispose()


async def _run_tenant_migrations(tenant_db_url: str, target_rev: str) -> None:
    env = os.environ.copy()
    # Tenant Alembic env.py reads ONLY ALEMBIC_TENANT_DATABASE_URL.
    # Without this, signup provisioning may fail or migrate the wrong DB.
    env["ALEMBIC_TENANT_DATABASE_URL"] = tenant_db_url
    env["DATABASE_URL"] = tenant_db_url
    env["TENANT_DATABASE_URL"] = tenant_db_url
    cmd = ["python", "-m", "alembic", "-c", "alembic_tenant.ini", "upgrade", target_rev]
    proc = await asyncio.create_subprocess_exec(
        *cmd, cwd=str(PROJECT_ROOT), env=env, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
    )
    stdout, stderr = await proc.communicate()
    if proc.returncode != 0:
        raise RuntimeError(f"Alembic failed: {stderr.decode().strip() or stdout.decode().strip()}")


def _sanitize_db_name(slug: str) -> str:
    raw = (slug or "").strip().lower()
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,62}", raw):
        return ""
    name = raw.replace("-", "_")
    name = re.sub(r"[^a-z0-9_]", "", name)
    return name[:50]


def _build_tenant_db_url(admin_url: str, db_name: str, user: str, password: str) -> str:
    parsed = urlsplit(admin_url)
    if not parsed.hostname:
        raise ValueError("Invalid postgres admin URL")

    netloc = f"{user}:{password}@{parsed.hostname}"
    if parsed.port:
        netloc = f"{netloc}:{parsed.port}"
    return urlunsplit((parsed.scheme, netloc, f"/{db_name}", parsed.query, parsed.fragment))
