"""Permanent people.user_id: search normalization, DB default, immutability, PATCH forbid."""

from __future__ import annotations

import os
import re
import uuid

import pytest
from pydantic import ValidationError
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

import app.main  # noqa: F401 — configure ORM mappers before Person queries

from app.core.db_url import to_async_pg_url
from app.models.person import PEOPLE_STATUS_ACTIVE, Person
from app.schemas.people_workspace import PeopleCorePatch
from app.services.people_workspace import normalize_user_id_search_term, people_search_filter


def _tenant_async_url() -> str | None:
    raw = os.environ.get("TENANT_DATABASE_URL") or os.environ.get("ALEMBIC_TENANT_DATABASE_URL")
    if not raw:
        return None
    return to_async_pg_url(raw)


REQUIRES_TENANT_DB = _tenant_async_url() is None


class TestNormalizeUserIdSearchTerm:
    def test_raw_hex(self) -> None:
        hex_id = "a" * 24
        assert normalize_user_id_search_term(hex_id) == hex_id
        assert normalize_user_id_search_term(hex_id.upper()) == hex_id

    def test_truckerp_prefix(self) -> None:
        hex_id = "b" * 24
        assert normalize_user_id_search_term(f"truckerp|{hex_id}") == hex_id
        assert normalize_user_id_search_term(f"TRUCKERP|{hex_id.upper()}") == hex_id

    def test_rejects_partial(self) -> None:
        assert normalize_user_id_search_term("abc") is None
        assert normalize_user_id_search_term("truckerp|abc") is None


async def _demo_tenant_id_from_people(session: AsyncSession) -> int:
    row = await session.scalar(select(Person.tenant_id).limit(1))
    assert row is not None
    return int(row)


@pytest.mark.skipif(REQUIRES_TENANT_DB, reason="TENANT_DATABASE_URL required")
@pytest.mark.asyncio
async def test_new_person_gets_user_id_from_db_default() -> None:
    url = _tenant_async_url()
    assert url is not None
    engine = create_async_engine(url, pool_pre_ping=True)
    Session = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    marker = f"uid.{uuid.uuid4().hex[:8]}"
    try:
        async with Session() as session:
            tenant_id = await _demo_tenant_id_from_people(session)
            person = Person(
                tenant_id=tenant_id,
                first_name="UserId",
                last_name=marker,
                status=PEOPLE_STATUS_ACTIVE,
            )
            session.add(person)
            await session.commit()
            await session.refresh(person)
            assert person.user_id
            assert len(person.user_id) == 24
            assert re.fullmatch(r"[0-9a-f]{24}", person.user_id)
    finally:
        async with Session() as session:
            await session.execute(
                text("DELETE FROM people WHERE tenant_id = :tid AND last_name = :ln"),
                {"tid": tenant_id, "ln": marker},
            )
            await session.commit()
        await engine.dispose()


@pytest.mark.skipif(REQUIRES_TENANT_DB, reason="TENANT_DATABASE_URL required")
@pytest.mark.asyncio
async def test_search_filter_exact_user_id() -> None:
    url = _tenant_async_url()
    assert url is not None
    engine = create_async_engine(url, pool_pre_ping=True)
    Session = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    marker = f"srch.{uuid.uuid4().hex[:8]}"
    try:
        async with Session() as session:
            tenant_id = await _demo_tenant_id_from_people(session)
            person = Person(
                tenant_id=tenant_id,
                first_name="Search",
                last_name=marker,
                status=PEOPLE_STATUS_ACTIVE,
            )
            session.add(person)
            await session.commit()
            await session.refresh(person)
            uid = person.user_id
            stmt = select(Person).where(Person.tenant_id == tenant_id)
            by_raw = await session.scalar(people_search_filter(stmt, q=uid))
            assert by_raw is not None
            assert by_raw.id == person.id
            by_prefixed = await session.scalar(people_search_filter(stmt, q=f"truckerp|{uid}"))
            assert by_prefixed is not None
            assert by_prefixed.id == person.id
            partial = await session.scalar(people_search_filter(stmt, q=uid[:12]))
            assert partial is None or partial.id != person.id
    finally:
        async with Session() as session:
            await session.execute(
                text("DELETE FROM people WHERE tenant_id = :tid AND last_name = :ln"),
                {"tid": tenant_id, "ln": marker},
            )
            await session.commit()
        await engine.dispose()


@pytest.mark.skipif(REQUIRES_TENANT_DB, reason="TENANT_DATABASE_URL required")
@pytest.mark.asyncio
async def test_user_id_immutable_at_database() -> None:
    url = _tenant_async_url()
    assert url is not None
    engine = create_async_engine(url, pool_pre_ping=True)
    Session = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    marker = f"imm.{uuid.uuid4().hex[:8]}"
    try:
        async with Session() as session:
            tenant_id = await _demo_tenant_id_from_people(session)
            person = Person(
                tenant_id=tenant_id,
                first_name="Immut",
                last_name=marker,
                status=PEOPLE_STATUS_ACTIVE,
            )
            session.add(person)
            await session.commit()
            pid = int(person.id)
        async with Session() as session:
            with pytest.raises(DBAPIError):
                await session.execute(
                    text("UPDATE people SET user_id = 'x' WHERE tenant_id = :tid AND id = :pid"),
                    {"tid": tenant_id, "pid": pid},
                )
                await session.commit()
    finally:
        async with Session() as session:
            await session.execute(
                text("DELETE FROM people WHERE tenant_id = :tid AND last_name = :ln"),
                {"tid": tenant_id, "ln": marker},
            )
            await session.commit()
        await engine.dispose()


def test_people_core_patch_rejects_user_id() -> None:
    with pytest.raises(ValidationError):
        PeopleCorePatch(user_id="abcdefghijklmnopqrstuvwx")
