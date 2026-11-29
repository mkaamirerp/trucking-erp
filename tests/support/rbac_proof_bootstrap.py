"""Bootstrap disposable RBAC proof tenants on platform + tmp tenant DBs (never tenant_demo)."""

from __future__ import annotations

import json
import os
import sys
import uuid
from contextlib import ExitStack
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.core.db_url import to_sync_pg_url
from datetime import datetime, timezone

from app.models.platform import PlatformTenant
from app.utils.password import hash_password
from tests.support.integration_isolation import temporary_check_database
from tests.support.rbac_disposable import (
    alembic_tenant,
    rebind_platform_async_engine,
    resolve_database_url,
    resolve_postgres_admin_url,
)

_SLUG = "rbacapi"
_NO_RBAC_SLUG = "rbacapinorbac"
from app.core.config import settings as _settings

_MIGRATION_RBAC = _settings.tenant_alembic_target_rev  # the single Tenant head
_MIGRATION_PRE_RBAC = _settings.tenant_alembic_target_rev
ADMIN_EMAIL = "rbac-proof-admin@truckerp.me"
PROOF_PASSWORD = os.environ.get("RBAC_PROOF_PASSWORD", "RbacProof2026!")


def _db_name(url: str) -> str:
    from urllib.parse import urlparse

    return (urlparse(url).path or "").lstrip("/").split("?", 1)[0]


def bootstrap_proof_world(stack: ExitStack) -> dict:
    os.environ.setdefault("TRUCKERP_DEV_PLAYGROUND", "1")
    if os.environ.get("TEST_BYPASS_AUTH") == "1":
        raise RuntimeError("RBAC proof bootstrap must not use TEST_BYPASS_AUTH")

    platform_url = resolve_database_url()
    postgres_admin_url = resolve_postgres_admin_url()
    rebind_platform_async_engine(database_url=platform_url, postgres_admin_url=postgres_admin_url)

    home_sync = stack.enter_context(temporary_check_database(admin_url=postgres_admin_url))
    home_db = _db_name(home_sync)
    home_async = home_sync.replace("postgresql://", "postgresql+asyncpg://", 1)
    env = {"ALEMBIC_TENANT_DATABASE_URL": home_async, "TENANT_DATABASE_URL": home_async}
    up = alembic_tenant(env, "upgrade", _MIGRATION_RBAC)
    if up.returncode != 0:
        raise RuntimeError(up.stderr or up.stdout)

    norbac_sync = stack.enter_context(temporary_check_database(admin_url=postgres_admin_url))
    norbac_db = _db_name(norbac_sync)
    norbac_async = norbac_sync.replace("postgresql://", "postgresql+asyncpg://", 1)
    env_nr = {"ALEMBIC_TENANT_DATABASE_URL": norbac_async, "TENANT_DATABASE_URL": norbac_async}
    up_nr = alembic_tenant(env_nr, "upgrade", _MIGRATION_PRE_RBAC)
    if up_nr.returncode != 0:
        raise RuntimeError(up_nr.stderr or up_nr.stdout)
    # the "company without RBAC" is a fully migrated database whose rbac_* tables are dropped
    from tests.support.rbac_admin_api_world import _drop_rbac_tables

    _drop_rbac_tables(norbac_sync)

    pw_hash = hash_password(PROOF_PASSWORD)
    engine = create_engine(to_sync_pg_url(platform_url), pool_pre_ping=True)
    Session = sessionmaker(bind=engine)
    try:
        with Session() as db:
            for slug in (_SLUG, _NO_RBAC_SLUG):
                db.execute(text("DELETE FROM platform_tenants WHERE slug = :s"), {"s": slug})
            db.commit()

            home = PlatformTenant(
                name="rbac api home", slug=_SLUG, status="ACTIVE", db_name=home_db, db_status="READY",
                tenant_auth_mode="tenant",
            )
            norbac = PlatformTenant(
                name="rbac api no rbac", slug=_NO_RBAC_SLUG, status="ACTIVE", db_name=norbac_db, db_status="READY",
                tenant_auth_mode="tenant",
            )
            db.add_all([home, norbac])
            db.commit()
            home_id, norbac_id = int(home.id), int(norbac.id)

        # The admin signs in with a company login (people + tenant_users in each company database).
        for sync_url, tid in ((home_sync, home_id), (norbac_sync, norbac_id)):
            eng = create_engine(to_sync_pg_url(sync_url), pool_pre_ping=True)
            try:
                with eng.begin() as conn:
                    pid = conn.execute(
                        text(
                            "INSERT INTO people (tenant_id, first_name, last_name, email, status, created_at, updated_at) "
                            "VALUES (:t, 'RBAC', 'Admin', :e, 'ACTIVE', now(), now()) RETURNING id"
                        ),
                        {"t": tid, "e": ADMIN_EMAIL},
                    ).scalar_one()
                    conn.execute(
                        text(
                            "INSERT INTO tenant_users (tenant_id, email_norm, password_hash, status, workspace_status, "
                            "workspace_role, person_id, created_at, updated_at) "
                            "VALUES (:t, :e, :h, 'ACTIVE', 'active', 'TENANT_ADMIN', :p, now(), now())"
                        ),
                        {"t": tid, "e": ADMIN_EMAIL, "h": pw_hash, "p": pid},
                    )
            finally:
                eng.dispose()
        return {
            "admin_email": ADMIN_EMAIL,
            "admin_password": PROOF_PASSWORD,
            "home_slug": _SLUG,
            "norbac_slug": _NO_RBAC_SLUG,
            "home_id": home_id,
            "home_db": home_db,
            "norbac_db": norbac_db,
        }
    finally:
        engine.dispose()


def write_proof_env(path: Path, meta: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(meta, indent=2), encoding="utf-8")


def default_proof_env_path() -> Path:
    return Path(__file__).resolve().parents[2] / "docs/mockups/rbac_step3_proof/proof_env.json"


def main() -> int:
    with ExitStack() as stack:
        meta = bootstrap_proof_world(stack)
        out_path = Path(os.environ.get("RBAC_PROOF_ENV_FILE", str(default_proof_env_path())))
        write_proof_env(out_path, meta)
        print(json.dumps(meta, indent=2))
        print(f"Wrote {out_path}", file=sys.stderr)
        print("Keeping disposable DBs alive until Ctrl+C…", file=sys.stderr)
        try:
            import time

            while True:
                time.sleep(3600)
        except KeyboardInterrupt:
            return 0


if __name__ == "__main__":
    raise SystemExit(main())
