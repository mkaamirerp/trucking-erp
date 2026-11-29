#!/usr/bin/env python3
"""Encrypt and scrub legacy plain tax numbers in person_applications (one-time / occasional).

Requires PII_ENCRYPTION_KEY (same as API).

  docker exec truckerp-api bash -lc \\
    'set -a && . /run/secrets/truckerp.env && set +a && cd /app && \\
     python -m app.scripts.backfill_person_application_tax_pii --tenant-id 53'
"""

from __future__ import annotations

import argparse
import asyncio
import os
import sys

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.db_url import to_async_pg_url
import app.models.application_access_token  # noqa: F401 — ORM registry for PersonApplication relationships
from app.models.person_application import PersonApplication
from app.services.person_application_tax_pii import backfill_person_application_tax_pii
from app.utils.pii_encryption import pii_encryption_configured


def _tenant_url() -> str:
    raw = os.environ.get("ALEMBIC_TENANT_DATABASE_URL") or os.environ.get("TENANT_DATABASE_URL")
    if not raw:
        raise SystemExit("ALEMBIC_TENANT_DATABASE_URL or TENANT_DATABASE_URL required")
    return to_async_pg_url(raw)


async def _run(tenant_id: int, *, dry_run: bool) -> int:
    if not pii_encryption_configured():
        print("PII_ENCRYPTION_KEY is missing or invalid — aborting.", file=sys.stderr)
        return 2

    engine = create_async_engine(_tenant_url(), pool_pre_ping=True)
    Session = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    updated = 0
    scanned = 0
    try:
        async with Session() as db:
            apps = (
                await db.scalars(
                    select(PersonApplication)
                    .where(PersonApplication.tenant_id == tenant_id)
                    .order_by(PersonApplication.id)
                )
            ).all()
            for app in apps:
                scanned += 1
                if backfill_person_application_tax_pii(app):
                    updated += 1
                    if not dry_run:
                        await db.flush()
            if dry_run:
                await db.rollback()
                print(f"dry-run: scanned={scanned} would_update={updated}")
                return 0
            await db.commit()
        print(f"backfill complete: scanned={scanned} updated={updated}")
        return 0
    finally:
        await engine.dispose()


def main() -> None:
    p = argparse.ArgumentParser(description="Encrypt and scrub legacy tax id values in person_applications")
    p.add_argument("--tenant-id", type=int, required=True)
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()
    raise SystemExit(asyncio.run(_run(args.tenant_id, dry_run=args.dry_run)))


if __name__ == "__main__":
    main()
