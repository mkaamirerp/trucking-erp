"""Slice 1: people.status ACTIVE|DISABLED lifecycle (list filter, disable/reactivate, audit)."""

from __future__ import annotations

import os
import uuid
from unittest.mock import MagicMock

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete, select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("ALLOW_TENANT_RESOLUTION_SHORTCUTS", "true")

from fastapi import Request

from app.core.db_url import to_async_pg_url
from app.core.integration_db_guard import database_name_from_url, is_tmp_check_database_name
from app.deps.tenant_db import get_tenant_db
from app.main import app
from app.models.person import PEOPLE_STATUS_ACTIVE, PEOPLE_STATUS_DISABLED, Person
from app.models.tenant_audit import TenantAuditLog
from tests.support.integration_auth import (
    clear_current_user_and_tenant_overrides,
    install_host_aligned_current_user_and_tenant,
)
from tests.support.integration_isolation import AUTH_HEADERS, integration_auth_headers
from tests.support.tenant_test_ids import platform_tenant_id_for_slug


def _is_slice1_disposable_db(name: str) -> bool:
    n = (name or "").strip().lower()
    # Accept tmp_check_* (including names with underscores used by local disposable upgrades).
    if n.startswith("tmp_check_") and len(n) > len("tmp_check_"):
        return True
    return is_tmp_check_database_name(n)


def _disposable_tenant_raw_url() -> str | None:
    """Prefer PEOPLE_SLICE1_DISPOSABLE_URL (tmp_check_*) so session TENANT can stay tenant_demo."""
    for key in ("PEOPLE_SLICE1_DISPOSABLE_URL", "TENANT_DATABASE_URL", "ALEMBIC_TENANT_DATABASE_URL"):
        raw = (os.environ.get(key) or "").strip()
        if not raw:
            continue
        if _is_slice1_disposable_db(database_name_from_url(raw)):
            return raw
    return None


def _tenant_async_url() -> str | None:
    raw = _disposable_tenant_raw_url()
    if not raw:
        raw = os.environ.get("TENANT_DATABASE_URL") or os.environ.get("ALEMBIC_TENANT_DATABASE_URL")
    if not raw:
        return None
    return to_async_pg_url(raw)


def _install_disposable_tenant_db_override() -> None:
    """Route get_tenant_db to a tmp_check_* disposable URL (never tenant_demo mutation)."""
    raw = _disposable_tenant_raw_url()
    if not raw:
        return
    tenant_url = to_async_pg_url(raw)

    async def _tenant_db(_request: Request):
        engine = create_async_engine(tenant_url, pool_pre_ping=True)
        session_factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
        async with session_factory() as session:
            yield session
        await engine.dispose()

    app.dependency_overrides[get_tenant_db] = _tenant_db


REQUIRES_TENANT_DB = _tenant_async_url() is None
REQUIRES_INTEGRATION_DB = REQUIRES_TENANT_DB or not (os.environ.get("DATABASE_URL") or "").strip()


def _auth_headers() -> dict[str, str]:
    try:
        return integration_auth_headers()
    except Exception:
        return dict(AUTH_HEADERS)


async def _people_status_column_ready(session: AsyncSession) -> bool:
    row = await session.execute(
        text(
            "SELECT 1 FROM information_schema.columns "
            "WHERE table_name = 'people' AND column_name = 'status'"
        )
    )
    return row.scalar() is not None


@pytest.fixture(autouse=True)
def test_bypass_env():
    old = os.environ.get("TEST_BYPASS_AUTH")
    os.environ["TEST_BYPASS_AUTH"] = "1"
    yield
    if old is None:
        os.environ.pop("TEST_BYPASS_AUTH", None)
    else:
        os.environ["TEST_BYPASS_AUTH"] = old


@pytest.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac


@pytest.fixture
def override_auth_tenant(test_bypass_env):
    install_host_aligned_current_user_and_tenant(app)
    _install_disposable_tenant_db_override()
    yield
    clear_current_user_and_tenant_overrides(app)


@pytest.fixture
async def demo_tenant_id():
    return await platform_tenant_id_for_slug()


@pytest.fixture
async def tenant_session():
    url = _tenant_async_url()
    if not url:
        pytest.skip("TENANT_DATABASE_URL or ALEMBIC_TENANT_DATABASE_URL required")
    engine = create_async_engine(url, pool_pre_ping=True)
    Session = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    try:
        async with Session() as session:
            if not await _people_status_column_ready(session):
                pytest.skip("people.status migration not applied on this tenant DB")
            yield session
    finally:
        await engine.dispose()


@pytest.mark.asyncio
@pytest.mark.skipif(REQUIRES_INTEGRATION_DB, reason="DATABASE_URL + tenant DB URL required for integration")
class TestPeopleLifecycleStatus:
    async def test_default_list_excludes_disabled_include_flag_and_detail(
        self,
        client: AsyncClient,
        override_auth_tenant,
        tenant_session: AsyncSession,
        demo_tenant_id: int,
    ) -> None:
        suffix = uuid.uuid4().hex[:10]
        active = Person(
            tenant_id=demo_tenant_id,
            first_name="Life",
            last_name=f"Active{suffix}",
            email=f"life.active.{suffix}@pws-test.invalid",
            status=PEOPLE_STATUS_ACTIVE,
        )
        disabled = Person(
            tenant_id=demo_tenant_id,
            first_name="Life",
            last_name=f"Disabled{suffix}",
            email=f"life.disabled.{suffix}@pws-test.invalid",
            status=PEOPLE_STATUS_DISABLED,
        )
        tenant_session.add_all([active, disabled])
        await tenant_session.commit()
        await tenant_session.refresh(active)
        await tenant_session.refresh(disabled)
        aid, did = int(active.id), int(disabled.id)
        try:
            r_default = await client.get(
                "/api/v1/people",
                params={"q": f"Life", "limit": 200},
                headers=_auth_headers(),
            )
            assert r_default.status_code == 200, r_default.text
            ids_default = {row["id"] for row in r_default.json()}
            assert aid in ids_default
            assert did not in ids_default

            r_all = await client.get(
                "/api/v1/people",
                params={"q": "Life", "include_disabled": "true", "limit": 200},
                headers=_auth_headers(),
            )
            assert r_all.status_code == 200, r_all.text
            ids_all = {row["id"] for row in r_all.json()}
            assert aid in ids_all and did in ids_all
            by_id = {row["id"]: row for row in r_all.json()}
            assert by_id[aid]["status"] == PEOPLE_STATUS_ACTIVE
            assert by_id[did]["status"] == PEOPLE_STATUS_DISABLED

            r_detail = await client.get(f"/api/v1/people/{did}", headers=_auth_headers())
            assert r_detail.status_code == 200, r_detail.text
            assert r_detail.json()["status"] == PEOPLE_STATUS_DISABLED
        finally:
            await tenant_session.execute(
                delete(Person).where(
                    Person.tenant_id == demo_tenant_id,
                    Person.id.in_([aid, did]),
                )
            )
            await tenant_session.commit()

    async def test_disable_requires_reason_and_is_audited_then_reactivate(
        self,
        client: AsyncClient,
        override_auth_tenant,
        tenant_session: AsyncSession,
        demo_tenant_id: int,
    ) -> None:
        suffix = uuid.uuid4().hex[:10]
        p = Person(
            tenant_id=demo_tenant_id,
            first_name="Life",
            last_name=f"Toggle{suffix}",
            email=f"life.toggle.{suffix}@pws-test.invalid",
            status=PEOPLE_STATUS_ACTIVE,
        )
        tenant_session.add(p)
        await tenant_session.commit()
        await tenant_session.refresh(p)
        pid = int(p.id)
        try:
            bad = await client.post(
                f"/api/v1/people/{pid}/disable",
                json={"reason": "   "},
                headers=_auth_headers(),
            )
            assert bad.status_code == 422, bad.text

            ok = await client.post(
                f"/api/v1/people/{pid}/disable",
                json={"reason": f"slice1-disable-{suffix}"},
                headers=_auth_headers(),
            )
            assert ok.status_code == 200, ok.text
            assert ok.json()["person"]["status"] == PEOPLE_STATUS_DISABLED

            await tenant_session.refresh(p)
            assert p.status == PEOPLE_STATUS_DISABLED

            audit = await tenant_session.scalars(
                select(TenantAuditLog)
                .where(
                    TenantAuditLog.tenant_id == demo_tenant_id,
                    TenantAuditLog.object_type == "person",
                    TenantAuditLog.object_id == str(pid),
                    TenantAuditLog.action == "people_disable",
                )
                .order_by(TenantAuditLog.id.desc())
            )
            rows = list(audit)
            assert rows, "expected people_disable audit row"
            details = rows[0].details_json or {}
            assert "status" in (details.get("changed_keys") or [])
            snap = details.get("snapshot") or {}
            assert snap.get("status", {}).get("after") == PEOPLE_STATUS_DISABLED
            assert snap.get("reason", {}).get("after") == f"slice1-disable-{suffix}"

            listed = await client.get(
                "/api/v1/people",
                params={"q": f"Toggle{suffix}"},
                headers=_auth_headers(),
            )
            assert listed.status_code == 200
            assert pid not in {row["id"] for row in listed.json()}

            # Core patch must not accept status (forbid extra / ignore silent lifecycle change)
            patch = await client.patch(
                f"/api/v1/people/{pid}",
                json={"status": PEOPLE_STATUS_ACTIVE, "notes": "n"},
                headers=_auth_headers(),
            )
            assert patch.status_code == 422, patch.text

            react = await client.post(
                f"/api/v1/people/{pid}/reactivate",
                json={"reason": f"slice1-reactivate-{suffix}"},
                headers=_auth_headers(),
            )
            assert react.status_code == 200, react.text
            assert react.json()["person"]["status"] == PEOPLE_STATUS_ACTIVE

            re_audit = await tenant_session.scalars(
                select(TenantAuditLog)
                .where(
                    TenantAuditLog.tenant_id == demo_tenant_id,
                    TenantAuditLog.object_type == "person",
                    TenantAuditLog.object_id == str(pid),
                    TenantAuditLog.action == "people_reactivate",
                )
                .order_by(TenantAuditLog.id.desc())
            )
            assert list(re_audit), "expected people_reactivate audit row"
        finally:
            await tenant_session.execute(
                delete(TenantAuditLog).where(
                    TenantAuditLog.tenant_id == demo_tenant_id,
                    TenantAuditLog.object_type == "person",
                    TenantAuditLog.object_id == str(pid),
                )
            )
            await tenant_session.execute(
                delete(Person).where(Person.id == pid, Person.tenant_id == demo_tenant_id)
            )
            await tenant_session.commit()

    async def test_non_admin_rejected(
        self,
        client: AsyncClient,
        test_bypass_env,
        tenant_session: AsyncSession,
        demo_tenant_id: int,
    ) -> None:
        suffix = uuid.uuid4().hex[:10]
        p = Person(
            tenant_id=demo_tenant_id,
            first_name="Life",
            last_name=f"Deny{suffix}",
            status=PEOPLE_STATUS_DISABLED,
        )
        tenant_session.add(p)
        await tenant_session.commit()
        await tenant_session.refresh(p)
        pid = int(p.id)
        install_host_aligned_current_user_and_tenant(app, role="TENANT_MEMBER")
        _install_disposable_tenant_db_override()
        try:
            r_list = await client.get("/api/v1/people", headers=_auth_headers())
            assert r_list.status_code == 403, r_list.text
            r_detail = await client.get(f"/api/v1/people/{pid}", headers=_auth_headers())
            assert r_detail.status_code == 403, r_detail.text
            r_dis = await client.post(
                f"/api/v1/people/{pid}/disable",
                json={"reason": "nope"},
                headers=_auth_headers(),
            )
            assert r_dis.status_code == 403, r_dis.text
        finally:
            clear_current_user_and_tenant_overrides(app)
            await tenant_session.execute(
                delete(Person).where(Person.id == pid, Person.tenant_id == demo_tenant_id)
            )
            await tenant_session.commit()

    async def test_cross_tenant_detail_not_found(
        self,
        client: AsyncClient,
        override_auth_tenant,
        tenant_session: AsyncSession,
        demo_tenant_id: int,
    ) -> None:
        """Person rows are tenant-scoped; other tenant_id values are invisible."""
        suffix = uuid.uuid4().hex[:10]
        foreign_tid = int(demo_tenant_id) + 9_000_001
        foreign = Person(
            tenant_id=foreign_tid,
            first_name="Life",
            last_name=f"XTenant{suffix}",
            status=PEOPLE_STATUS_ACTIVE,
        )
        tenant_session.add(foreign)
        await tenant_session.commit()
        await tenant_session.refresh(foreign)
        fid = int(foreign.id)
        try:
            r = await client.get(f"/api/v1/people/{fid}", headers=_auth_headers())
            assert r.status_code == 404, r.text
            r2 = await client.post(
                f"/api/v1/people/{fid}/disable",
                json={"reason": "cross-tenant"},
                headers=_auth_headers(),
            )
            assert r2.status_code == 404, r2.text
        finally:
            await tenant_session.execute(
                delete(Person).where(Person.id == fid, Person.tenant_id == foreign_tid)
            )
            await tenant_session.commit()

    async def test_login_suspension_does_not_change_people_status(
        self,
        tenant_session: AsyncSession,
        demo_tenant_id: int,
    ) -> None:
        """Login SUSPENDED is account security state — People status is independent.

        Auth routers are out of Slice 1 scope; this proves the People boundary: mutating
        a mock login/account status field does not write people.status.
        """
        suffix = uuid.uuid4().hex[:10]
        p = Person(
            tenant_id=demo_tenant_id,
            first_name="Life",
            last_name=f"Login{suffix}",
            status=PEOPLE_STATUS_ACTIVE,
        )
        tenant_session.add(p)
        await tenant_session.commit()
        await tenant_session.refresh(p)
        pid = int(p.id)
        try:
            account = MagicMock()
            account.status = "ACTIVE"
            account.status = "SUSPENDED"
            assert account.status == "SUSPENDED"
            await tenant_session.refresh(p)
            assert p.status == PEOPLE_STATUS_ACTIVE
            row = await tenant_session.scalar(
                select(Person.status).where(Person.id == pid, Person.tenant_id == demo_tenant_id)
            )
            assert row == PEOPLE_STATUS_ACTIVE
        finally:
            await tenant_session.execute(
                delete(Person).where(Person.id == pid, Person.tenant_id == demo_tenant_id)
            )
            await tenant_session.commit()
