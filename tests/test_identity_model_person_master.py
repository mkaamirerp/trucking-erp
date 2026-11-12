"""Locked identity model (docs/auth/TENANT_IDENTITY_MODEL.md): people = master, tenant_users = login only.

Unit tests (mocked sessions / model metadata). DB-level constraint behavior was proven on a throwaway
database (see migration report) and is also asserted here through the model metadata.
"""
from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

import app.main  # noqa: F401  (registers all ORM mappers)
from app.models.tenant_auth import TenantUser


def test_tenant_users_has_no_name_columns_and_enforces_person_link():
    cols = TenantUser.__table__.c
    assert "first_name" not in cols and "last_name" not in cols
    assert cols.person_id.nullable is False
    fks = {fk.constraint.name: fk for fk in TenantUser.__table__.foreign_keys}
    fk = fks["fk_tenant_users_person_id"]
    assert fk.column.table.name == "people" and fk.column.name == "id"
    assert fk.ondelete == "RESTRICT"
    uqs = {c.name: [col.name for col in c.columns] for c in TenantUser.__table__.constraints if c.name}
    assert uqs["uq_tenant_users_person_id"] == ["person_id"]


@pytest.mark.asyncio
async def test_me_shows_renamed_person_name():
    from app.deps.auth import CurrentUser
    from app.routers.auth import auth_me

    tenant = SimpleNamespace(id=1, slug="acme", name="Acme", tenant_auth_mode="tenant", company_profile=None)
    platform_user = SimpleNamespace(
        id="p1", email="e@x.com", first_name="Stub", last_name="Stub", theme="dark", is_email_verified=True, username=None
    )
    tu = SimpleNamespace(id=5, email_norm="e@x.com", theme="dark")
    person = SimpleNamespace(first_name="Bob", last_name="Owner")
    cur = CurrentUser(
        user=platform_user, tenant=tenant, role="TENANT_MEMBER", member_id=1,
        tenant_user=tu, tenant_local_member_id=5, person=person,
    )
    with patch("app.routers.auth._account_setup_missing", return_value=(False, [], "US")):
        assert (await auth_me(cur, db=MagicMock()))["first_name"] == "Bob"
        person.first_name, person.last_name = "Roberta", "Employee2"  # rename in People
        out = await auth_me(cur, db=MagicMock())
    assert (out["first_name"], out["last_name"]) == ("Roberta", "Employee2")
    assert out["email"] == "e@x.com"  # sign-in email stays the login's


def test_load_audit_actor_name_comes_from_person_with_platform_fallback():
    from app.deps.load_audit_actor import signed_in_actor_label

    platform = SimpleNamespace(first_name="Plat", last_name="Form")
    tu = SimpleNamespace(id=1)
    cur = SimpleNamespace(tenant_user=tu, user=platform, person=SimpleNamespace(first_name="Per", last_name="Son"))
    assert signed_in_actor_label(cur) == "Per Son"
    cur.person = None
    assert signed_in_actor_label(cur) == "Plat Form"
    cur.tenant_user = None
    assert signed_in_actor_label(cur) == "Plat Form"


@pytest.mark.asyncio
async def test_seed_creator_insert_links_person_and_writes_no_names():
    from app.services import tenant_provisioning as tp

    captured: list[str] = []

    class Res:
        def scalar_one_or_none(self): return 11   # existing person
        def scalar_one(self): return 22

    class Conn:
        async def execute(self, stmt, params=None):
            captured.append(str(stmt))
            return Res()

    class Begin:
        async def __aenter__(self): return Conn()
        async def __aexit__(self, *a): return False

    engine = MagicMock()
    engine.begin = lambda: Begin()
    engine.dispose = AsyncMock()
    with patch.object(tp, "create_async_engine", return_value=engine):
        out = await tp._seed_tenant_creator("postgresql://x/y", 1, "puid", "A", "B", "a@b.com", password_hash="h")
    assert out == 22
    sql = next(c for c in captured if "INSERT INTO tenant_users" in c)
    assert "person_id" in sql and "first_name" not in sql and "last_name" not in sql


@pytest.mark.asyncio
async def test_sync_finds_existing_person_by_platform_user_id_then_unique_email():
    from app.services.tenant_auth_sync_core import _find_existing_person

    by_uid = SimpleNamespace(id=9)
    db = MagicMock()
    db.scalar = AsyncMock(return_value=by_uid)
    assert await _find_existing_person(db, tenant_id=1, platform_user_id="u1", email_norm="x@y.com") is by_uid

    one = SimpleNamespace(id=5)
    db = MagicMock()
    db.scalar = AsyncMock(return_value=None)
    db.scalars = AsyncMock(return_value=MagicMock(all=lambda: [one]))
    assert await _find_existing_person(db, tenant_id=1, platform_user_id="u1", email_norm="x@y.com") is one

    for rows in ([], [one, SimpleNamespace(id=6)]):  # none, or ambiguous -> no link
        db.scalars = AsyncMock(return_value=MagicMock(all=lambda r=rows: r))
        assert await _find_existing_person(db, tenant_id=1, platform_user_id="u1", email_norm="x@y.com") is None


def test_sync_core_is_link_only_never_creates_a_person():
    # Only door into People = onboarding. Sync links logins to existing people or skips.
    import inspect
    from app.services import people_workspace, tenant_auth_sync_core

    src = inspect.getsource(tenant_auth_sync_core)
    assert "find_or_create_person_for_workspace_invite" not in src
    assert "Person(" not in src
    assert "sync_skipped_no_person" in src
    assert not hasattr(people_workspace, "find_or_create_person_for_workspace_invite")
    start = src.index("TenantUser(")
    block = src[start : src.index(")\n", start + 200)]
    assert "person_id=" in block
    assert "first_name" not in block and "last_name" not in block
