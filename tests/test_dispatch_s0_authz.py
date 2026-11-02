"""Dispatch S0: real JWT auth + casbin_dispatch_pilot_enforcement on trip mutators."""

from __future__ import annotations

import asyncio
import os
import subprocess
import uuid
from datetime import datetime, timezone
from urllib.parse import urlparse

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.authz.enforce import reset_pilot_policy_cache
from app.core.config import settings
from app.core.db_url import to_async_pg_url
from app.deps.auth import get_current_user
from app.utils.jwt_auth import create_access_token

_S0_DB_HOME = "tenant_pytest_dispatch_s0_auth"
_S0_DB_OTHER = "tenant_pytest_dispatch_s0_auth_b"
_S0_SLUG = "dispatchs0"
_S0_OTHER_SLUG = "dispatchs0other"
_PRODUCTION_HOSTS = frozenset({"172.29.0.4", "truckerp-postgres", "localhost", "127.0.0.1", "::1"})
_MIGRATION_REV = "dispatch_cp3_trip_movement_route_fmp"


def _db_name(url: str) -> str:
    return (urlparse(url).path or "").lstrip("/").split("?", 1)[0]


def _phase4c_platform() -> bool:
    platform = os.environ.get("DATABASE_URL") or ""
    parsed = urlparse(platform)
    host = (parsed.hostname or "").lower()
    if parsed.username != "phase4c" or host in _PRODUCTION_HOSTS or not host:
        return False
    return _db_name(platform) == "platform_phase4c"


def _pg_exec(sql: str) -> None:
    pg_user = os.environ.get("PHASE4C_PG_USER", "phase4c")
    subprocess.check_call(
        [
            "docker",
            "exec",
            "truckerp-phase4c-postgres",
            "psql",
            "-U",
            pg_user,
            "-d",
            "postgres",
            "-c",
            sql,
        ]
    )


def _ensure_tenant_db(db_name: str) -> str:
    pg_host = os.environ.get("PHASE4C_PG_HOST", "172.24.0.2")
    pg_user = os.environ.get("PHASE4C_PG_USER", "phase4c")
    pg_password = os.environ.get("PHASE4C_PG_PASSWORD", "phase4c-local-only")
    exists = subprocess.check_output(
        [
            "docker",
            "exec",
            "truckerp-phase4c-postgres",
            "psql",
            "-U",
            pg_user,
            "-d",
            "postgres",
            "-tAc",
            f"SELECT 1 FROM pg_database WHERE datname='{db_name}'",
        ],
        text=True,
    ).strip()
    if not exists:
        _pg_exec(f"CREATE DATABASE {db_name};")
    tenant_url = f"postgresql+asyncpg://{pg_user}:{pg_password}@{pg_host}:5432/{db_name}"
    subprocess.check_call(
        [
            "/home/admin/trucking_erp/venv/bin/python",
            "-m",
            "alembic",
            "-c",
            "alembic_tenant.ini",
            "upgrade",
            _MIGRATION_REV,
        ],
        cwd="/home/admin/trucking_erp",
        env={**os.environ, "ALEMBIC_TENANT_DATABASE_URL": tenant_url},
    )
    return tenant_url


async def _tenant_table_counts(db_url: str, tenant_id: int) -> dict[str, int]:
    engine = create_async_engine(to_async_pg_url(db_url))
    async with engine.connect() as conn:
        trips = (
            await conn.execute(
                text("SELECT count(*) FROM trips WHERE tenant_id = :tid"),
                {"tid": tenant_id},
            )
        ).scalar_one()
        audits = (
            await conn.execute(
                text("SELECT count(*) FROM audit_events WHERE tenant_id = :tid"),
                {"tid": tenant_id},
            )
        ).scalar_one()
    await engine.dispose()
    return {"trips": int(trips), "audit_events": int(audits)}


async def _clear_tenant_db(db_url: str) -> None:
    engine = create_async_engine(to_async_pg_url(db_url))
    async with engine.begin() as conn:
        await conn.execute(text("DELETE FROM trips"))
        await conn.execute(text("DELETE FROM tenant_dispatch_numbering"))
    await engine.dispose()


async def _seed_dispatch_numbering(db_url: str, tenant_id: int) -> None:
    engine = create_async_engine(to_async_pg_url(db_url))
    async with engine.begin() as conn:
        await conn.execute(
            text(
                "INSERT INTO tenant_dispatch_numbering "
                "(tenant_id, trip_number_prefix, prefix_locked_at, next_numeric) "
                "VALUES (:tid, 'S0', NOW(), 1000) ON CONFLICT (tenant_id) DO UPDATE "
                "SET trip_number_prefix=EXCLUDED.trip_number_prefix"
            ),
            {"tid": tenant_id},
        )
    await engine.dispose()


pytestmark = pytest.mark.skipif(
    not _phase4c_platform(),
    reason="requires phase4c platform database for S0 authz tests",
)


@pytest.fixture(scope="module")
def s0_world():
    if os.environ.get("TEST_BYPASS_AUTH") == "1":
        pytest.fail("S0 tests must not use TEST_BYPASS_AUTH")
    home_url = _ensure_tenant_db(_S0_DB_HOME)
    other_url = _ensure_tenant_db(_S0_DB_OTHER)
    os.environ["TENANT_DATABASE_URL"] = home_url
    os.environ["ALEMBIC_TENANT_DATABASE_URL"] = home_url

    from app.main import app
    from app.models.platform import PlatformTenant, PlatformTenantMember, PlatformUser, TenantMembership
    from app.core.database import AsyncSessionLocal

    if app.dependency_overrides.get(get_current_user) is not None:
        pytest.fail("get_current_user must not be overridden")

    async def _seed() -> dict:
        async with AsyncSessionLocal() as db:
            await db.execute(
                text(
                    "ALTER TABLE platform_users "
                    "ADD COLUMN IF NOT EXISTS session_version integer NOT NULL DEFAULT 1"
                )
            )
            await db.execute(
                text(
                    "DELETE FROM platform_tenant_members WHERE tenant_id IN "
                    "(SELECT id FROM platform_tenants WHERE slug = ANY(:slugs))"
                ),
                {"slugs": [_S0_SLUG, _S0_OTHER_SLUG]},
            )
            await db.execute(
                text("DELETE FROM platform_tenants WHERE slug = ANY(:slugs)"),
                {"slugs": [_S0_SLUG, _S0_OTHER_SLUG]},
            )
            await db.execute(
                text("DELETE FROM platform_users WHERE email LIKE 'dispatch-s0-%@example.test'")
            )
            await db.commit()

        await _clear_tenant_db(home_url)
        await _clear_tenant_db(other_url)

        async with AsyncSessionLocal() as db:
            admin = PlatformUser(
                id=str(uuid.uuid4()),
                email="dispatch-s0-admin@example.test",
                first_name="S0",
                last_name="Admin",
                status="ACTIVE",
                session_version=1,
            )
            member = PlatformUser(
                id=str(uuid.uuid4()),
                email="dispatch-s0-member@example.test",
                first_name="S0",
                last_name="Member",
                status="ACTIVE",
                session_version=1,
            )
            driver = PlatformUser(
                id=str(uuid.uuid4()),
                email="dispatch-s0-driver@example.test",
                first_name="S0",
                last_name="Driver",
                status="ACTIVE",
                session_version=1,
            )
            other_admin = PlatformUser(
                id=str(uuid.uuid4()),
                email="dispatch-s0-other-admin@example.test",
                first_name="S0",
                last_name="OtherAdmin",
                status="ACTIVE",
                session_version=1,
            )
            home = PlatformTenant(
                name="dispatch s0 home",
                slug=_S0_SLUG,
                status="ACTIVE",
                db_name=_S0_DB_HOME,
                db_status="READY",
                tenant_auth_mode="platform",
            )
            other = PlatformTenant(
                name="dispatch s0 other",
                slug=_S0_OTHER_SLUG,
                status="ACTIVE",
                db_name=_S0_DB_OTHER,
                db_status="READY",
                tenant_auth_mode="platform",
            )
            db.add_all([admin, member, driver, other_admin, home, other])
            await db.flush()
            db.add(
                PlatformTenantMember(
                    tenant_id=home.id, platform_user_id=admin.id, role="TENANT_ADMIN"
                )
            )
            db.add(
                PlatformTenantMember(
                    tenant_id=home.id, platform_user_id=member.id, role="TENANT_MEMBER"
                )
            )
            db.add(
                PlatformTenantMember(
                    tenant_id=home.id, platform_user_id=driver.id, role="DRIVER"
                )
            )
            db.add(
                PlatformTenantMember(
                    tenant_id=other.id, platform_user_id=other_admin.id, role="TENANT_ADMIN"
                )
            )
            for user, tid in (
                (admin, home.id),
                (member, home.id),
                (driver, home.id),
                (other_admin, other.id),
            ):
                db.add(TenantMembership(user_id=user.id, tenant_id=tid, status="active"))
            await db.commit()
            home_id = int(home.id)
            other_id = int(other.id)

        await _seed_dispatch_numbering(home_url, home_id)
        await _seed_dispatch_numbering(other_url, other_id)

        return {
            "admin_id": admin.id,
            "member_id": member.id,
            "driver_id": driver.id,
            "other_admin_id": other_admin.id,
            "home_id": home_id,
            "other_id": other_id,
            "home_db_url": home_url,
            "other_db_url": other_url,
        }

    ids = asyncio.run(_seed())
    prev_dispatch = settings.casbin_dispatch_pilot_enforcement
    settings.casbin_dispatch_pilot_enforcement = True
    reset_pilot_policy_cache()
    with TestClient(app) as client:
        yield {"client": client, "ids": ids}
    settings.casbin_dispatch_pilot_enforcement = prev_dispatch
    reset_pilot_policy_cache()


def _token(user_id: str, tenant_id: int, *, slug: str, roles: list[str]) -> str:
    return create_access_token(
        user_id=user_id,
        tenant_id=tenant_id,
        tenant_slug=slug,
        roles=roles,
        sv=1,
    )


def _headers(token: str, slug: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}", "host": f"{slug}.truckerp.me"}


def _admin_headers(ids: dict, slug: str = _S0_SLUG) -> dict[str, str]:
    return _headers(
        _token(ids["admin_id"], ids["home_id"], slug=slug, roles=["TENANT_ADMIN"]),
        slug,
    )


def _create_trip(client: TestClient, headers: dict) -> int:
    r = client.post("/api/v1/trips", headers=headers, json={"load_ids": []})
    assert r.status_code == 201, r.text
    return int(r.json()["id"])


def _trip_assignment_fields(payload: dict) -> dict:
    return {
        "driver_id": payload.get("driver_id"),
        "truck_id": payload.get("truck_id"),
        "trailer_id": payload.get("trailer_id"),
        "status": payload.get("status"),
        "planned_start_at": payload.get("planned_start_at"),
        "expected_completion_at": payload.get("expected_completion_at"),
    }


def test_s0_admin_assignment_allowed(s0_world) -> None:
    client = s0_world["client"]
    trip_id = _create_trip(client, _admin_headers(s0_world["ids"]))
    r = client.put(
        f"/api/v1/trips/{trip_id}/assignment",
        headers=_admin_headers(s0_world["ids"]),
        json={"driver_id": None, "truck_id": None, "trailer_id": None},
    )
    assert r.status_code == 200, r.text


def test_s0_driver_create_forbidden_no_partial_trip(s0_world) -> None:
    client = s0_world["client"]
    ids = s0_world["ids"]
    before = asyncio.run(_tenant_table_counts(ids["home_db_url"], ids["home_id"]))
    h = _headers(_token(ids["driver_id"], ids["home_id"], slug=_S0_SLUG, roles=["DRIVER"]), _S0_SLUG)
    r = client.post("/api/v1/trips", headers=h, json={"load_ids": []})
    assert r.status_code == 403
    assert r.json()["detail"]["code"] == "AUTHZ_FORBIDDEN"
    after = asyncio.run(_tenant_table_counts(ids["home_db_url"], ids["home_id"]))
    assert after == before


def test_s0_member_create_forbidden_no_partial_trip(s0_world) -> None:
    client = s0_world["client"]
    ids = s0_world["ids"]
    before = asyncio.run(_tenant_table_counts(ids["home_db_url"], ids["home_id"]))
    h = _headers(
        _token(ids["member_id"], ids["home_id"], slug=_S0_SLUG, roles=["TENANT_MEMBER"]),
        _S0_SLUG,
    )
    r = client.post("/api/v1/trips", headers=h, json={"load_ids": []})
    assert r.status_code == 403
    assert r.json()["detail"]["reason"] == "policy_deny"
    after = asyncio.run(_tenant_table_counts(ids["home_db_url"], ids["home_id"]))
    assert after == before


def test_s0_dispatch_home_create_and_assign_blocked_for_driver(s0_world) -> None:
    """Dispatch home: POST /trips then PUT assignment — driver must not persist a trip."""
    client = s0_world["client"]
    ids = s0_world["ids"]
    before = asyncio.run(_tenant_table_counts(ids["home_db_url"], ids["home_id"]))
    h = _headers(_token(ids["driver_id"], ids["home_id"], slug=_S0_SLUG, roles=["DRIVER"]), _S0_SLUG)
    create = client.post("/api/v1/trips", headers=h, json={"load_ids": [1]})
    assert create.status_code == 403
    assign = client.put(
        "/api/v1/trips/99999/assignment",
        headers=h,
        json={"driver_id": 1, "truck_id": 1, "trailer_id": 1},
    )
    assert assign.status_code == 403
    after = asyncio.run(_tenant_table_counts(ids["home_db_url"], ids["home_id"]))
    assert after == before


def test_s0_driver_assignment_forbidden(s0_world) -> None:
    client = s0_world["client"]
    ids = s0_world["ids"]
    admin_h = _admin_headers(ids)
    trip_id = _create_trip(client, admin_h)
    h = _headers(_token(ids["driver_id"], ids["home_id"], slug=_S0_SLUG, roles=["DRIVER"]), _S0_SLUG)
    r = client.put(
        f"/api/v1/trips/{trip_id}/assignment",
        headers=h,
        json={"driver_id": 1, "truck_id": 1, "trailer_id": 1},
    )
    assert r.status_code == 403
    assert r.json()["detail"]["code"] == "AUTHZ_FORBIDDEN"
    assert r.json()["detail"]["reason"] in ("unknown_role", "policy_deny")


def test_s0_read_only_member_assignment_forbidden(s0_world) -> None:
    client = s0_world["client"]
    ids = s0_world["ids"]
    admin_h = _admin_headers(ids)
    trip_id = _create_trip(client, admin_h)
    h = _headers(
        _token(ids["member_id"], ids["home_id"], slug=_S0_SLUG, roles=["TENANT_MEMBER"]),
        _S0_SLUG,
    )
    r = client.put(
        f"/api/v1/trips/{trip_id}/assignment",
        headers=h,
        json={"driver_id": 1, "truck_id": 1, "trailer_id": 1},
    )
    assert r.status_code == 403
    assert r.json()["detail"]["reason"] == "policy_deny"


def test_s0_schedule_forbidden_for_member(s0_world) -> None:
    client = s0_world["client"]
    ids = s0_world["ids"]
    admin_h = _admin_headers(ids)
    trip_id = _create_trip(client, admin_h)
    member_h = _headers(
        _token(ids["member_id"], ids["home_id"], slug=_S0_SLUG, roles=["TENANT_MEMBER"]),
        _S0_SLUG,
    )
    now = datetime.now(timezone.utc).isoformat()
    r = client.put(
        f"/api/v1/trips/{trip_id}/schedule",
        headers=member_h,
        json={"planned_start_at": now, "expected_completion_at": now},
    )
    assert r.status_code == 403


def test_s0_movement_plan_forbidden_for_member(s0_world) -> None:
    client = s0_world["client"]
    ids = s0_world["ids"]
    admin_h = _admin_headers(ids)
    trip_id = _create_trip(client, admin_h)
    member_h = _headers(
        _token(ids["member_id"], ids["home_id"], slug=_S0_SLUG, roles=["TENANT_MEMBER"]),
        _S0_SLUG,
    )
    r = client.put(
        f"/api/v1/trips/{trip_id}/movement-plan",
        headers=member_h,
        json={
            "movement_origin": "A",
            "movement_destination": "B",
            "planned_start_at": None,
            "expected_completion_at": None,
        },
    )
    assert r.status_code == 403


def test_s0_override_payload_forbidden_for_member(s0_world) -> None:
    client = s0_world["client"]
    ids = s0_world["ids"]
    admin_h = _admin_headers(ids)
    trip_id = _create_trip(client, admin_h)
    member_h = _headers(
        _token(ids["member_id"], ids["home_id"], slug=_S0_SLUG, roles=["TENANT_MEMBER"]),
        _S0_SLUG,
    )
    r = client.put(
        f"/api/v1/trips/{trip_id}/assignment",
        headers=member_h,
        json={
            "driver_id": 1,
            "truck_id": 1,
            "trailer_id": 1,
            "dispatcher_operational_override": {
                "reason": "should not apply",
                "conflict_keys": ["bogus"],
            },
        },
    )
    assert r.status_code == 403


def test_s0_cross_tenant_forbidden_both_dbs_unchanged(s0_world) -> None:
    client = s0_world["client"]
    ids = s0_world["ids"]
    other_before = asyncio.run(_tenant_table_counts(ids["other_db_url"], ids["other_id"]))
    admin_home_token = _token(
        ids["admin_id"], ids["home_id"], slug=_S0_SLUG, roles=["TENANT_ADMIN"]
    )
    trip_id = _create_trip(client, _headers(admin_home_token, _S0_SLUG))
    home_mid = asyncio.run(_tenant_table_counts(ids["home_db_url"], ids["home_id"]))
    wrong_host = _headers(admin_home_token, _S0_OTHER_SLUG)
    put_r = client.put(
        f"/api/v1/trips/{trip_id}/assignment",
        headers=wrong_host,
        json={"driver_id": None, "truck_id": None, "trailer_id": None},
    )
    assert put_r.status_code in (403, 404)
    post_r = client.post("/api/v1/trips", headers=wrong_host, json={"load_ids": []})
    assert post_r.status_code in (403, 404)
    home_after = asyncio.run(_tenant_table_counts(ids["home_db_url"], ids["home_id"]))
    other_after = asyncio.run(_tenant_table_counts(ids["other_db_url"], ids["other_id"]))
    assert home_after == home_mid
    assert other_after == other_before


def test_s0_forbidden_does_not_mutate_trip_or_audit(s0_world) -> None:
    client = s0_world["client"]
    ids = s0_world["ids"]
    admin_h = _admin_headers(ids)
    trip_id = _create_trip(client, admin_h)
    audits_before = asyncio.run(_tenant_table_counts(ids["home_db_url"], ids["home_id"]))[
        "audit_events"
    ]
    before = client.get(f"/api/v1/trips/{trip_id}", headers=admin_h)
    assert before.status_code == 200
    before_fields = _trip_assignment_fields(before.json())
    member_h = _headers(
        _token(ids["member_id"], ids["home_id"], slug=_S0_SLUG, roles=["TENANT_MEMBER"]),
        _S0_SLUG,
    )
    denied = client.put(
        f"/api/v1/trips/{trip_id}/assignment",
        headers=member_h,
        json={"driver_id": 999, "truck_id": 999, "trailer_id": 999},
    )
    assert denied.status_code == 403
    after = client.get(f"/api/v1/trips/{trip_id}", headers=admin_h)
    assert _trip_assignment_fields(after.json()) == before_fields
    audits_after = asyncio.run(_tenant_table_counts(ids["home_db_url"], ids["home_id"]))[
        "audit_events"
    ]
    assert audits_after == audits_before


def test_s0_pilot_off_preserves_legacy_behavior(s0_world, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "casbin_dispatch_pilot_enforcement", False)
    reset_pilot_policy_cache()
    client = s0_world["client"]
    ids = s0_world["ids"]
    member_h = _headers(
        _token(ids["member_id"], ids["home_id"], slug=_S0_SLUG, roles=["TENANT_MEMBER"]),
        _S0_SLUG,
    )
    trip_id = _create_trip(client, member_h)
    r = client.put(
        f"/api/v1/trips/{trip_id}/assignment",
        headers=member_h,
        json={"driver_id": None, "truck_id": None, "trailer_id": None},
    )
    assert r.status_code == 200
