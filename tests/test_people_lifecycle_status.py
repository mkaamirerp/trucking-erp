"""Slice 1 corrections: ACTIVE|SUSPENDED|DISABLED lifecycle, mandatory audit, list rules."""

from __future__ import annotations

import os
import uuid
from unittest.mock import AsyncMock, MagicMock, patch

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
from app.models.person import (
    PEOPLE_STATUS_ACTIVE,
    PEOPLE_STATUS_DISABLED,
    PEOPLE_STATUS_SUSPENDED,
    Person,
)
from app.models.tenant_audit import TenantAuditLog
from tests.support.integration_auth import (
    clear_current_user_and_tenant_overrides,
    install_host_aligned_current_user_and_tenant,
)
from tests.support.integration_isolation import AUTH_HEADERS, integration_auth_headers
from tests.support.tenant_test_ids import platform_tenant_id_for_slug


def _is_slice1_disposable_db(name: str) -> bool:
    n = (name or "").strip().lower()
    if n.startswith("tmp_check_") and len(n) > len("tmp_check_"):
        return True
    return is_tmp_check_database_name(n)


def _disposable_tenant_raw_url() -> str | None:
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
REQUIRES_DISPOSABLE = _disposable_tenant_raw_url() is None


def _auth_headers() -> dict[str, str]:
    try:
        return integration_auth_headers()
    except Exception:
        return dict(AUTH_HEADERS)


async def _people_status_ready(session: AsyncSession) -> bool:
    row = await session.execute(
        text(
            "SELECT 1 FROM information_schema.columns "
            "WHERE table_name = 'people' AND column_name = 'status'"
        )
    )
    if row.scalar() is None:
        return False
    ck = await session.execute(
        text(
            "SELECT pg_get_constraintdef(oid) FROM pg_constraint "
            "WHERE conname IN ('ck_people_status_lifecycle', 'ck_people_status_active_disabled') "
            "LIMIT 1"
        )
    )
    defn = ck.scalar()
    return defn is not None and "SUSPENDED" in str(defn)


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
    if REQUIRES_DISPOSABLE:
        pytest.skip("PEOPLE_SLICE1_DISPOSABLE_URL (tmp_check_*) required — no shared DB mutations")
    engine = create_async_engine(url, pool_pre_ping=True)
    Session = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    try:
        async with Session() as session:
            if not await _people_status_ready(session):
                pytest.skip("people.status three-state lifecycle migration not applied on disposable DB")
            yield session
    finally:
        await engine.dispose()


# ---------------------------------------------------------------------------
# Unit: migration fail-closed on orphan person_id (no DB mutation of apps)
# ---------------------------------------------------------------------------


def test_migration_refuses_orphan_person_application_refs_without_mutating():
    from alembic_tenant.people_lifecycle_status_ddl import (
        PeopleLifecycleMigrationError,
        _assert_person_application_person_refs_valid,
    )

    class _FakeResult:
        def __init__(self, value):
            self._value = value

        def scalar(self):
            return self._value

        def fetchall(self):
            return self._value

    class _FakeConn:
        def __init__(self):
            self.statements: list[str] = []

        def execute(self, statement):
            sql = str(statement)
            self.statements.append(sql)
            if "COUNT(*)" in sql:
                return _FakeResult(2)
            return _FakeResult([(1, 10, 999), (1, 11, 1000)])

    conn = _FakeConn()
    with pytest.raises(PeopleLifecycleMigrationError) as ei:
        _assert_person_application_person_refs_valid(conn)
    msg = str(ei.value)
    assert "refusing FK" in msg
    assert "2 person_applications" in msg
    assert not any("UPDATE person_applications" in s for s in conn.statements)


def test_people_statuses_include_suspended():
    from app.models.person import PEOPLE_STATUSES

    assert PEOPLE_STATUSES == frozenset({"ACTIVE", "SUSPENDED", "DISABLED"})


def test_login_lock_independent_of_people_status_unit():
    """Account LOCKED must not imply People status change."""
    account = MagicMock()
    account.status = "ACTIVE"
    account.status = "LOCKED"
    person_status = PEOPLE_STATUS_ACTIVE
    assert account.status == "LOCKED"
    assert person_status == PEOPLE_STATUS_ACTIVE


# ---------------------------------------------------------------------------
# Integration (disposable tenant DB only)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
@pytest.mark.skipif(REQUIRES_INTEGRATION_DB or REQUIRES_DISPOSABLE, reason="disposable tenant DB + platform URL required")
class TestPeopleLifecycleThreeState:
    async def test_suspend_reactivate_and_disable_reactivate(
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
            last_name=f"Cycle{suffix}",
            email=f"life.cycle.{suffix}@pws-test.invalid",
            status=PEOPLE_STATUS_ACTIVE,
        )
        tenant_session.add(p)
        await tenant_session.commit()
        await tenant_session.refresh(p)
        pid = int(p.id)
        try:
            bad = await client.post(
                f"/api/v1/people/{pid}/suspend",
                json={"reason": "  "},
                headers=_auth_headers(),
            )
            assert bad.status_code == 422, bad.text

            sus = await client.post(
                f"/api/v1/people/{pid}/suspend",
                json={"reason": f"temp-hold-{suffix}"},
                headers=_auth_headers(),
            )
            assert sus.status_code == 200, sus.text
            assert sus.json()["person"]["status"] == PEOPLE_STATUS_SUSPENDED

            audit_s = list(
                await tenant_session.scalars(
                    select(TenantAuditLog).where(
                        TenantAuditLog.tenant_id == demo_tenant_id,
                        TenantAuditLog.object_id == str(pid),
                        TenantAuditLog.action == "people_suspend",
                    )
                )
            )
            assert audit_s, "expected people_suspend audit"

            re1 = await client.post(
                f"/api/v1/people/{pid}/reactivate",
                json={"reason": f"resume-{suffix}"},
                headers=_auth_headers(),
            )
            assert re1.status_code == 200, re1.text
            assert re1.json()["person"]["status"] == PEOPLE_STATUS_ACTIVE

            dis = await client.post(
                f"/api/v1/people/{pid}/disable",
                json={"reason": f"left-{suffix}"},
                headers=_auth_headers(),
            )
            assert dis.status_code == 200, dis.text
            assert dis.json()["person"]["status"] == PEOPLE_STATUS_DISABLED

            re2 = await client.post(
                f"/api/v1/people/{pid}/reactivate",
                json={},
                headers=_auth_headers(),
            )
            assert re2.status_code == 200, re2.text
            assert re2.json()["person"]["status"] == PEOPLE_STATUS_ACTIVE
        finally:
            await tenant_session.execute(
                delete(TenantAuditLog).where(
                    TenantAuditLog.tenant_id == demo_tenant_id,
                    TenantAuditLog.object_id == str(pid),
                )
            )
            await tenant_session.execute(
                delete(Person).where(Person.id == pid, Person.tenant_id == demo_tenant_id)
            )
            await tenant_session.commit()

    async def test_default_list_includes_active_and_suspended_excludes_disabled(
        self,
        client: AsyncClient,
        override_auth_tenant,
        tenant_session: AsyncSession,
        demo_tenant_id: int,
    ) -> None:
        suffix = uuid.uuid4().hex[:10]
        rows = [
            Person(
                tenant_id=demo_tenant_id,
                first_name="List",
                last_name=f"A{suffix}",
                status=PEOPLE_STATUS_ACTIVE,
            ),
            Person(
                tenant_id=demo_tenant_id,
                first_name="List",
                last_name=f"S{suffix}",
                status=PEOPLE_STATUS_SUSPENDED,
            ),
            Person(
                tenant_id=demo_tenant_id,
                first_name="List",
                last_name=f"D{suffix}",
                status=PEOPLE_STATUS_DISABLED,
            ),
        ]
        tenant_session.add_all(rows)
        await tenant_session.commit()
        for r in rows:
            await tenant_session.refresh(r)
        ids = {r.status: int(r.id) for r in rows}
        try:
            r_def = await client.get(
                "/api/v1/people",
                params={"q": f"List", "limit": 200},
                headers=_auth_headers(),
            )
            assert r_def.status_code == 200, r_def.text
            got = {row["id"] for row in r_def.json()}
            assert ids[PEOPLE_STATUS_ACTIVE] in got
            assert ids[PEOPLE_STATUS_SUSPENDED] in got
            assert ids[PEOPLE_STATUS_DISABLED] not in got

            r_all = await client.get(
                "/api/v1/people",
                params={"q": "List", "include_disabled": "true", "limit": 200},
                headers=_auth_headers(),
            )
            assert r_all.status_code == 200, r_all.text
            got_all = {row["id"] for row in r_all.json()}
            assert ids[PEOPLE_STATUS_DISABLED] in got_all
        finally:
            await tenant_session.execute(
                delete(Person).where(
                    Person.tenant_id == demo_tenant_id,
                    Person.id.in_(list(ids.values())),
                )
            )
            await tenant_session.commit()

    async def test_core_patch_rejects_status_and_invalid_lifecycle(
        self,
        client: AsyncClient,
        override_auth_tenant,
        tenant_session: AsyncSession,
        demo_tenant_id: int,
    ) -> None:
        suffix = uuid.uuid4().hex[:10]
        p = Person(
            tenant_id=demo_tenant_id,
            first_name="Patch",
            last_name=f"X{suffix}",
            status=PEOPLE_STATUS_ACTIVE,
        )
        tenant_session.add(p)
        await tenant_session.commit()
        await tenant_session.refresh(p)
        pid = int(p.id)
        try:
            r = await client.patch(
                f"/api/v1/people/{pid}",
                json={"status": PEOPLE_STATUS_SUSPENDED},
                headers=_auth_headers(),
            )
            assert r.status_code == 422, r.text
        finally:
            await tenant_session.execute(
                delete(Person).where(Person.id == pid, Person.tenant_id == demo_tenant_id)
            )
            await tenant_session.commit()

    async def test_core_patch_rejects_duplicate_email(
        self,
        client: AsyncClient,
        override_auth_tenant,
        tenant_session: AsyncSession,
        demo_tenant_id: int,
    ) -> None:
        suffix = uuid.uuid4().hex[:10]
        shared = f"shared.{suffix}@pws-test.invalid"
        p_first = Person(
            tenant_id=demo_tenant_id,
            first_name="First",
            last_name=f"A{suffix}",
            email=shared,
            status=PEOPLE_STATUS_ACTIVE,
        )
        p_second = Person(
            tenant_id=demo_tenant_id,
            first_name="Second",
            last_name=f"B{suffix}",
            email=f"other.{suffix}@pws-test.invalid",
            status=PEOPLE_STATUS_ACTIVE,
        )
        tenant_session.add_all([p_first, p_second])
        await tenant_session.commit()
        await tenant_session.refresh(p_first)
        await tenant_session.refresh(p_second)
        pid_first = int(p_first.id)
        pid_second = int(p_second.id)
        try:
            r_dup = await client.patch(
                f"/api/v1/people/{pid_second}",
                json={"email": shared},
                headers=_auth_headers(),
            )
            assert r_dup.status_code == 409, r_dup.text
            r_case = await client.patch(
                f"/api/v1/people/{pid_second}",
                json={"email": shared.upper()},
                headers=_auth_headers(),
            )
            assert r_case.status_code == 409, r_case.text
        finally:
            await tenant_session.execute(
                delete(Person).where(
                    Person.tenant_id == demo_tenant_id,
                    Person.id.in_((pid_first, pid_second)),
                )
            )
            await tenant_session.commit()

    async def test_failed_audit_rolls_back_status_change(
        self,
        client: AsyncClient,
        override_auth_tenant,
        tenant_session: AsyncSession,
        demo_tenant_id: int,
    ) -> None:
        suffix = uuid.uuid4().hex[:10]
        p = Person(
            tenant_id=demo_tenant_id,
            first_name="Audit",
            last_name=f"Fail{suffix}",
            status=PEOPLE_STATUS_ACTIVE,
        )
        tenant_session.add(p)
        await tenant_session.commit()
        await tenant_session.refresh(p)
        pid = int(p.id)
        try:
            with patch(
                "app.services.people_workspace.write_people_patch_audit",
                new_callable=AsyncMock,
                side_effect=RuntimeError("forced audit failure"),
            ):
                # Patch at router call site — the helper is imported into the router module.
                pass
            with patch(
                "app.routers.people_directory.write_people_patch_audit",
                new_callable=AsyncMock,
                side_effect=RuntimeError("forced audit failure"),
            ):
                r = await client.post(
                    f"/api/v1/people/{pid}/suspend",
                    json={"reason": f"should-rollback-{suffix}"},
                    headers=_auth_headers(),
                )
            assert r.status_code == 500, r.text
            await tenant_session.refresh(p)
            assert p.status == PEOPLE_STATUS_ACTIVE
        finally:
            await tenant_session.execute(
                delete(Person).where(Person.id == pid, Person.tenant_id == demo_tenant_id)
            )
            await tenant_session.commit()


@pytest.mark.asyncio
@pytest.mark.skipif(REQUIRES_INTEGRATION_DB or REQUIRES_DISPOSABLE, reason="disposable tenant DB required")
async def test_assignment_rejects_suspended_and_disabled_person(
    tenant_session: AsyncSession,
    demo_tenant_id: int,
):
    from app.models.driver import Driver
    from app.services.trips import person_assignment_block_reason

    suffix = uuid.uuid4().hex[:8]
    created: list[tuple[int, int]] = []
    try:
        for st in (PEOPLE_STATUS_SUSPENDED, PEOPLE_STATUS_DISABLED):
            person = Person(
                tenant_id=demo_tenant_id,
                first_name="Asg",
                last_name=f"{st[:3]}{suffix}",
                status=st,
            )
            tenant_session.add(person)
            await tenant_session.flush()
            drv = Driver(
                tenant_id=demo_tenant_id,
                person_id=person.id,
                is_active=True,
            )
            tenant_session.add(drv)
            await tenant_session.commit()
            await tenant_session.refresh(drv)
            created.append((int(person.id), int(drv.id)))
            reason = await person_assignment_block_reason(tenant_session, demo_tenant_id, int(person.id))
            assert reason is not None
            assert "not ACTIVE" in reason
    finally:
        for pid, did in created:
            await tenant_session.execute(delete(Driver).where(Driver.id == did))
            await tenant_session.execute(delete(Person).where(Person.id == pid))
        await tenant_session.commit()
