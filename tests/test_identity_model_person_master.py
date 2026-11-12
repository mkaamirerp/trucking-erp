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
async def test_invite_person_is_found_or_created_before_the_login():
    from app.services.people_workspace import find_or_create_person_for_workspace_invite as f

    existing = SimpleNamespace(id=9)
    db = MagicMock()
    db.scalar = AsyncMock(return_value=existing)
    puser = SimpleNamespace(id="u1", email="x@y.com", first_name=None, last_name=None, username="Bob Employee")
    person, created = await f(db, tenant_id=1, platform_user=puser, actor_user_id=None)
    assert person is existing and created is False


def test_sync_core_creates_logins_with_person_id_and_no_names():
    # The email invite route was removed (only door into People = onboarding); sync core is the remaining
    # in-app login writer besides the seed.
    import inspect
    from app.services import tenant_auth_sync_core

    for mod in (tenant_auth_sync_core,):
        src = inspect.getsource(mod)
        start = src.index("TenantUser(")
        block = src[start : src.index(")\n", start + 200)]
        assert "person_id=" in block, mod.__name__
        assert "first_name" not in block and "last_name" not in block, mod.__name__
