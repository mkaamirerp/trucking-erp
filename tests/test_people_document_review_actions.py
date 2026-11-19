"""People document review: ACCEPT, CLEAR (→ UPLOADED), REJECT."""

from __future__ import annotations

import os
import uuid
from datetime import datetime, timezone

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("ALLOW_TENANT_RESOLUTION_SHORTCUTS", "true")

from app.core.db_url import to_async_pg_url
from app.main import app
from app.models.people_document import (
    REVIEW_STATUS_ACCEPTED,
    REVIEW_STATUS_REJECTED,
    REVIEW_STATUS_UPLOADED,
    PeopleDocument,
)
from app.models.people_document_file import PeopleDocumentFile
from app.models.person import Person
from app.schemas.people_documents import PeopleDocumentReviewBody
from tests.support.integration_auth import (
    clear_current_user_and_tenant_overrides,
    install_host_aligned_current_user_and_tenant,
)
from tests.support.tenant_test_ids import platform_tenant_id_for_slug
from tests.support.integration_isolation import INTEGRATION_AUTH_HOST


def test_review_body_action_clear() -> None:
    body = PeopleDocumentReviewBody(action="CLEAR")
    assert body.action == "CLEAR"


def test_review_body_legacy_accepted_false_is_reject_not_clear() -> None:
    body = PeopleDocumentReviewBody(accepted=False)
    assert body.action == "REJECT"


def test_review_body_rejects_missing_action_and_accepted() -> None:
    with pytest.raises(ValidationError):
        PeopleDocumentReviewBody()


def _tenant_async_url() -> str | None:
    raw = os.environ.get("TENANT_DATABASE_URL") or os.environ.get("ALEMBIC_TENANT_DATABASE_URL")
    if not raw:
        return None
    return to_async_pg_url(raw)


REQUIRES_TENANT_DB = _tenant_async_url() is None
REQUIRES_INTEGRATION_DB = REQUIRES_TENANT_DB or not (os.environ.get("DATABASE_URL") or "").strip()
AUTH_HEADERS = {"host": INTEGRATION_AUTH_HOST}


@pytest.fixture(autouse=True)
def test_bypass_env():
    old = os.environ.get("TEST_BYPASS_AUTH")
    os.environ["TEST_BYPASS_AUTH"] = "1"
    yield
    if old is None:
        os.environ.pop("TEST_BYPASS_AUTH", None)
    else:
        os.environ["TEST_BYPASS_AUTH"] = old


@pytest.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac


@pytest.fixture
def override_auth_tenant(test_bypass_env):
    install_host_aligned_current_user_and_tenant(app)
    yield
    clear_current_user_and_tenant_overrides(app)


@pytest.fixture
async def demo_tenant_id():
    return await platform_tenant_id_for_slug()


@pytest.fixture
async def tenant_session():
    url = _tenant_async_url()
    if not url:
        pytest.skip("TENANT_DATABASE_URL or ALEMBIC_TENANT_DATABASE_URL required")
    engine = create_async_engine(url, pool_pre_ping=True)
    Session = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    try:
        async with Session() as session:
            yield session
    finally:
        await engine.dispose()


async def _attach_file(session: AsyncSession, *, tenant_id: int, doc_id: int) -> int:
    row = PeopleDocumentFile(
        tenant_id=tenant_id,
        people_document_id=doc_id,
        storage_key=f"test/people-doc/{uuid.uuid4().hex}.pdf",
        original_filename="test.pdf",
        content_type="application/pdf",
        is_active=True,
    )
    session.add(row)
    await session.flush()
    return int(row.id)


@pytest.mark.asyncio
@pytest.mark.skipif(REQUIRES_INTEGRATION_DB, reason="DATABASE_URL required")
@pytest.mark.skipif(REQUIRES_TENANT_DB, reason="tenant DB URL required")
class TestPeopleDocumentReviewActions:
    async def test_accept_clear_keeps_current_and_file(
        self,
        client: AsyncClient,
        override_auth_tenant,
        tenant_session: AsyncSession,
        demo_tenant_id: int,
    ) -> None:
        suffix = uuid.uuid4().hex[:8]
        person = Person(
            tenant_id=demo_tenant_id,
            first_name="Review",
            last_name=f"Clear{suffix}",
            email=f"pdoc.clear.{suffix}@test.invalid",
        )
        tenant_session.add(person)
        await tenant_session.flush()

        doc = PeopleDocument(
            tenant_id=demo_tenant_id,
            person_id=int(person.id),
            doc_type="dot_medical",
            title="DOT",
            status="ACTIVE",
            is_current=False,
            is_active=True,
            review_status=REVIEW_STATUS_UPLOADED,
        )
        tenant_session.add(doc)
        await tenant_session.flush()
        await _attach_file(tenant_session, tenant_id=demo_tenant_id, doc_id=int(doc.id))
        await tenant_session.commit()
        doc_id = int(doc.id)
        person_id = int(person.id)

        try:
            r_acc = await client.post(
                f"/api/v1/people-documents/{doc_id}/review",
                headers=AUTH_HEADERS,
                json={"action": "ACCEPT"},
            )
            assert r_acc.status_code == 200, r_acc.text
            assert r_acc.json()["review_status"] == REVIEW_STATUS_ACCEPTED
            assert r_acc.json()["is_current"] is True

            r_clear = await client.post(
                f"/api/v1/people-documents/{doc_id}/review",
                headers=AUTH_HEADERS,
                json={"action": "CLEAR"},
            )
            assert r_clear.status_code == 200, r_clear.text
            body = r_clear.json()
            assert body["review_status"] == REVIEW_STATUS_UPLOADED
            assert body["is_current"] is True
            assert body["reviewed_at"] is None
            assert body["reviewed_by_user_id"] is None

            files = (
                await tenant_session.execute(
                    select(PeopleDocumentFile).where(
                        PeopleDocumentFile.tenant_id == demo_tenant_id,
                        PeopleDocumentFile.people_document_id == doc_id,
                        PeopleDocumentFile.is_active.is_(True),
                    )
                )
            ).scalars().all()
            assert len(files) == 1
        finally:
            await tenant_session.execute(delete(PeopleDocumentFile).where(PeopleDocumentFile.people_document_id == doc_id))
            await tenant_session.execute(delete(PeopleDocument).where(PeopleDocument.id == doc_id))
            await tenant_session.execute(delete(Person).where(Person.id == person_id))
            await tenant_session.commit()

    async def test_reject_pending_renewal_leaves_current_mvr(
        self,
        client: AsyncClient,
        override_auth_tenant,
        tenant_session: AsyncSession,
        demo_tenant_id: int,
    ) -> None:
        suffix = uuid.uuid4().hex[:8]
        person = Person(
            tenant_id=demo_tenant_id,
            first_name="Review",
            last_name=f"Reject{suffix}",
            email=f"pdoc.reject.{suffix}@test.invalid",
        )
        tenant_session.add(person)
        await tenant_session.flush()
        person_id = int(person.id)
        now = datetime.now(timezone.utc)

        current = PeopleDocument(
            tenant_id=demo_tenant_id,
            person_id=person_id,
            doc_type="mvr",
            title="MVR",
            status="ACTIVE",
            is_current=True,
            is_active=True,
            review_status=REVIEW_STATUS_ACCEPTED,
            reviewed_at=now,
            reviewed_by_user_id=1,
        )
        pending = PeopleDocument(
            tenant_id=demo_tenant_id,
            person_id=person_id,
            doc_type="mvr",
            title="MVR renewal",
            status="ACTIVE",
            is_current=False,
            is_active=True,
            review_status=REVIEW_STATUS_UPLOADED,
        )
        tenant_session.add_all([current, pending])
        await tenant_session.flush()
        await _attach_file(tenant_session, tenant_id=demo_tenant_id, doc_id=int(current.id))
        await _attach_file(tenant_session, tenant_id=demo_tenant_id, doc_id=int(pending.id))
        await tenant_session.commit()
        current_id = int(current.id)
        pending_id = int(pending.id)

        try:
            r_rej = await client.post(
                f"/api/v1/people-documents/{pending_id}/review",
                headers=AUTH_HEADERS,
                json={"action": "REJECT"},
            )
            assert r_rej.status_code == 200, r_rej.text
            assert r_rej.json()["review_status"] == REVIEW_STATUS_REJECTED
            assert r_rej.json()["is_current"] is False

            cur = await tenant_session.get(PeopleDocument, current_id)
            assert cur is not None
            assert cur.review_status == REVIEW_STATUS_ACCEPTED
            assert cur.is_current is True
        finally:
            await tenant_session.execute(
                delete(PeopleDocumentFile).where(
                    PeopleDocumentFile.people_document_id.in_([current_id, pending_id])
                )
            )
            await tenant_session.execute(delete(PeopleDocument).where(PeopleDocument.id.in_([current_id, pending_id])))
            await tenant_session.execute(delete(Person).where(Person.id == person_id))
            await tenant_session.commit()
