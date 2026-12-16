"""Fleet "Email to…" (owner 2026-12-16), throwaway group: the company's master email sends the saved file as an attachment.
Simulated: Google. Real: schema, queue, sender resolution, worker. No real mail is sent."""
from __future__ import annotations

import io
from email import message_from_bytes

import pytest
from PIL import Image

from app.services import fleet_registration_document as documents
from app.services.email_send import mailbox_setup as ms, worker as wk
from app.services.email_send.department import queue_department_email
from tests.test_email_oauth_cycle import (  # noqa: F401  (fixtures and helpers shared with the OAuth cycle tests)
    MAIN, MASTER_KEY, PAYROLL, T, T2, Providers, configured, connect, db, one, pytestmark, scratch_db,
)


@pytest.fixture(autouse=True)
def wired(db, monkeypatch):  # noqa: F811
    async def own_session(_tenant_id):
        yield db
    monkeypatch.setattr("app.services.email_send.department.open_tenant_session_by_id", own_session)


@pytest.mark.asyncio
async def test_saved_file_goes_from_the_master_email_as_an_attachment_and_another_companys_file_never_does(db):  # noqa: F811
    prov, store = Providers(), ms.LocalCredentialStore()
    await connect(db, prov, store, "google", MAIN, "RT-main", master=True)
    prov.sent.clear()
    buf = io.BytesIO()
    Image.new("RGB", (40, 30), "white").save(buf, "PNG")
    await documents.save_registration_document(db, T, "pytest", "truck", 1, buf.getvalue(), "r.png")
    mine = (await documents.latest_document(db, T, "truck", 1, "registration")).id
    await documents.save_registration_document(db, T2, "pytest", "truck", 1, buf.getvalue(), "r.png")
    theirs = (await documents.latest_document(db, T2, "truck", 1, "registration")).id

    async def send(doc_id, n):
        q = await queue_department_email(
            tenant_id=T, module="general", template_key="fleet_document", to="second.account@example.org",
            params={"subject": "Truck 001 registration", "body": "Attached.", "attachment": {"fleet_document_id": doc_id, "tenant_slug": "pytest"}},
            event="fleet_document", source_type="truck", source_id=1, event_unique=n, actor_system="fleet")
        await wk.run_once(db, T, "w-1", store, payload_master=MASTER_KEY, oauth_factory=prov.factory())
        return await one(db, "SELECT state FROM email_send_requests WHERE id=:i", i=q.request_id)

    assert await send(mine, "a") == "accepted"
    [part] = [p for p in message_from_bytes(prov.sent[-1]["raw"]).walk() if p.get_filename()]
    assert (part.get_filename(), part.get_content_type()) == ("registration.png", "image/png")
    assert part.get_payload(decode=True) == buf.getvalue() and prov.sent[-1]["account"] == MAIN
    assert await send(theirs, "b") == "blocked"
    assert len(prov.sent) == 1
    # nothing is tied to one address: give General / Info its own account and the same send leaves from it
    await connect(db, prov, store, "google", PAYROLL, "RT-gen", depts=["general"])
    prov.sent.clear()
    assert await send(mine, "c") == "accepted" and prov.sent[-1]["account"] == PAYROLL
