"""ag01_agreement_tables / pf02_tax_form_templates: constraints and immutability enforced BY THE DATABASE.
Throwaway group only: tools/run_tests.sh --throwaway (migrates up/down on scratch databases)."""
from __future__ import annotations

import hashlib

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError

from app.core.db_url import to_sync_pg_url
from tests.test_migration_boundary_db import (  # noqa: F401  (scratch_db is a fixture)
    _alembic, _db_url, _tables, _version, pytestmark, scratch_db,
)

H = lambda s: hashlib.sha256(s.encode()).hexdigest()  # noqa: E731
NEW_TENANT_TABLES = {"compensation_agreements", "agreement_signatures", "payee_bank_accounts", "person_tax_claims"}


def _upgrade(scratch_db, ini="alembic_tenant.ini", key="ALEMBIC_TENANT_DATABASE_URL", target="head"):
    url = _db_url(scratch_db())
    proc = _alembic(ini, key, url, "upgrade", target)
    assert proc.returncode == 0, proc.stderr[-2000:]
    return url


@pytest.fixture
def db(scratch_db):  # noqa: F811
    url = _upgrade(scratch_db)
    eng = create_engine(to_sync_pg_url(url))
    with eng.begin() as c:  # one tenant's worth of parents: person + application (linked), payee
        c.execute(text("insert into people (id, tenant_id, first_name, last_name) values (1, 1, 'Marisol', 'Quintero'), (2, 1, 'Devon', 'Whitfield'), (3, 2, 'Other', 'Tenant')"))
        c.execute(text("insert into person_applications (id, tenant_id, person_id) values (10, 1, 1), (11, 1, 2), (12, 2, 3)"))
        c.execute(text("insert into payees (id, tenant_id, payee_type, worker_type, display_name) values (20, 1, 'INDIVIDUAL', 'DRIVER_INC', 'Marisol Quintero')"))
        c.execute(text("insert into people_documents (id, tenant_id, person_id, doc_type, is_active, review_status) values (30, 1, 1, 'TD1_FEDERAL', true, 'ACCEPTED')"))
    yield eng
    eng.dispose()


def _scalar(eng, sql):
    with eng.connect() as c:  # closed at once: a lingering read transaction would block the TRUNCATE checks below
        return c.execute(text(sql)).scalar_one()


def _refused(eng, sql, params=None, match=None):
    with pytest.raises(DBAPIError) as e:
        with eng.begin() as c:
            c.execute(text(sql), params or {})
    if match:
        assert match in str(e.value.orig), str(e.value.orig)[:300]


def _agreement(eng, *, no=1, app=10, person=None, kind="initial_hire", status="draft", extra=""):
    cols = "tenant_id, kind, agreement_no, application_id, person_id, status"
    vals = f"1, '{kind}', {no}, {app if app else 'NULL'}, {person if person else 'NULL'}, '{status}'"
    with eng.begin() as c:
        return c.execute(text(f"insert into compensation_agreements ({cols}{', ' + extra.split('|')[0] if extra else ''}) values ({vals}{', ' + extra.split('|')[1] if extra else ''}) returning id")).scalar_one()


SEND = (f"sent_at, expires_at, terms_snapshot, terms_sha256, effective_from, template_code, template_version, template_sha256, unsigned_pdf_key, unsigned_pdf_sha256|"
        f"now(), now() + interval '14 days', '{{\"rate\": 0.6}}', '{H('t')}', date '2026-12-14', 'company_driver', '1', '{H('tpl')}', 'k/unsigned.pdf', '{H('u')}'")


def test_up_down_up_and_new_tables(scratch_db):  # noqa: F811
    url = _upgrade(scratch_db, target="tl11_cdl_temporary")
    assert not (NEW_TENANT_TABLES & _tables(url))
    for args in (("upgrade", "head"), ("downgrade", "tl11_cdl_temporary"), ("upgrade", "head")):
        proc = _alembic("alembic_tenant.ini", "ALEMBIC_TENANT_DATABASE_URL", url, *args)
        assert proc.returncode == 0, proc.stderr[-2000:]
    assert NEW_TENANT_TABLES <= _tables(url) and _version(url) == "ag01_agreement_tables"
    assert "agreement_access_tokens" not in _tables(url)  # no separate token table


def test_platform_tax_form_templates_up_down_and_immutability(scratch_db):  # noqa: F811
    url = _upgrade(scratch_db, "alembic_platform.ini", "DATABASE_URL")
    assert "platform_tax_form_templates" in _tables(url) and _version(url) == "pf03_signup_attempt_revocations"   # head; pf02 is its parent
    eng = create_engine(to_sync_pg_url(url))
    ins = ("insert into platform_tax_form_templates (country_code, jurisdiction, tax_year, form_code, revision, effective_from, storage_key, sha256) "
           "values ('CA', :j, 2026, 'TD1', :r, date '2026-01-01', 'platform/forms/x.pdf', :h)")
    with eng.begin() as c:
        c.execute(text(ins), {"j": "FED", "r": "2026-01", "h": H("a")})
        c.execute(text(ins), {"j": "FED", "r": "2026-07", "h": H("b")})  # a revised form in the same year is a new row
    _refused(eng, ins, {"j": "FED", "r": "2026-07", "h": H("c")})  # same revision twice
    _refused(eng, ins, {"j": "FED", "r": "2026-09", "h": "XYZ"})  # not a sha256
    _refused(eng, "update platform_tax_form_templates set storage_key='other.pdf' where revision='2026-01'", match="never overwritten")
    _refused(eng, "update platform_tax_form_templates set field_map=jsonb_build_object('a', 1) where revision='2026-01'", match="never overwritten")
    _refused(eng, "delete from platform_tax_form_templates", match="DELETE refused")
    _refused(eng, "truncate platform_tax_form_templates", match="TRUNCATE refused")
    with eng.begin() as c:
        c.execute(text("update platform_tax_form_templates set is_active=false where revision='2026-01'"))  # retiring is allowed
    eng.dispose()
    proc = _alembic("alembic_platform.ini", "DATABASE_URL", url, "downgrade", "pf01_offer_validity_days")
    assert proc.returncode == 0, proc.stderr[-1500:]
    assert "platform_tax_form_templates" not in _tables(url)


def test_agreement_subject_numbering_and_tenant_scope(db):
    _agreement(db, no=1)
    _refused(db, "insert into compensation_agreements (tenant_id, kind, agreement_no, application_id) values (1, 'initial_hire', 1, 10)", match="uq_compensation_agreements_application_no")
    _agreement(db, no=2)  # a new version of the same application
    _refused(db, "insert into compensation_agreements (tenant_id, kind, agreement_no) values (1, 'initial_hire', 1)")  # no subject
    _refused(db, "insert into compensation_agreements (tenant_id, kind, agreement_no, application_id) values (1, 'compensation_change', 1, 10)", match="kind_subject")
    _refused(db, "insert into compensation_agreements (tenant_id, kind, agreement_no, application_id) values (1, 'initial_hire', 1, 12)", match="fk_compensation_agreements_tenant_application")  # other tenant's application
    _refused(db, "insert into compensation_agreements (tenant_id, kind, agreement_no, person_id) values (1, 'compensation_change', 1, 3)", match="fk_compensation_agreements_tenant_person")
    _agreement(db, no=1, app=None, person=2, kind="compensation_change")  # post-hire agreement: a Person, no application, no fake application
    _refused(db, "insert into compensation_agreements (tenant_id, kind, agreement_no, application_id, person_id) values (1, 'initial_hire', 9, 10, 2)", match="same hiring relationship")


def test_terms_lock_status_machine_and_one_open_agreement(db):
    a = _agreement(db, no=1)
    _refused(db, f"update compensation_agreements set status='sent', sent_at=now(), expires_at=now() where id={a}", match="terms_locked_at_send")
    cols, vals = SEND.split("|")
    sets = ", ".join(f"{c.strip()} = {v}" for c, v in zip(cols.split(","), _split_vals(vals)))
    with db.begin() as c:
        c.execute(text(f"update compensation_agreements set status='sent', {sets} where id={a}"))
    _refused(db, f"update compensation_agreements set terms_sha256='{H('changed')}' where id={a}", match="write-once")  # terms are locked at send
    _refused(db, f"update compensation_agreements set effective_from=date '2027-01-01' where id={a}", match="write-once")
    _refused(db, f"update compensation_agreements set status='draft' where id={a}", match="cannot return to draft")
    b = _agreement(db, no=2)
    _refused(db, f"update compensation_agreements set status='sent', {sets} where id={b}", match="uq_comp_agr_one_sent_application")  # one Sent per application
    _refused(db, f"delete from compensation_agreements where id={a}", match="DELETE refused")
    _refused(db, "truncate compensation_agreements")  # also blocked by the token FK; the trigger covers a cascade truncate
    _refused(db, f"update compensation_agreements set application_id=11 where id={a}", match="immutable")
    _refused(db, f"update compensation_agreements set status='accepted' where id={a}", match="accepted_evidence")  # accepted needs the signed pdf


def _split_vals(v: str) -> list[str]:
    out, depth, cur, q = [], 0, "", False
    for ch in v:
        if ch == "'":
            q = not q
        if not q and ch == "(":
            depth += 1
        if not q and ch == ")":
            depth -= 1
        if ch == "," and not q and depth == 0:
            out.append(cur.strip()); cur = ""
        else:
            cur += ch
    out.append(cur.strip())
    return out


def _accept(db, a):
    cols, vals = SEND.split("|")
    sets = ", ".join(f"{c.strip()} = {v}" for c, v in zip(cols.split(","), _split_vals(vals)))
    with db.begin() as c:
        c.execute(text(f"update compensation_agreements set status='sent', {sets} where id={a}"))
        c.execute(text(f"update compensation_agreements set status='accepted', accepted_at=now(), signed_pdf_key='k/signed.pdf', signed_pdf_sha256='{H('s')}' where id={a}"))


def _sig(a, **kw):
    d = dict(a=a, name="Marisol Quintero", method="typed", pres=H("u"), signed=H("s"))
    d.update(kw)
    return d


SIG = ("insert into agreement_signatures (tenant_id, agreement_id, signer_name, method, consent_text_version, consent_text_sha256, signed_at, presented_pdf_sha256, signed_pdf_sha256) "
       f"values (1, :a, :name, :method, 'c1', '{H('consent')}', now(), :pres, :signed)")


def test_signature_is_append_only_unique_and_bound_to_the_accepted_agreement(db):
    a = _agreement(db, no=1)
    _refused(db, SIG, _sig(a), match="accepted agreement")  # draft cannot be signed
    _accept(db, a)
    _refused(db, SIG, _sig(a, signed=H("wrong")), match="hashes match")
    _refused(db, SIG, _sig(a, pres=H("wrong")), match="hashes match")
    _refused(db, SIG, _sig(a, method="drawn"), match="method_evidence")  # drawn needs the drawn signature evidence
    _refused(db, SIG, _sig(a, name="  "), match="signer_name")
    with db.begin() as c:
        c.execute(text(SIG), _sig(a))
    _refused(db, SIG, _sig(a), match="uq_agreement_signatures_one_per_agreement")  # double sign cannot create a second row
    _refused(db, "update agreement_signatures set signer_name='Someone Else'", match="append-only")
    _refused(db, "delete from agreement_signatures", match="append-only")
    _refused(db, "truncate agreement_signatures", match="TRUNCATE refused")
    _refused(db, f"update compensation_agreements set signed_pdf_sha256='{H('z')}' where id={a}", match="write-once")  # signed PDF hash can never change
    with db.begin() as c:  # Accepted and Applied stay separate; a later change may supersede it
        c.execute(text(f"update compensation_agreements set status='superseded' where id={a}"))
    _refused(db, f"update compensation_agreements set status='accepted' where id={a}", match="terminal")


def test_one_unapplied_accepted_agreement_per_application(db):
    a = _agreement(db, no=1)
    _accept(db, a)
    b = _agreement(db, no=2)
    cols, vals = SEND.split("|")
    sets = ", ".join(f"{c.strip()} = {v}" for c, v in zip(cols.split(","), _split_vals(vals)))
    with db.begin() as c:
        c.execute(text(f"update compensation_agreements set status='withdrawn', withdrawn_at=now(), withdraw_reason='revised terms' where id={a}"))
        c.execute(text(f"update compensation_agreements set status='sent', {sets} where id={b}"))
    with db.begin() as c:
        c.execute(text(f"update compensation_agreements set status='accepted', accepted_at=now(), signed_pdf_key='k/s2.pdf', signed_pdf_sha256='{H('s2')}' where id={b}"))
    assert _scalar(db, "select count(*) from compensation_agreements where status='accepted'") == 1


def test_access_token_extension_keeps_old_tokens_and_binds_agreement_tokens(db):
    a = _agreement(db, no=1)
    base = "insert into application_access_tokens (tenant_id, application_id, agreement_id, token, token_hash, expires_at, purpose) values (1, {app}, {agr}, {tok}, {th}, now() + interval '1 day', '{purpose}')"
    with db.begin() as c:  # an existing-style application token is unchanged
        c.execute(text(base.format(app=10, agr="NULL", tok="'plain-legacy'", th="NULL", purpose="invite")))
        c.execute(text(base.format(app="NULL", agr=a, tok="NULL", th=f"'{H('tok1')}'", purpose="agreement")))
    _refused(db, base.format(app=10, agr=a, tok="NULL", th=f"'{H('x')}'", purpose="agreement"), match="purpose_subject")  # both subjects
    _refused(db, base.format(app="NULL", agr="NULL", tok="NULL", th=f"'{H('y')}'", purpose="invite"), match="purpose_subject")  # no subject
    _refused(db, base.format(app=10, agr="NULL", tok="NULL", th=f"'{H('z')}'", purpose="agreement"), match="purpose_subject")
    _refused(db, base.format(app="NULL", agr=a, tok="'plaintext-token'", th=f"'{H('w')}'", purpose="agreement"), match="hash_only")  # never plaintext
    _refused(db, base.format(app="NULL", agr=999, tok="NULL", th=f"'{H('v')}'", purpose="agreement"), match="fk_application_access_tokens_tenant_agreement")
    _refused(db, base.format(app="NULL", agr=a, tok="NULL", th=f"'{H('tok1')}'", purpose="agreement"), match="token_hash")  # unique hash


def test_bank_accounts_encrypted_effective_dated_and_history_kept(db):
    ins = ("insert into payee_bank_accounts (tenant_id, payee_id, application_id, account_holder_name, account_encrypted, account_last4, effective_from, captured_by) "
           "values (1, :p, :a, 'Quintero Haulage Inc.', 'gAAAAABm-test-ciphertext', :l4, date :eff, 'applicant_link')")
    with db.begin() as c:
        c.execute(text(ins), {"p": None, "a": 10, "l4": "4821", "eff": "2026-12-14"})
    _refused(db, ins, {"p": None, "a": None, "l4": "4821", "eff": "2026-12-14"}, match="subject")
    _refused(db, ins, {"p": None, "a": 10, "l4": "48", "eff": "2026-12-14"}, match="last4")
    _refused(db, ins, {"p": None, "a": 10, "l4": "4821", "eff": "2026-12-14"}, match="uq_payee_bank_accounts_application_effective")
    with db.begin() as c:  # a FUTURE row does not replace the applicable one
        c.execute(text(ins), {"p": None, "a": 10, "l4": "9910", "eff": "2027-03-01"})
    assert _scalar(db, "select count(*) from payee_bank_accounts where status='active'") == 2
    with db.begin() as c:  # final approval links the SAME row to the payee (link, not copy)
        c.execute(text("update payee_bank_accounts set payee_id=20 where application_id=10 and effective_from=date '2026-12-14'"))
    _refused(db, "update payee_bank_accounts set payee_id=21 where application_id=10 and effective_from=date '2026-12-14'", match="write-once")
    _refused(db, "update payee_bank_accounts set account_encrypted='other' where application_id=10", match="write-once")
    _refused(db, "update payee_bank_accounts set account_last4='0000' where application_id=10", match="write-once")
    _refused(db, "delete from payee_bank_accounts", match="DELETE refused")
    _refused(db, "truncate payee_bank_accounts", match="TRUNCATE refused")
    _refused(db, "update payee_bank_accounts set status='replaced' where effective_from=date '2026-12-14'", match="replaced_pair")
    with db.begin() as c:
        c.execute(text("update payee_bank_accounts set status='replaced', replaced_at=now() where effective_from=date '2027-03-01'"))
    _refused(db, "update payee_bank_accounts set status='active', replaced_at=NULL where effective_from=date '2027-03-01'", match="reactivated")


def test_tax_claims_evidence_unreadable_vs_verified_and_no_hr_entry(db):
    ins = ("insert into person_tax_claims (tenant_id, application_id, jurisdiction, tax_year, effective_date, total_claim_amount, verification_status, amount_source, "
           "form_kind, submitted_via, submitted_at, employee_confirmed_at, source_application_document_key, source_form_sha256) "
           f"values (1, 10, :j, 2026, date :eff, :amt, :vs, :src, 'fillable', :via, now(), :conf, 'app/10/td1.pdf', '{H('td1')}')")
    ok = dict(j="FED", eff="2026-12-14", amt="16129.00", vs="verified", src="pdf_field", via="applicant_link", conf="2026-12-10")
    with db.begin() as c:
        c.execute(text(ins.replace(":conf", "now()")), ok)
    _refused(db, ins.replace(":conf", "now()"), ok, match="uq_person_tax_claims_current_application")
    _refused(db, ins.replace(":conf", "now()"), {**ok, "j": "ON", "via": "staff"}, match="not_hr")  # HR cannot enter a declaration
    _refused(db, ins.replace(":conf", "NULL"), {**ok, "j": "ON"}, match="verified_evidence")  # verified needs employee confirmation
    _refused(db, ins.replace(":conf", "now()"), {**ok, "j": "ON", "amt": None}, match="verified_evidence")
    _refused(db, ins.replace(":conf", "now()"), {**ok, "j": "ON", "amt": "-1"}, match="amount")
    with db.begin() as c:  # a submitted-but-unreadable form is a row without an amount, distinct from never submitted
        c.execute(text(ins.replace(":conf", "NULL")), {**ok, "j": "ON", "amt": None, "vs": "unreadable", "src": None})
    _refused(db, ins.replace(":conf", "NULL"), {**ok, "j": "QC", "amt": "5", "vs": "unreadable", "src": None}, match="unreadable_has_no_amount")
    with db.begin() as c:  # a FUTURE declaration does not supersede the applicable one (different effective date, both current)
        c.execute(text(ins.replace(":conf", "now()")), {**ok, "eff": "2027-07-01", "amt": "16500.00"})
    assert _scalar(db, "select count(*) from person_tax_claims where jurisdiction='FED' and status='current'") == 2
    _refused(db, "update person_tax_claims set total_claim_amount=99999 where jurisdiction='FED'", match="write-once")
    _refused(db, f"update person_tax_claims set source_form_sha256='{H('other')}' where jurisdiction='FED'", match="write-once")
    _refused(db, "update person_tax_claims set tax_year=2025 where jurisdiction='FED'", match="write-once")
    _refused(db, "delete from person_tax_claims", match="DELETE refused")
    _refused(db, "truncate person_tax_claims", match="TRUNCATE refused")
    with db.begin() as c:  # the unreadable row may later get the employee-entered, confirmed amount (once)
        c.execute(text("update person_tax_claims set total_claim_amount=12399.00, amount_source='employee_entered', verification_status='verified', employee_confirmed_at=now() where jurisdiction='ON'"))
    _refused(db, "update person_tax_claims set total_claim_amount=1 where jurisdiction='ON'", match="write-once")
    with db.begin() as c:  # final approval links the same row to the person
        c.execute(text("update person_tax_claims set person_id=1 where application_id=10"))
    _refused(db, "update person_tax_claims set person_id=2 where application_id=10", match="write-once")
