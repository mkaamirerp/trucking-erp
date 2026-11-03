"""RBAC table presence checks (optional per-tenant rollout)."""

from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


async def tenant_has_rbac_schema(db: AsyncSession) -> bool:
    val = await db.scalar(
        text(
            "SELECT EXISTS (SELECT 1 FROM information_schema.tables "
            "WHERE table_schema = 'public' AND table_name = 'rbac_policies')"
        )
    )
    return bool(val)
