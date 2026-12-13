"""A raise after hiring, through the real People route on Demo: new effective-dated version, previous version and the
signed agreement untouched, the person told by email, Payroll's version lookup, and the refusal to overwrite the
signed version. Uses the applicant hired by test_offer_signed_terms_demo.py (Daniel Fraser, per mile).

Cleanup: the raise version it adds is removed and the signed version is reopened; the audit rows stay (append-only).
"""
from __future__ import annotations

import os
from datetime import date
from types import SimpleNamespace

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.db_url import to_async_pg_url
from app.models.platform import PlatformTenant
from tests.support.demo_company import demo_company_id

pytestmark = [pytest.mark.asyncio, pytest.mark.skipif(
    (os.environ.get("TRUCKERP_TEST_TARGET") or "").lower() != "demo", reason="runs on Demo: tools/run_tests.sh")]

RAISE_DATE = date(2027, 4, 26)  # the first day of a pay period of Daniel's bi-weekly schedule


async def test_raise_creates_a_version_and_tells_the_person(monkeypatch: pytest.MonkeyPatch):
    from app.core.config import settings
    from app.core.database import AsyncSessionLocal
    from app.deps.auth import CurrentUser, get_current_user
    from app.deps.tenant import require_tenant, require_tenant_slug
    from app.deps.tenant_db import get_tenant_db, open_tenant_session_by_id
    from app.main import app as fastapi_app
    from app.models.person import Person
    from app.models.tenant_auth import TenantUser
    from app.services import person_compensation_setup as pcs
    from app.utils import email as email_module
    from app.utils.jwt_auth import create_access_token

    engine = create_async_engine(to_async_pg_url(os.environ["TENANT_DATABASE_URL"]))
    Session = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    tenant_id = await demo_company_id(Session)
    actor_id = int(os.environ["TRUCKERP_TEST_ACTOR_MEMBER_ID"])
    async with AsyncSessionLocal() as pdb:
        tenant = await pdb.get(PlatformTenant, tenant_id)
    async with Session() as db:
        dev_admin = await db.get(TenantUser, actor_id)
        ids = (await db.execute(text(
            "select a.person_id, a.applied_profile_id, a.id as agreement_id, py.id as payee_id from compensation_agreements a "
            "join payees py on py.person_id = a.person_id join people p on p.id = a.person_id "
            "where p.first_name = 'Daniel' and p.last_name = 'Fraser' and a.applied_at is not null order by a.id desc limit 1"))).mappings().one()
        signed_before = (await db.execute(text(
            "select cp.id, cp.effective_from, cp.effective_to, cp.cpm_loaded, cp.agreed_terms, a.terms_snapshot, a.applied_profile_id, a.status "
            "from compensation_profiles cp join compensation_agreements a on a.applied_profile_id = cp.id where a.id = :a"),
            {"a": ids["agreement_id"]})).mappings().one()
        person = await db.get(Person, ids["person_id"])
    token = create_access_token(user_id=actor_id, tenant_id=tenant_id, tenant_slug=tenant.slug,
                                roles=[dev_admin.workspace_role] if dev_admin.workspace_role else [],
                                sv=int(dev_admin.session_version))
    admin = CurrentUser(SimpleNamespace(id=actor_id), tenant, "TENANT_ADMIN", actor_id, person=None)

    async def tenant_db():
        async for session in open_tenant_session_by_id(tenant_id):
            yield session

    fastapi_app.dependency_overrides.update({
        get_current_user: lambda: admin, require_tenant: lambda: tenant_id, require_tenant_slug: lambda: tenant.slug,
        get_tenant_db: tenant_db})
    mails: list[dict] = []

    async def capture(**kw):
        from app.services.email_send.department import Queued
        mails.append({"to": kw["to"], "module": kw["module"], "template": kw["template_key"], "params": kw["params"]})
        return Queued(1, "queued", None)

    monkeypatch.setattr("app.services.email_send.department.queue_department_email", capture)
    path = f"/api/v1/people/{ids['person_id']}/compensation-setup"
    pay = {"gross_calc_type": "CPM", "cpm_loaded": "0.70", "cpm_empty": "0", "currency": "CAD", "settlement_frequency": "BIWEEKLY"}
    try:
        async with AsyncClient(transport=ASGITransport(app=fastapi_app), base_url=f"http://{tenant.slug}.{settings.base_domain}",
                               headers={"Authorization": f"Bearer {token}"}) as api:
            # the signed version cannot be changed in place, even on its own start date
            same_day = await api.patch(path, json={**pay, "effective_from": str(signed_before["effective_from"])})
            assert same_day.status_code == 409 and "signed agreement" in same_day.text, same_day.text[:300]
            assert mails == []

            # a date inside a pay period is refused, and the refusal names the period starts
            mid_period = await api.patch(path, json={**pay, "effective_from": "2027-04-15"})
            assert mid_period.status_code == 409 and "April 26, 2027" in mid_period.text, mid_period.text[:300]
            assert mails == []

            # the raise: the admin picks the date; the signed version is closed the day before
            raised = await api.patch(path, json={**pay, "effective_from": str(RAISE_DATE)})
            assert raised.status_code == 200, raised.text[:400]
            assert len(mails) == 1 and mails[0]["to"] == person.email
            got = mails[0]
            assert got["module"] == "hr" and got["template"] == "compensation_rate_notice" and got["params"]["first_name"] == "Daniel"
            assert got["params"]["previous_rate"] == "$0.68 per mile" and got["params"]["new_rate"] == "$0.70 per mile"
            assert got["params"]["effective_date"] == "April 26, 2027"

        async with Session() as db:
            versions = (await db.execute(text(
                "select id, effective_from, effective_to, cpm_loaded from compensation_profiles where payee_id = :p order by effective_from"),
                {"p": ids["payee_id"]})).mappings().all()
            unchanged = (await db.execute(text(
                "select cp.cpm_loaded, cp.agreed_terms, a.terms_snapshot, a.applied_profile_id, a.status from compensation_profiles cp "
                "join compensation_agreements a on a.applied_profile_id = cp.id where a.id = :a"), {"a": ids["agreement_id"]})).mappings().one()
            notice = (await db.execute(text(
                "select context_json->>'email' from audit_events where action = 'compensation_change_notice' and entity_id = :p "
                "order by id desc limit 1"), {"p": str(ids["person_id"])})).scalar()
            old_version, new_version = versions[-2], versions[-1]
            new_version_terms = (await db.execute(text("select agreed_terms from compensation_profiles where id = :i"),
                                                  {"i": new_version["id"]})).scalar()
            payroll_before = await pcs.select_compensation_profile_for_work_date(
                db, tenant_id=tenant_id, payee_id=ids["payee_id"], work_date=date(2027, 4, 25))
            payroll_after = await pcs.select_compensation_profile_for_work_date(
                db, tenant_id=tenant_id, payee_id=ids["payee_id"], work_date=RAISE_DATE)
        assert old_version["id"] == signed_before["id"] and old_version["effective_to"] == date(2027, 4, 25)
        assert float(old_version["cpm_loaded"]) == 0.68 and float(new_version["cpm_loaded"]) == 0.70
        assert new_version["effective_from"] == RAISE_DATE and new_version["effective_to"] is None
        assert unchanged["agreed_terms"] == signed_before["agreed_terms"] and unchanged["terms_snapshot"] == signed_before["terms_snapshot"]
        assert unchanged["applied_profile_id"] == signed_before["id"] and unchanged["status"] == "accepted"
        assert notice == "queued"
        # the new version's agreed terms carry the new rate; the signed version's are exactly as signed
        assert float(new_version_terms["rate_per_mile"]) == 0.70 and new_version_terms["payday"] == signed_before["agreed_terms"]["payday"]
        assert new_version_terms["hold_weeks"] == signed_before["agreed_terms"]["hold_weeks"]
        assert payroll_before.id == old_version["id"] and payroll_after.id == new_version["id"]
    finally:
        fastapi_app.dependency_overrides.clear()
        async with Session() as db:  # the raise was only for this test: put the signed version back as the open one
            await db.execute(text("delete from compensation_profiles where payee_id = :p and effective_from = :d"),
                             {"p": ids["payee_id"], "d": RAISE_DATE})
            await db.execute(text("update compensation_profiles set effective_to = :t where id = :i"),
                             {"t": signed_before["effective_to"], "i": signed_before["id"]})
            await db.commit()
        await engine.dispose()
