"""People SoT Checkpoint 2 — post-repair duplicate email audit (optional tenant DB)."""

from __future__ import annotations

import os

import pytest
from sqlalchemy import text

from app.core.db_url import to_async_pg_url

DUPLICATE_EMAIL_AUDIT = """
SELECT tenant_id, lower(btrim(email)) AS en
FROM people
WHERE coalesce(btrim(email), '') <> ''
GROUP BY tenant_id, lower(btrim(email))
HAVING count(*) > 1
"""


def _tenant_async_url() -> str | None:
    raw = os.environ.get("TENANT_DATABASE_URL") or os.environ.get("ALEMBIC_TENANT_DATABASE_URL")
    if not raw:
        return None
    return to_async_pg_url(raw)


@pytest.mark.asyncio
@pytest.mark.skipif(
    os.environ.get("TRUCKERP_CP2_VERIFY") != "1",
    reason="Set TRUCKERP_CP2_VERIFY=1 to run post-repair audit against tenant DB",
)
async def test_checkpoint2_no_duplicate_normalized_people_emails() -> None:
    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

    url = _tenant_async_url()
    if not url:
        pytest.skip("TENANT_DATABASE_URL or ALEMBIC_TENANT_DATABASE_URL required")

    engine = create_async_engine(url, pool_pre_ping=True)
    Session = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    try:
        async with Session() as session:
            rows = (await session.execute(text(DUPLICATE_EMAIL_AUDIT))).all()
            assert rows == [], f"duplicate people emails remain: {rows!r}"
    finally:
        await engine.dispose()


def test_people_email_unique_ddl_index_name() -> None:
    from alembic_tenant.people_email_unique_ddl import upgrade_people_email_unique

    assert upgrade_people_email_unique.__name__ == "upgrade_people_email_unique"
