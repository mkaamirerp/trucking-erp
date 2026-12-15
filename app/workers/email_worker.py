"""Email worker process (separate container, same backend image): ``python -m app.workers.email_worker``.

Every few seconds, for each ACTIVE tenant whose database already has the email tables (em03): recover expired leases (handed-over ->
uncertain, otherwise deferred), delete expired/finished payloads, then claim and send due requests per mailbox connection.
One tenant failing never stops the others. A heartbeat file is written after every full pass; ``--health`` exits 0 only when the
heartbeat is fresh, which the container HEALTHCHECK uses. SIGTERM finishes the current request, then exits (leases cover a kill).
No Gmail intake, no inbound mail, no mailbox reading."""
from __future__ import annotations

import asyncio
import logging
import os
import signal
import sys
import time
from pathlib import Path
from typing import Awaitable, Callable

HEARTBEAT = Path(os.environ.get("EMAIL_WORKER_HEARTBEAT", "/tmp/email_worker.heartbeat"))
HEALTH_MAX_AGE = float(os.environ.get("EMAIL_WORKER_HEALTH_MAX_AGE_SECONDS", "60"))


def heartbeat_age() -> float:
    try:
        return time.time() - float(HEARTBEAT.read_text().split()[0])
    except Exception:
        return float("inf")


def health() -> int:
    return 0 if heartbeat_age() <= HEALTH_MAX_AGE else 1


# The container HEALTHCHECK runs in a fresh process that has NOT loaded the SSM secrets (only the worker process sources them in
# scripts/start_email_worker_with_ssm.sh). Answer --health here, before any app import: app settings require DATABASE_URL and
# would crash the probe (unhealthy for 17 h on Demo, 2026-12-14, while the worker itself was running fine).
if __name__ == "__main__" and "--health" in sys.argv:
    sys.exit(health())

from sqlalchemy import select, text  # noqa: E402
from sqlalchemy.ext.asyncio import AsyncSession  # noqa: E402

from app.services.email_send import worker as wk  # noqa: E402

log = logging.getLogger("email_worker")
INTERVAL = float(os.environ.get("EMAIL_WORKER_INTERVAL_SECONDS", "5"))
_stop = False


async def has_email_tables(db: AsyncSession) -> bool:
    return bool(await db.scalar(text("SELECT to_regclass('public.email_send_requests') IS NOT NULL AND to_regclass('public.mailbox_connections') IS NOT NULL")))


async def run_tenant(db: AsyncSession, tenant_id: int, worker_id: str, store, **kw) -> dict[int, str]:
    if not await has_email_tables(db):
        return {}
    return await wk.run_once(db, tenant_id, worker_id, store, **kw)


async def one_pass(tenant_ids: list[int], open_session: Callable[[int], "AsyncContext"], store_for: Callable[[int], object], worker_id: str, **kw) -> dict:
    stats = {"tenants": 0, "processed": 0, "errors": 0}
    for tid in tenant_ids:
        if _stop:
            break
        try:
            async with open_session(tid) as db:
                done = await run_tenant(db, tid, worker_id, store_for(tid), **kw)
            stats["tenants"] += 1
            stats["processed"] += len(done)
        except Exception as exc:        # isolate: log the class only, never the message (it can carry addresses)
            stats["errors"] += 1
            log.error("tenant %s pass failed: %s", tid, type(exc).__name__)
    return stats


async def main() -> None:
    global _stop
    from app.core.config import settings
    from app.core.database import AsyncSessionLocal
    from app.deps import tenant_db as td
    from app.models.platform import PlatformTenant
    from app.services.email_send.credential_store import SsmCredentialStore
    from sqlalchemy.ext.asyncio import async_sessionmaker

    env = (os.environ.get("EMAIL_SSM_ENV") or os.environ.get("SSM_ENV") or "").strip().lower()
    if not env:
        log.error("SSM_ENV is not set; the worker cannot read mailbox credentials"); sys.exit(2)
    kms = os.environ.get("EMAIL_SSM_KMS_KEY_ID") or None
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, lambda: globals().__setitem__("_stop", True))

    def open_session(tid: int):
        class _Ctx:
            async def __aenter__(self_):
                async with AsyncSessionLocal() as pdb:
                    t = await pdb.scalar(select(PlatformTenant).where(PlatformTenant.id == tid).limit(1))
                if not t or t.status != "ACTIVE" or t.db_status != "READY" or not t.db_name:
                    raise RuntimeError("tenant not ready")
                eng = td._get_or_create_tenant_engine(td._tenant_url_for_db_name(t.db_name))
                self_.s = async_sessionmaker(eng, expire_on_commit=False, class_=AsyncSession)()
                return self_.s

            async def __aexit__(self_, *a):
                await self_.s.close()
        return _Ctx()

    worker_id = wk.new_worker_id()
    log.info("email worker %s started (interval %ss)", worker_id, INTERVAL)
    while not _stop:
        async with AsyncSessionLocal() as pdb:
            ids = [r[0] for r in (await pdb.execute(select(PlatformTenant.id).where(PlatformTenant.status == "ACTIVE", PlatformTenant.db_status == "READY"))).all()]
        stats = await one_pass(ids, open_session, lambda tid: SsmCredentialStore.from_settings(tid, env=env, region=settings.aws_region, kms_key_id=kms), worker_id)
        HEARTBEAT.write_text(f"{time.time()} {stats}")
        if stats["processed"] == 0:
            await asyncio.sleep(INTERVAL)
    log.info("email worker stopping")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    if "--health" in sys.argv:
        sys.exit(health())
    asyncio.run(main())
