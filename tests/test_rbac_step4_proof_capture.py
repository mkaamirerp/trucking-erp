"""Real API flow proof for RBAC Step 4 (no mocks). Set RBAC_STEP4_CAPTURE=1 to write proof_api_log.json."""

from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.authz.enforce import reset_pilot_policy_cache
from app.core.config import settings
from app.core.db_url import to_async_pg_url
from tests.support.rbac_admin_api_world import (
    admin_headers,
    dispatcher_headers,
    member_headers,
    rbac_api_seed,
    rbac_api_world,
)

OUT = Path(__file__).resolve().parents[1] / "docs" / "mockups" / "rbac_step4_proof"
LOG_PATH = OUT / "proof_api_log.json"

pytestmark = pytest.mark.usefixtures("rbac_api_seed")


async def _seed_dispatch_numbering(db_url: str, tenant_id: int) -> None:
    engine = create_async_engine(to_async_pg_url(db_url))
    async with engine.begin() as conn:
        await conn.execute(
            text(
                "INSERT INTO tenant_dispatch_numbering "
                "(tenant_id, trip_number_prefix, prefix_locked_at, next_numeric) "
                "VALUES (:tid, 'P4', NOW(), 9000) ON CONFLICT (tenant_id) DO UPDATE "
                "SET trip_number_prefix=EXCLUDED.trip_number_prefix"
            ),
            {"tid": tenant_id},
        )
    await engine.dispose()


def _log_entry(method: str, path: str, status: int, body: object) -> dict:
    return {"method": method, "path": path, "status": status, "body": body}


@pytest.mark.skipif(os.environ.get("RBAC_STEP4_CAPTURE") != "1", reason="Set RBAC_STEP4_CAPTURE=1")
def test_rbac_step4_real_flow_proof(rbac_api_world):
    OUT.mkdir(parents=True, exist_ok=True)
    log: list[dict] = []
    client = rbac_api_world["client"]
    ids = rbac_api_world["ids"]
    asyncio.run(_seed_dispatch_numbering(ids["home_async"], ids["home_id"]))
    ah = admin_headers(rbac_api_world)
    seed = client.post("/api/v1/admin/rbac/seed", headers=ah)
    log.append(_log_entry("POST", "/api/v1/admin/rbac/seed", seed.status_code, seed.json()))
    dry = client.post("/api/v1/admin/rbac/backfill?dry_run=true", headers=ah)
    log.append(_log_entry("POST", "/api/v1/admin/rbac/backfill?dry_run=true", dry.status_code, dry.json()))
    run = client.post("/api/v1/admin/rbac/backfill?dry_run=false", headers=ah)
    log.append(_log_entry("POST", "/api/v1/admin/rbac/backfill?dry_run=false", run.status_code, run.json()))

    prev_rbac = settings.rbac_policy_enforcement
    prev_dispatch = settings.casbin_dispatch_pilot_enforcement
    settings.rbac_policy_enforcement = True
    settings.casbin_dispatch_pilot_enforcement = False
    reset_pilot_policy_cache()

    admin_trip = client.post("/api/v1/trips", headers=ah, json={"load_ids": []})
    trip_id = int(admin_trip.json()["id"])
    log.append(_log_entry("POST", "/api/v1/trips", admin_trip.status_code, {"id": trip_id}))
    disp = client.put(
        f"/api/v1/trips/{trip_id}/assignment",
        headers=dispatcher_headers(rbac_api_world),
        json={"driver_id": None, "truck_id": None, "trailer_id": None},
    )
    log.append(
        _log_entry(
            "PUT",
            f"/api/v1/trips/{trip_id}/assignment (dispatcher, rbac on)",
            disp.status_code,
            disp.json(),
        )
    )
    ro = client.put(
        f"/api/v1/trips/{trip_id}/assignment",
        headers=member_headers(rbac_api_world),
        json={"driver_id": None, "truck_id": None, "trailer_id": None},
    )
    log.append(
        _log_entry(
            "PUT",
            f"/api/v1/trips/{trip_id}/assignment (read-only member, rbac on)",
            ro.status_code,
            ro.json(),
        )
    )

    settings.rbac_policy_enforcement = False
    settings.casbin_dispatch_pilot_enforcement = False
    reset_pilot_policy_cache()
    trip2 = client.post("/api/v1/trips", headers=member_headers(rbac_api_world), json={"load_ids": []})
    log.append(_log_entry("POST", "/api/v1/trips (rbac off, member)", trip2.status_code, trip2.json()))
    if trip2.status_code == 201:
        tid2 = int(trip2.json()["id"])
        mem_assign = client.put(
            f"/api/v1/trips/{tid2}/assignment",
            headers=member_headers(rbac_api_world),
            json={"driver_id": None, "truck_id": None, "trailer_id": None},
        )
        body = mem_assign.json() if mem_assign.headers.get("content-type", "").startswith("application/json") else {}
        log.append(
            _log_entry(
                "PUT",
                f"/api/v1/trips/{tid2}/assignment (rbac off, member)",
                mem_assign.status_code,
                body,
            )
        )

    settings.rbac_policy_enforcement = prev_rbac
    settings.casbin_dispatch_pilot_enforcement = prev_dispatch
    reset_pilot_policy_cache()

    assert disp.status_code == 200
    assert ro.status_code == 403
    assert ro.json()["detail"]["code"] == "AUTHZ_FORBIDDEN"

    LOG_PATH.write_text(json.dumps({"entries": log}, indent=2), encoding="utf-8")
