"""OME F-02 checkpoint 1 — trailer confirmed yard placement + EQ hook/drop."""

from __future__ import annotations

import os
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
from app.models.terminal import Terminal
from app.models.trailer import Trailer
from app.services.equipment_state import (
    PLACEMENT_CONFIDENCE_AT_TERMINAL,
    PLACEMENT_CONFIDENCE_UNKNOWN,
    EquipmentStateConflict,
    change_current_attachment,
    confirm_trailer_terminal_placement,
)
from tests.support.integration_auth import (
    clear_current_user_and_tenant_overrides,
    install_host_aligned_current_user_and_tenant,
)
from tests.support.integration_isolation import integration_auth_headers
from tests.support.integration_test_resources import integration_scope_context

SKIP = "db.example.invalid" in (os.environ.get("DATABASE_URL") or "")

# Cross-tenant F-02 isolation: NOT VERIFIED.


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

    async def test_concurrent_placement_updates_one_wins(self, f02_ready) -> None:
        scope, Session = f02_ready
        tenant_id = scope.tenant_id
        _d, _t, trailer_id = await scope.create_fleet_bundle(
            f"F02C-{uuid.uuid4().hex[:6]}"
        )

        async with Session() as db:
            terminal_a = Terminal(tenant_id=tenant_id, name="F02 Concurrency A")
            terminal_b = Terminal(tenant_id=tenant_id, name="F02 Concurrency B")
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
