"""OME F-02 checkpoint 1 — trailer confirmed yard placement + EQ hook/drop."""

from __future__ import annotations

import asyncio
import os
import time
import uuid

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("ALLOW_TENANT_RESOLUTION_SHORTCUTS", "true")
os.environ.setdefault("TEST_BYPASS_AUTH", "1")

from app.core.db_url import to_async_pg_url
from app.main import app
from app.models.equipment_attachment import EquipmentCurrentAttachment
from app.models.terminal import Terminal
from app.models.trailer import Trailer
from app.services.equipment_state import (
    PLACEMENT_CONFIDENCE_AT_TERMINAL,
    PLACEMENT_CONFIDENCE_UNKNOWN,
    EquipmentStateConflict,
    EquipmentStateNotFound,
    change_current_attachment,
    confirm_trailer_terminal_placement,
    lock_trailer_and_truck_identities_for_eq,
)
from tests.support.integration_auth import (
    clear_current_user_and_tenant_overrides,
    install_host_aligned_current_user_and_tenant,
)
from tests.support.integration_isolation import integration_auth_headers
from tests.support.integration_test_resources import integration_scope_context

SKIP = "db.example.invalid" in (os.environ.get("DATABASE_URL") or "")

# Cross-tenant F-02 isolation: NOT VERIFIED.


async def _backend_pid(db: AsyncSession) -> int:
    return int(await db.scalar(text("SELECT pg_backend_pid()")))


async def _pg_blocked_by_holder(
    monitor: AsyncSession, *, blocked_pid: int, holder_pid: int
) -> bool:
    blockers = await monitor.scalar(
        text("SELECT pg_blocking_pids(:blocked_pid)"),
        {"blocked_pid": blocked_pid},
    )
    if blockers is None:
        return False
    return holder_pid in list(blockers)


async def _wait_until_blocked_by_holder(
    Session: async_sessionmaker,
    *,
    pids: dict[str, int | None],
    b_contending: asyncio.Event,
    b_finished: asyncio.Event,
    timeout_s: float = 3.0,
) -> bool:
    await b_contending.wait()
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline and not b_finished.is_set():
        holder = pids.get("a")
        blocked = pids.get("b")
        if holder is not None and blocked is not None:
            async with Session() as db:
                if await _pg_blocked_by_holder(
                    db, blocked_pid=blocked, holder_pid=holder
                ):
                    return True
        await asyncio.sleep(0.05)
    return False


async def _assert_trailer_hook_placement_consistent(
    db: AsyncSession, tenant_id: int, trailer_id: int
) -> None:
    trailer = await db.scalar(
        select(Trailer).where(Trailer.tenant_id == tenant_id, Trailer.id == trailer_id)
    )
    hooked = await db.scalar(
        select(EquipmentCurrentAttachment.truck_id).where(
            EquipmentCurrentAttachment.tenant_id == tenant_id,
            EquipmentCurrentAttachment.trailer_id == trailer_id,
        )
    )
    if hooked is not None:
        assert trailer.placement_confidence == PLACEMENT_CONFIDENCE_UNKNOWN
        assert trailer.placement_terminal_id is None
        assert trailer.placement_confirmed_at is None
    elif trailer.placement_confidence == PLACEMENT_CONFIDENCE_AT_TERMINAL:
        assert trailer.placement_terminal_id is not None
        assert trailer.placement_confirmed_at is not None


async def _f02_schema_ready(db: AsyncSession) -> bool:
    val = await db.scalar(
        text(
            "SELECT 1 FROM information_schema.columns "
            "WHERE table_schema = 'public' AND table_name = 'trailers' "
            "AND column_name = 'placement_version'"
        )
    )
    return val is not None


@pytest.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac


@pytest.fixture
def override_auth_tenant():
    install_host_aligned_current_user_and_tenant(app)
    yield
    clear_current_user_and_tenant_overrides(app)


@pytest.fixture
async def integration_scope(client, override_auth_tenant):
    headers = integration_auth_headers()
    async with integration_scope_context(client, headers, "ome_f02_cp1") as scope:
        scope.headers = headers
        yield scope


@pytest.fixture
async def f02_ready(integration_scope):
    engine = create_async_engine(
        to_async_pg_url(integration_scope.tenant_url), pool_pre_ping=True
    )
    Session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with Session() as db:
        if not await _f02_schema_ready(db):
            await engine.dispose()
            pytest.skip(
                "F02 columns missing; apply f02_trailer_placement_x5 or f02_trailer_placement_fmp "
                "via scripts/tenant_upgrade_revision.sh on this tenant DB"
            )
    try:
        yield integration_scope, Session
    finally:
        await engine.dispose()


@pytest.mark.skipif(SKIP, reason="tenant_pytest required")
class TestF02TrailerPlacement:
    async def test_hook_yard_drop_retains_terminal_until_rehook(self, f02_ready) -> None:
        scope, Session = f02_ready
        tenant_id = scope.tenant_id
        _d, truck_id, trailer_id = await scope.create_fleet_bundle(
            f"F02Y-{uuid.uuid4().hex[:6]}"
        )

        async with Session() as db:
            terminal = Terminal(tenant_id=tenant_id, name=f"F02 Yard {trailer_id}")
            db.add(terminal)
            await db.flush()
            terminal_id = int(terminal.id)
            await db.commit()

            row = await change_current_attachment(
                db,
                tenant_id=tenant_id,
                truck_id=truck_id,
                operation="hook_trailer",
                expected_version=0,
                trailer_id=trailer_id,
                actor_user_id=1,
                request_id="f02-cp1",
            )
            await db.commit()
            v = int(row.version)

            trailer = await db.scalar(
                select(Trailer).where(
                    Trailer.tenant_id == tenant_id, Trailer.id == trailer_id
                )
            )
            placement_v = int(trailer.placement_version)

            row = await change_current_attachment(
                db,
                tenant_id=tenant_id,
                truck_id=truck_id,
                operation="drop_trailer",
                expected_version=v,
                terminal_id=terminal_id,
                expected_trailer_placement_version=placement_v,
                actor_user_id=1,
                request_id="f02-yard-drop",
            )
            await db.commit()
            v = int(row.version)

            parked = await db.scalar(
                select(Trailer).where(
                    Trailer.tenant_id == tenant_id, Trailer.id == trailer_id
                )
            )
            assert parked.placement_confidence == PLACEMENT_CONFIDENCE_AT_TERMINAL
            assert parked.placement_terminal_id == terminal_id
            assert parked.placement_confirmed_at is not None

            row = await change_current_attachment(
                db,
                tenant_id=tenant_id,
                truck_id=truck_id,
                operation="hook_trailer",
                expected_version=v,
                trailer_id=trailer_id,
                actor_user_id=1,
                request_id="f02-rehook",
            )
            await db.commit()

            hooked = await db.scalar(
                select(Trailer).where(
                    Trailer.tenant_id == tenant_id, Trailer.id == trailer_id
                )
            )
            assert hooked.placement_confidence == PLACEMENT_CONFIDENCE_UNKNOWN
            assert hooked.placement_terminal_id is None

            audit_count = await db.scalar(
                text(
                    "SELECT COUNT(*) FROM audit_events "
                    "WHERE tenant_id = :tid AND entity_type = 'trailer' "
                    "AND entity_id = :eid"
                ),
                {"tid": tenant_id, "eid": str(trailer_id)},
            )
            assert int(audit_count or 0) >= 2

    async def test_concurrent_confirm_blocks_hook_with_pg_evidence(self, f02_ready) -> None:
        scope, Session = f02_ready
        tenant_id = scope.tenant_id
        _d, truck_id, trailer_id = await scope.create_fleet_bundle(
            f"F02R-{uuid.uuid4().hex[:6]}"
        )
        tenant_url = scope.tenant_url

        async with Session() as db:
            terminal = Terminal(tenant_id=tenant_id, name=f"F02 Race {trailer_id}")
            db.add(terminal)
            await db.flush()
            terminal_id = int(terminal.id)
            base_version = int(
                (
                    await db.scalar(
                        select(Trailer).where(
                            Trailer.tenant_id == tenant_id, Trailer.id == trailer_id
                        )
                    )
                ).placement_version
            )
            await db.commit()

        engine = create_async_engine(to_async_pg_url(tenant_url), pool_pre_ping=True)
        SessionLocal = async_sessionmaker(
            engine, class_=AsyncSession, expire_on_commit=False
        )
        a_holding = asyncio.Event()
        release_a = asyncio.Event()
        b_contending = asyncio.Event()
        b_finished = asyncio.Event()
        pids: dict[str, int | None] = {"a": None, "b": None}
        outcomes: dict[str, str] = {}

        async def transaction_a() -> None:
            async with SessionLocal() as db:
                async with db.begin():
                    pids["a"] = await _backend_pid(db)
                    await confirm_trailer_terminal_placement(
                        db,
                        tenant_id=tenant_id,
                        trailer_id=trailer_id,
                        terminal_id=terminal_id,
                        expected_placement_version=base_version,
                        actor_user_id=1,
                        request_id="f02-race-a",
                    )
                    a_holding.set()
                    await asyncio.wait_for(release_a.wait(), timeout=10.0)
                outcomes["confirm"] = "ok"

        async def transaction_b() -> None:
            await a_holding.wait()
            try:
                async with SessionLocal() as db:
                    async with db.begin():
                        pids["b"] = await _backend_pid(db)
                        b_contending.set()
                        await change_current_attachment(
                            db,
                            tenant_id=tenant_id,
                            truck_id=truck_id,
                            operation="hook_trailer",
                            expected_version=0,
                            trailer_id=trailer_id,
                            actor_user_id=1,
                            request_id="f02-race-b",
                        )
                    outcomes["hook"] = "ok"
            except EquipmentStateConflict:
                outcomes["hook"] = "conflict"
            finally:
                b_finished.set()

        a_task = asyncio.create_task(transaction_a())
        b_task = asyncio.create_task(transaction_b())
        watch = asyncio.create_task(
            _wait_until_blocked_by_holder(
                SessionLocal,
                pids=pids,
                b_contending=b_contending,
                b_finished=b_finished,
            )
        )
        await a_holding.wait()
        blocked = await watch
        assert blocked, (
            f"pg_blocking_pids did not show backend {pids.get('b')} blocked by {pids.get('a')}"
        )
        assert not b_finished.is_set()
        release_a.set()
        await asyncio.gather(a_task, b_task)
        await engine.dispose()

        async with Session() as db:
            await _assert_trailer_hook_placement_consistent(db, tenant_id, trailer_id)

    async def test_concurrent_dual_confirm_same_version_blocks_then_one_wins(
        self, f02_ready
    ) -> None:
        scope, Session = f02_ready
        tenant_id = scope.tenant_id
        _d, _t, trailer_id = await scope.create_fleet_bundle(
            f"F02D-{uuid.uuid4().hex[:6]}"
        )
        tenant_url = scope.tenant_url

        async with Session() as db:
            suffix = uuid.uuid4().hex[:8]
            terminal_a = Terminal(tenant_id=tenant_id, name=f"F02 Dual A {suffix}")
            terminal_b = Terminal(tenant_id=tenant_id, name=f"F02 Dual B {suffix}")
            db.add(terminal_a)
            db.add(terminal_b)
            await db.flush()
            tid_a, tid_b = int(terminal_a.id), int(terminal_b.id)
            base_version = int(
                (
                    await db.scalar(
                        select(Trailer).where(
                            Trailer.tenant_id == tenant_id, Trailer.id == trailer_id
                        )
                    )
                ).placement_version
            )
            await db.commit()

        engine = create_async_engine(to_async_pg_url(tenant_url), pool_pre_ping=True)
        SessionLocal = async_sessionmaker(
            engine, class_=AsyncSession, expire_on_commit=False
        )
        a_holding = asyncio.Event()
        release_a = asyncio.Event()
        b_contending = asyncio.Event()
        b_finished = asyncio.Event()
        pids: dict[str, int | None] = {"a": None, "b": None}
        outcomes: dict[str, str] = {}

        async def transaction_a() -> None:
            async with SessionLocal() as db:
                async with db.begin():
                    pids["a"] = await _backend_pid(db)
                    await confirm_trailer_terminal_placement(
                        db,
                        tenant_id=tenant_id,
                        trailer_id=trailer_id,
                        terminal_id=tid_a,
                        expected_placement_version=base_version,
                        actor_user_id=1,
                    )
                    a_holding.set()
                    await asyncio.wait_for(release_a.wait(), timeout=10.0)
                outcomes["first"] = "ok"

        async def transaction_b() -> None:
            await a_holding.wait()
            try:
                async with SessionLocal() as db:
                    async with db.begin():
                        pids["b"] = await _backend_pid(db)
                        b_contending.set()
                        await confirm_trailer_terminal_placement(
                            db,
                            tenant_id=tenant_id,
                            trailer_id=trailer_id,
                            terminal_id=tid_b,
                            expected_placement_version=base_version,
                            actor_user_id=1,
                        )
                    outcomes["second"] = "ok"
            except EquipmentStateConflict:
                outcomes["second"] = "conflict"
            finally:
                b_finished.set()

        a_task = asyncio.create_task(transaction_a())
        b_task = asyncio.create_task(transaction_b())
        watch = asyncio.create_task(
            _wait_until_blocked_by_holder(
                SessionLocal,
                pids=pids,
                b_contending=b_contending,
                b_finished=b_finished,
            )
        )
        await a_holding.wait()
        assert await watch
        assert not b_finished.is_set()
        release_a.set()
        await asyncio.gather(a_task, b_task)
        await engine.dispose()

        assert outcomes["first"] == "ok"
        assert outcomes["second"] == "conflict"
        async with Session() as db:
            trailer = await db.scalar(
                select(Trailer).where(
                    Trailer.tenant_id == tenant_id, Trailer.id == trailer_id
                )
            )
            assert int(trailer.placement_version) == base_version + 1
            assert trailer.placement_terminal_id == tid_a
            await _assert_trailer_hook_placement_consistent(db, tenant_id, trailer_id)

    async def test_concurrent_placement_updates_one_wins(self, f02_ready) -> None:
        scope, Session = f02_ready
        tenant_id = scope.tenant_id
        _d, _t, trailer_id = await scope.create_fleet_bundle(
            f"F02C-{uuid.uuid4().hex[:6]}"
        )

        async with Session() as db:
            suffix = uuid.uuid4().hex[:8]
            terminal_a = Terminal(tenant_id=tenant_id, name=f"F02 Concurrency A {suffix}")
            terminal_b = Terminal(tenant_id=tenant_id, name=f"F02 Concurrency B {suffix}")
            db.add(terminal_a)
            db.add(terminal_b)
            await db.flush()
            tid_a, tid_b = int(terminal_a.id), int(terminal_b.id)
            await db.commit()

        async with Session() as db1, Session() as db2:
            t1 = await db1.scalar(
                select(Trailer).where(
                    Trailer.tenant_id == tenant_id, Trailer.id == trailer_id
                )
            )
            base_version = int(t1.placement_version)

            await confirm_trailer_terminal_placement(
                db1,
                tenant_id=tenant_id,
                trailer_id=trailer_id,
                terminal_id=tid_a,
                expected_placement_version=base_version,
                actor_user_id=1,
            )
            await db1.commit()

            with pytest.raises(EquipmentStateConflict, match="placement version"):
                await confirm_trailer_terminal_placement(
                    db2,
                    tenant_id=tenant_id,
                    trailer_id=trailer_id,
                    terminal_id=tid_b,
                    expected_placement_version=base_version,
                    actor_user_id=1,
                )
            await db2.rollback()

    async def test_placement_audit_rolls_back_with_failed_transaction(
        self, f02_ready, monkeypatch
    ) -> None:
        scope, Session = f02_ready
        tenant_id = scope.tenant_id
        _d, _t, trailer_id = await scope.create_fleet_bundle(
            f"F02A-{uuid.uuid4().hex[:6]}"
        )

        import app.services.equipment_state as es

        real_audit = es.write_audit_event

        async def fail_on_trailer_audit(db, **kwargs):
            if kwargs.get("entity_type") == "trailer":
                raise RuntimeError("audit down")
            return await real_audit(db, **kwargs)

        monkeypatch.setattr(es, "write_audit_event", fail_on_trailer_audit)

        async with Session() as db:
            terminal = Terminal(tenant_id=tenant_id, name="F02 Audit Rollback")
            db.add(terminal)
            await db.flush()
            terminal_id = int(terminal.id)
            trailer = await db.scalar(
                select(Trailer).where(
                    Trailer.tenant_id == tenant_id, Trailer.id == trailer_id
                )
            )
            before_version = int(trailer.placement_version)
            with pytest.raises(RuntimeError, match="audit down"):
                await confirm_trailer_terminal_placement(
                    db,
                    tenant_id=tenant_id,
                    trailer_id=trailer_id,
                    terminal_id=terminal_id,
                    expected_placement_version=before_version,
                    actor_user_id=1,
                )
            await db.rollback()

            again = await db.scalar(
                select(Trailer).where(
                    Trailer.tenant_id == tenant_id, Trailer.id == trailer_id
                )
            )
            assert int(again.placement_version) == before_version

    async def test_cross_tenant_terminal_rejected(self, f02_ready) -> None:
        scope, Session = f02_ready
        tenant_id = scope.tenant_id
        other_tenant_id = tenant_id + 10_000
        _d, _t, trailer_id = await scope.create_fleet_bundle(
            f"F02X-{uuid.uuid4().hex[:6]}"
        )

        async with Session() as db:
            foreign = Terminal(
                tenant_id=other_tenant_id, name=f"Foreign yard {uuid.uuid4().hex[:8]}"
            )
            db.add(foreign)
            await db.flush()
            foreign_id = int(foreign.id)
            trailer = await db.scalar(
                select(Trailer).where(
                    Trailer.tenant_id == tenant_id, Trailer.id == trailer_id
                )
            )
            base_version = int(trailer.placement_version)
            await db.commit()

        async with Session() as db:
            with pytest.raises(EquipmentStateNotFound, match="Terminal"):
                await confirm_trailer_terminal_placement(
                    db,
                    tenant_id=tenant_id,
                    trailer_id=trailer_id,
                    terminal_id=foreign_id,
                    expected_placement_version=base_version,
                    actor_user_id=1,
                )
            await db.rollback()
            again = await db.scalar(
                select(Trailer).where(
                    Trailer.tenant_id == tenant_id, Trailer.id == trailer_id
                )
            )
            assert int(again.placement_version) == base_version

    @pytest.mark.parametrize("run_idx", range(20))
    async def test_confirm_current_locks_no_deadlock_with_release_driver(
        self, f02_ready, run_idx: int
    ) -> None:
        """confirm-current lock path vs release_driver on hooked truck; either order."""
        scope, Session = f02_ready
        tenant_id = scope.tenant_id
        driver_id, truck_id, trailer_id = await scope.create_fleet_bundle(
            f"F02DL-{run_idx}-{uuid.uuid4().hex[:4]}"
        )
        tenant_url = scope.tenant_url

        async with Session() as db:
            row = await change_current_attachment(
                db,
                tenant_id=tenant_id,
                truck_id=truck_id,
                operation="confirm_driver",
                expected_version=0,
                driver_id=driver_id,
                actor_user_id=1,
                request_id=f"f02-dl-d-{run_idx}",
            )
            await db.commit()
            v = int(row.version)
            row = await change_current_attachment(
                db,
                tenant_id=tenant_id,
                truck_id=truck_id,
                operation="hook_trailer",
                expected_version=v,
                trailer_id=trailer_id,
                actor_user_id=1,
                request_id=f"f02-dl-h-{run_idx}",
            )
            await db.commit()
            equip_version = int(row.version)

        engine = create_async_engine(to_async_pg_url(tenant_url), pool_pre_ping=True)
        SessionLocal = async_sessionmaker(
            engine, class_=AsyncSession, expire_on_commit=False
        )
        confirm_first = run_idx % 2 == 0
        errors: list[BaseException] = []

        async def confirm_current_lock_path() -> None:
            try:
                async with SessionLocal() as db:
                    async with db.begin():
                        await lock_trailer_and_truck_identities_for_eq(
                            db,
                            tenant_id=tenant_id,
                            trailer_id=trailer_id,
                            truck_id=truck_id,
                        )
                        await db.scalar(
                            select(EquipmentCurrentAttachment)
                            .where(
                                EquipmentCurrentAttachment.tenant_id == tenant_id,
                                EquipmentCurrentAttachment.truck_id == truck_id,
                            )
                            .with_for_update()
                        )
                        await asyncio.sleep(0.05)
            except BaseException as exc:
                errors.append(exc)

        async def release_driver_path() -> None:
            try:
                await asyncio.sleep(0.01 if confirm_first else 0.0)
                async with SessionLocal() as db:
                    async with db.begin():
                        await change_current_attachment(
                            db,
                            tenant_id=tenant_id,
                            truck_id=truck_id,
                            operation="release_driver",
                            expected_version=equip_version,
                            actor_user_id=1,
                            request_id=f"f02-dl-rel-{run_idx}",
                        )
            except BaseException as exc:
                errors.append(exc)

        if confirm_first:
            await asyncio.gather(
                confirm_current_lock_path(),
                release_driver_path(),
            )
        else:
            async def release_first() -> None:
                try:
                    async with SessionLocal() as db:
                        async with db.begin():
                            await change_current_attachment(
                                db,
                                tenant_id=tenant_id,
                                truck_id=truck_id,
                                operation="release_driver",
                                expected_version=equip_version,
                                actor_user_id=1,
                                request_id=f"f02-dl-rel-{run_idx}",
                            )
                            await asyncio.sleep(0.05)
                except BaseException as exc:
                    errors.append(exc)

            async def confirm_second() -> None:
                await asyncio.sleep(0.01)
                await confirm_current_lock_path()

            await asyncio.gather(release_first(), confirm_second())

        await engine.dispose()
        for exc in errors:
            msg = str(exc).lower()
            assert "deadlock" not in msg, exc
        assert not any(isinstance(e, asyncio.CancelledError) for e in errors), errors
