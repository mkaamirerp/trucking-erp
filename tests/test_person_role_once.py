"""Item 3 Part B: a person holds each role once. Runs on demo; everything is rolled back."""
from __future__ import annotations

import os

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.db_url import to_sync_pg_url
from app.models.person import Person, PersonRole
import app.main  # noqa: F401  (registers every model)
from app.models.tenant_auth import TenantUser


def test_same_role_twice_for_one_person_is_refused():
    engine = create_engine(to_sync_pg_url(os.environ["TENANT_DATABASE_URL"]))
    try:
        with Session(engine) as db:
            actor_id = int(os.environ["TRUCKERP_TEST_ACTOR_MEMBER_ID"])
            company = db.scalar(select(TenantUser.tenant_id).where(TenantUser.id == actor_id))
            person = Person(tenant_id=company, first_name="TEST-Role", last_name="Once")
            db.add(person)
            db.flush()
            db.add(PersonRole(tenant_id=company, person_id=person.id, role_code="DRIVER", is_active=True))
            db.flush()
            db.add(PersonRole(tenant_id=company, person_id=person.id, role_code="DRIVER", is_active=False))
            with pytest.raises(IntegrityError, match="uq_person_roles_tenant_person_role"):
                db.flush()
            db.rollback()
            assert db.scalar(select(Person.id).where(Person.first_name == "TEST-Role")) is None
    finally:
        engine.dispose()
