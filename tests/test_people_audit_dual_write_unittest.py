"""write_people_patch_audit writes one audit_events row and nothing else; `required` controls best effort."""
from __future__ import annotations

import asyncio
import unittest

# Ensure SQLAlchemy class registry includes relationship targets referenced by string name.
import app.models.application_access_token  # noqa: F401
import app.models.person_application  # noqa: F401

from app.models.tenant_audit_event import AuditEvent
from app.services.people_directory.audit import write_people_patch_audit


class _Savepoint:
    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False


class FakeAsyncSession:
    def __init__(self, *, fail_add: bool = False):
        self.fail_add = fail_add
        self.added = []

    def add(self, row):
        if self.fail_add:
            raise RuntimeError("audit insert failed")
        self.added.append(row)

    async def flush(self):
        pass

    def begin_nested(self):
        return _Savepoint()


def _write(db, **kw):
    asyncio.run(
        write_people_patch_audit(
            db,
            tenant_id=1,
            person_id=35,
            actor_user_id=1,
            changed={"email": {"before": "a", "after": "b"}},
            ip="1.2.3.4",
            user_agent="ua",
            **kw,
        )
    )


class TestPeopleAuditSingleWrite(unittest.TestCase):
    def test_writes_only_audit_events(self):
        db = FakeAsyncSession()
        _write(db)
        self.assertEqual([type(x) for x in db.added], [AuditEvent])
        self.assertEqual(db.added[0].changed_fields, {"email": {"before": "a", "after": "b"}})

    def test_required_failure_raises_and_optional_failure_does_not(self):
        with self.assertRaises(RuntimeError):
            _write(FakeAsyncSession(fail_add=True), required=True)
        _write(FakeAsyncSession(fail_add=True))


if __name__ == "__main__":
    unittest.main()
