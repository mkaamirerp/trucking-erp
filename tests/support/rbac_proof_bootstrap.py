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

from app.models.platform import PlatformCompanyProfile, PlatformTenant, PlatformTenantMember, PlatformUser, TenantMembership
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
_MIGRATION_RBAC = "rbac_policy_foundation_fmp"
_MIGRATION_PRE_RBAC = "dispatch_cp3_trip_movement_route_fmp"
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

    pw_hash = hash_password(PROOF_PASSWORD)
    engine = create_engine(to_sync_pg_url(platform_url), pool_pre_ping=True)
    Session = sessionmaker(bind=engine)
    try:
        with Session() as db:
            for slug in (_SLUG, _NO_RBAC_SLUG):
                db.execute(
                    text(
                        "DELETE FROM platform_tenant_members WHERE tenant_id IN "
                        "(SELECT id FROM platform_tenants WHERE slug = :s)"
                    ),
                    {"s": slug},
                )
                db.execute(
                    text(
                        "DELETE FROM tenant_memberships WHERE tenant_id IN "
                        "(SELECT id FROM platform_tenants WHERE slug = :s)"
                    ),
                    {"s": slug},
                )
                db.execute(text("DELETE FROM platform_tenants WHERE slug = :s"), {"s": slug})
            db.execute(text("DELETE FROM platform_users WHERE email = :e"), {"e": ADMIN_EMAIL})
            db.commit()

            admin = PlatformUser(
                id=str(uuid.uuid4()),
                email=ADMIN_EMAIL,
                first_name="RBAC",
                last_name="Admin",
                status="ACTIVE",
                session_version=1,
                password_hash=pw_hash,
            )
            home = PlatformTenant(
                name="rbac api home",
                slug=_SLUG,
                status="ACTIVE",
                db_name=home_db,
                db_status="READY",
                tenant_auth_mode="platform",
            )
            norbac = PlatformTenant(
                name="rbac api no rbac",
                slug=_NO_RBAC_SLUG,
                status="ACTIVE",
                db_name=norbac_db,
                db_status="READY",
                tenant_auth_mode="platform",
            )
            db.add_all([admin, home, norbac])
            db.flush()
            db.add(PlatformTenantMember(tenant_id=home.id, platform_user_id=admin.id, role="TENANT_ADMIN"))
            db.add(PlatformTenantMember(tenant_id=norbac.id, platform_user_id=admin.id, role="TENANT_ADMIN"))
            db.add(TenantMembership(user_id=admin.id, tenant_id=home.id, status="active"))
            db.add(TenantMembership(user_id=admin.id, tenant_id=norbac.id, status="active"))
            setup_at = datetime.now(timezone.utc)
            for tid in (home.id, norbac.id):
                db.add(
                    PlatformCompanyProfile(
                        tenant_id=int(tid),
                        legal_name="RBAC Proof Carrier",
                        address_street="1 Proof Lane",
                        address_city="Columbus",
                        address_region="OH",
                        address_postal="43215",
                        address_country="US",
                        company_phone="+15555550100",
                        company_email="ops@truckerp.me",
                        setup_completed_at=setup_at,
                    )
                )
            db.commit()
            return {
                "admin_email": ADMIN_EMAIL,
                "admin_password": PROOF_PASSWORD,
                "home_slug": _SLUG,
                "norbac_slug": _NO_RBAC_SLUG,
                "home_id": int(home.id),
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
