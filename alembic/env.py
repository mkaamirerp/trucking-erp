

from __future__ import annotations

# LEGACY TREE GUARD (owner direction 2026-11-21): this is the retired pre-split migration tree. Neither the Platform DB
# nor any Tenant DB is managed from here. Use `alembic -c alembic_platform.ini` or `alembic -c alembic_tenant.ini`.
# A bare `alembic ...` picks up the root alembic.ini and therefore this tree; refuse unless explicitly overridden.
import os as _os  # noqa: E402

if _os.getenv("TRUCKERP_ALLOW_LEGACY_ALEMBIC") != "1":
    raise SystemExit(
        "REFUSED: alembic/ is the legacy migration tree and must not be run. "
        "Use alembic_platform.ini (Platform DB) or alembic_tenant.ini (Tenant DB). "
        "(Archaeology only: TRUCKERP_ALLOW_LEGACY_ALEMBIC=1.)"
    )

from pathlib import Path
from dotenv import load_dotenv
load_dotenv(Path(__file__).resolve().parents[1] / ".env")




import asyncio
import os
from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config

# Alembic Config object
config = context.config

# Logging
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# ---- Import your metadata ----
# This MUST point to your declarative Base
from app.models.base import Base  # noqa: E402
import app.models  # noqa: F401

target_metadata = Base.metadata


def get_database_url() -> str:
    url = os.getenv("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL is not set. Put it in /home/admin/trucking_erp/.env")
    return url


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode."""
    url = get_database_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        compare_type=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    """Run migrations in 'online' mode with async engine."""
    configuration = config.get_section(config.config_ini_section) or {}
    configuration["sqlalchemy.url"] = get_database_url()

    connectable = async_engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_migrations_online())
