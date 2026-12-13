"""Offer to hire on Demo, through the real routes: send, withdraw, new version, sign, direct attempts to change signed
terms, a refused approval that rolls back, the final approval, and the Payroll profile checked against the signed
agreement. Runs as the dev admin; the agreement signs for the company as the Director (the same as a real send).

DATA LEFT ON DEMO (agreements, audit rows and the hired Person are append-only / immutable): one applicant, Daniel
Fraser, a company driver paid per mile, hired once. Real-looking name, every field filled. Do not rerun casually.
"""
from __future__ import annotations

import io
import os
import re
import uuid
from datetime import date, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from httpx import ASGITransport, AsyncClient
from pypdf import PdfReader
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.db_url import to_async_pg_url
from app.models.person import Person
from app.models.person_application import PersonApplication
from app.models.platform import PlatformTenant
from tests.support.demo_company import demo_company_id

pytestmark = [pytest.mark.asyncio, pytest.mark.skipif(
    (os.environ.get("TRUCKERP_TEST_TARGET") or "").lower() != "demo", reason="runs on Demo: tools/run_tests.sh")]

OWNER_PERSON_ID = 1  # the Director who signs for the company on Demo


async def test_signed_terms_are_what_gets_applied(monkeypatch: pytest.MonkeyPatch):
    from app.core.database import AsyncSessionLocal, get_db
    from app.deps.auth import CurrentUser, get_current_user
    from app.deps.entitlements import require_tenant_subscription_active
    from app.deps.tenant import require_tenant, require_tenant_slug
    from app.deps.tenant_db import get_tenant_db, open_tenant_session_by_id
    from app.main import app as fastapi_app
    from app.routers import application_onboarding as onboarding
    from app.services import offer
    from app.services import person_compensation_setup as pcs

    engine = create_async_engine(to_async_pg_url(os.environ["TENANT_DATABASE_URL"]))
    Session = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    tenant_id = await demo_company_id(Session)
    actor_id = int(os.environ["TRUCKERP_TEST_ACTOR_MEMBER_ID"])
    async with AsyncSessionLocal() as pdb:
        tenant = await pdb.get(PlatformTenant, tenant_id)
    async with Session() as db:
        owner = await db.get(Person, OWNER_PERSON_ID)
    from app.core.config import settings
    from app.models.tenant_auth import TenantUser
    from app.utils.jwt_auth import create_access_token

    async with Session() as db:
        dev_admin = await db.get(TenantUser, actor_id)
    token = create_access_token(user_id=actor_id, tenant_id=tenant_id, tenant_slug=tenant.slug,
                                roles=[dev_admin.workspace_role] if dev_admin.workspace_role else [],
                                sv=int(dev_admin.session_version))
    host = f"http://{tenant.slug}.{settings.base_domain}"
    headers = {"Authorization": f"Bearer {token}"}
    admin = CurrentUser(SimpleNamespace(id=actor_id), tenant, "TENANT_ADMIN", actor_id, person=owner)

    async def tenant_db():
        async for session in open_tenant_session_by_id(tenant_id):
            yield session

    fastapi_app.dependency_overrides.update({
        get_current_user: lambda: admin, require_tenant: lambda: tenant_id, require_tenant_slug: lambda: tenant.slug,
        get_tenant_db: tenant_db, require_tenant_subscription_active: lambda: None,
    })
    sent_mail: list[str] = []

    async def capture_mail(**kw):
        from app.services.email_send.department import Queued
        sent_mail.append(kw["link_url"])
        return Queued(1, "queued", None)

    monkeypatch.setattr(offer, "queue_department_email", capture_mail)
    monkeypatch.setattr(onboarding, "get_person_setup_ui_mode", AsyncMock(return_value="combined"))
    monkeypatch.setattr(onboarding, "_confirmed_dl_key", lambda intake, side: "k")
    monkeypatch.setattr(onboarding, "promote_people_documents_from_application",
                        AsyncMock(return_value={"people_storage_by_doc_type": {}, "staging_cleanup": []}))

    email = f"daniel.fraser.{uuid.uuid4().hex[:6]}@example.com"
    intake = {"first_name": "Daniel", "last_name": "Fraser", "email": email, "phone": "+16475550172",
              "address_line1": "214 Wilson Avenue", "city": "Brampton", "province": "ON", "postal_code": "L6Y 4K2",
              "step": "dl_upload", "emergency_contact_name": "Karen Fraser", "emergency_contact_phone": "+16475550133"}
    async with Session() as db:
        application = PersonApplication(
            tenant_id=tenant_id, status="SUBMITTED", application_type="DRIVER", requested_role_code="DRIVER",
            source="invite", intake_payload=dict(intake), intake_submitted_snapshot=dict(intake),
            current_workflow_lane="processing", setup_status="pending")
        db.add(application)
        await db.commit()
        app_id = int(application.id)

    base = f"/api/v1/application-onboarding/applications/{app_id}"
    terms = {
        "pay_type": "payroll", "method": "mile", "driving_kind": "long_haul", "team": "no", "licence_class": "AZ",
        "probation_days": 90, "currency": "CAD", "rate_per_mile": "0.65", "empty_miles": "no", "province": "ON",
        "hire_date": str(date.today() + timedelta(days=10)), "start_date": str(date.today() + timedelta(days=14)),
        "frequency": "BIWEEKLY", "payday": 5, "hold_weeks": 1, "overtime": "44", "vacation_pct": "4",
        "vacation_method": "every_pay", "escrow": "no", "detention_rate": "25", "stop_pay": "50",
    }
    employment = {"employment_relationship_type": "employee"}
    work = {"employment_relationship_type": "employee", "driver_operating_subtype": "long_haul", "is_team_driver": False,
            "provides_own_truck": False, "provides_own_trailer": False, "equipment_contribution_type": "company_equipment"}
    pay_setup = {"gross_calc_type": "CPM", "cpm_loaded": "0.99", "cpm_empty": "0", "currency": "CAD",
                 "settlement_frequency": "BIWEEKLY"}

    async def facts() -> dict:
        async with Session() as db:
            row = (await db.execute(text(
                "select a.status, a.person_id, (select count(*) from people p where p.email = :e) as people, "
                "(select count(*) from compensation_agreements g where g.application_id = a.id and g.applied_at is not null) as applied "
                "from person_applications a where a.id = :i"), {"i": app_id, "e": email})).mappings().one()
        return dict(row)

    try:
        async with AsyncClient(transport=ASGITransport(app=fastapi_app), base_url=host, headers=headers) as api:
            async def expect(method: str, path: str, status: int, **kw):
                response = await api.request(method, path, **kw)
                assert response.status_code == status, f"{method} {path}: {response.status_code} {response.text[:400]}"
                return response

            await expect("POST", f"{base}/recommend", 200)
            await expect("POST", f"{base}/approve-application", 200)
            await expect("PUT", f"{base}/hiring-terms", 200, json=terms)

            # --- send version 1, then withdraw it: the terms open again, the old link is dead
            await expect("POST", f"{base}/offer", 200)
            token1 = re.search(r"token=([\w-]+)", sent_mail[-1]).group(1)
            for method, path, body in (("PUT", "hiring-terms", terms), ("PUT", "compensation-setup", pay_setup),
                                       ("PUT", "setup-employment", employment), ("PUT", "setup-work-details", work)):
                refused = await expect(method, f"{base}/{path}", 409, json=body)
                assert "Withdraw it" in refused.text
            await expect("POST", f"{base}/offer/withdraw", 200)
            await expect("GET", f"/api/v1/application-onboarding/applicant/offer?token={token1}", 404)

            # --- correct the rate and send version 2 (needs a new signature)
            await expect("PUT", f"{base}/hiring-terms", 200, json={**terms, "rate_per_mile": "0.68"})
            await expect("POST", f"{base}/offer", 200)
            token2 = re.search(r"token=([\w-]+)", sent_mail[-1]).group(1)
            applicant = "/api/v1/application-onboarding/applicant/offer"
            page = (await expect("GET", f"{applicant}?token={token2}", 200)).json()
            assert page["consent_text"] and page["name"] == "Daniel Fraser"
            await expect("GET", f"{applicant}?token={token1}", 404)
            await expect("POST", f"{applicant}/sign?token={token2}", 200, json={"signer_name": "Daniel Fraser", "consent": True})
            await expect("POST", f"{applicant}/sign?token={token2}", 409, json={"signer_name": "Daniel Fraser", "consent": True})

            # --- signed: every direct route that edits terms is refused, and unrelated reads still work
            for method, path, body in (("PUT", "hiring-terms", {**terms, "rate_per_mile": "0.99"}),
                                       ("PUT", "compensation-setup", pay_setup), ("PUT", "setup-employment", employment),
                                       ("PUT", "setup-work-details", work)):
                await expect(method, f"{base}/{path}", 409, json=body)
            await expect("GET", f"{base}/hiring-terms", 200)
            await expect("GET", f"{base}/approve-check", 200)

        # --- the signed PDF is the sent PDF plus one record page; the signature, hashes and consent are frozen
        async with Session() as db:
            agreement = (await db.execute(text(
                "select id, agreement_no, status, unsigned_pdf_key, signed_pdf_key, terms_snapshot from compensation_agreements "
                "where application_id = :i order by agreement_no desc limit 1"), {"i": app_id})).mappings().one()
            signature_rows = (await db.execute(text(
                "select consent_text_version, consent_text_sha256 from agreement_signatures where agreement_id = :a"),
                {"a": agreement["id"]})).all()
        assert agreement["status"] == "accepted" and agreement["agreement_no"] == 2 and len(signature_rows) == 1
        assert agreement["terms_snapshot"]["consent"]["text"]
        from app.core.storage import get_durable_storage
        unsigned = get_durable_storage().read_bytes(agreement["unsigned_pdf_key"], "agreements", tenant.slug)
        signed = get_durable_storage().read_bytes(agreement["signed_pdf_key"], "agreements", tenant.slug)
        assert len(PdfReader(io.BytesIO(signed)).pages) == len(PdfReader(io.BytesIO(unsigned)).pages) + 1

        # --- someone rewrites the editable pay setup behind the API's back: approval must still apply the signed 0.68
        async with Session() as db:
            await db.execute(text(
                "update person_applications set intake_payload = jsonb_set(jsonb_set(intake_payload, "
                "'{setup_compensation}', '{\"gross_calc_type\": \"CPM\", \"cpm_loaded\": \"0.99\", \"cpm_empty\": \"0\", "
                "\"currency\": \"CAD\", \"settlement_frequency\": \"WEEKLY\"}'::jsonb), '{setup_terms,rate_per_mile}', '\"0.99\"') "
                "where id = :i"), {"i": app_id})
            await db.commit()

        async with AsyncClient(transport=ASGITransport(app=fastapi_app), base_url=host, headers=headers) as api:
            # --- the pay profile cannot be created: the whole approval fails and nothing is left half hired
            monkeypatch.setattr(pcs, "compensation_storage_available", AsyncMock(return_value=False))
            failed = await api.post(f"{base}/approve")
            assert failed.status_code == 409 and "pay profile was not created" in failed.text, failed.text[:400]
            monkeypatch.undo()  # drops the patch above; the next lines re-apply the test doubles
            monkeypatch.setattr(offer, "queue_department_email", capture_mail)
            monkeypatch.setattr(onboarding, "get_person_setup_ui_mode", AsyncMock(return_value="combined"))
            monkeypatch.setattr(onboarding, "_confirmed_dl_key", lambda intake, side: "k")
            monkeypatch.setattr(onboarding, "promote_people_documents_from_application",
                                AsyncMock(return_value={"people_storage_by_doc_type": {}, "staging_cleanup": []}))
            after_failure = await facts()
            assert after_failure == {"status": "SUBMITTED", "person_id": None, "people": 0, "applied": 0}

            # --- the real approval
            await api.post(f"{base}/approve", json=None)
            done = await facts()
            assert done["status"] == "APPROVED" and done["person_id"] and done["people"] == 1 and done["applied"] == 1, done

            async with Session() as db:
                got = (await db.execute(text(
                    "select a.applied_at, a.applied_profile_id, a.person_id, cp.id as profile_id, cp.gross_calc_type::text as calc, "
                    "cp.cpm_loaded, cp.cpm_empty, cp.settlement_frequency::text as freq, cp.agreed_terms "
                    "from compensation_agreements a join compensation_profiles cp on cp.id = a.applied_profile_id "
                    "where a.id = :a"), {"a": agreement["id"]})).mappings().one()
            signed_terms = agreement["terms_snapshot"]["terms"]
            assert got["applied_at"] and got["person_id"] == done["person_id"]
            assert got["calc"] == "CPM" and float(got["cpm_loaded"]) == 0.68 and float(got["cpm_empty"]) == 0
            assert got["freq"] == "BIWEEKLY" and got["agreed_terms"] == signed_terms
            assert signed_terms["rate_per_mile"] in ("0.68", "0.6800")

            # --- hired: withdrawing the signed agreement is refused with a clear message
            async with AsyncClient(transport=ASGITransport(app=fastapi_app), base_url=host, headers=headers) as api2:
                refused = await api2.post(f"{base}/offer/withdraw")
                assert refused.status_code == 409 and "already hired" in refused.text
    finally:
        fastapi_app.dependency_overrides.clear()
        await engine.dispose()


async def test_approval_refuses_signed_terms_whose_evidence_does_not_match(monkeypatch: pytest.MonkeyPatch):
    """The evidence check refuses a changed fingerprint, a missing signature record and a changed stored PDF."""
    from fastapi import HTTPException

    from app.services import offer

    snap = {"terms": {"rate_per_mile": "0.68"}}
    good = offer._sha(b'{"rate_per_mile": "0.68"}')
    row = SimpleNamespace(id=1, tenant_id=1, status="accepted", applied_at=None, person_id=None, terms_snapshot=snap,
                          terms_sha256="0" * 64, unsigned_pdf_sha256=good, signed_pdf_sha256=good,
                          unsigned_pdf_key="k1", signed_pdf_key="k2")
    app = SimpleNamespace(id=5, tenant_id=1)
    monkeypatch.setattr(offer, "latest", AsyncMock(return_value=row))
    with pytest.raises(HTTPException) as bad_hash:
        await offer.verified_signed_agreement(SimpleNamespace(), app, "demo")
    assert "fingerprint" in bad_hash.value.detail["message"]

    row.terms_sha256 = good
    db = SimpleNamespace(scalar=AsyncMock(return_value=None))  # no signature record
    with pytest.raises(HTTPException) as no_signature:
        await offer.verified_signed_agreement(db, app, "demo")
    assert "no signature record" in no_signature.value.detail["message"]

    signature = SimpleNamespace(presented_pdf_sha256=good, signed_pdf_sha256=good)
    db = SimpleNamespace(scalar=AsyncMock(return_value=signature))
    monkeypatch.setattr(offer, "get_durable_storage", lambda: SimpleNamespace(read_bytes=lambda *a: b"changed"))
    with pytest.raises(HTTPException) as changed_pdf:
        await offer.verified_signed_agreement(db, app, "demo")
    assert "was changed" in changed_pdf.value.detail["message"]
