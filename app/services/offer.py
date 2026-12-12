"""Offer: send the agreement, resend, withdraw, sign, decline (Onboarding MASTER §7).

One ``compensation_agreements`` row is one version. At send the template data and the unsigned PDF are frozen; the
applicant link is a hashed, version-specific ``application_access_tokens`` row (purpose 'agreement'). Signing adds the
signed PDF and one append-only ``agreement_signatures`` row. Nothing here creates a Person or applies pay terms.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import secrets
import uuid
from dataclasses import asdict
from datetime import date, datetime, time, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.storage import get_durable_storage, put_bytes_at_storage_key
from app.models.agreement import AgreementSignature, CompensationAgreement
from app.models.application_access_token import ApplicationAccessToken
from app.models.payee import CompensationProfile, Payee
from app.models.person import Person, PersonRole
from app.models.person_application import PersonApplication
from app.models.platform import PlatformTenant
from app.services import agreement_document as doc
from app.services import hiring_terms
from app.services.company_profile import get_company_profile_row
from app.services.tenant_email import EmailActor
from app.utils.email import send_company_email

logger = logging.getLogger(__name__)

TOKEN_PURPOSE = "agreement"
STORAGE_MODULE = "agreements"
LIVE_STATUSES = ("sent", "accepted")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _zone(tenant: PlatformTenant) -> ZoneInfo:
    return ZoneInfo(tenant.timezone or "America/Toronto")


def _refuse(message: str, status_code: int = 409) -> HTTPException:
    return HTTPException(status_code=status_code, detail=message)


def is_expired(row: CompensationAgreement) -> bool:
    return row.status == "sent" and row.expires_at is not None and row.expires_at <= _now()


def consent_for(row: CompensationAgreement) -> tuple[str, str]:
    """(version, text) frozen with the offer at send. Offers sent before this was frozen use the wording in force then."""
    frozen = (row.terms_snapshot or {}).get("consent") or {}
    return frozen.get("version") or doc.CONSENT_VERSION, frozen.get("text") or doc.CONSENT_TEXT


async def latest(db: AsyncSession, tenant_id: int, application_id: int, *, lock: bool = False) -> CompensationAgreement | None:
    query = (
        select(CompensationAgreement)
        .where(CompensationAgreement.tenant_id == tenant_id, CompensationAgreement.application_id == application_id)
        .order_by(CompensationAgreement.agreement_no.desc())
        .limit(1)
    )
    return await db.scalar(query.with_for_update() if lock else query)


async def terms_are_locked(db: AsyncSession, tenant_id: int, application_id: int) -> bool:
    """Pay terms cannot change while an offer is waiting for a signature or is signed."""
    row = await latest(db, tenant_id, application_id)
    return bool(row and row.status in LIVE_STATUSES and not is_expired(row))


async def assert_terms_editable(db: AsyncSession, tenant_id: int, application_id: int) -> None:
    """The one lock on contractual terms (hiring terms, compensation setup, employment, work details). While an offer
    is out or signed, the terms are what was sent; to correct them HR withdraws the offer and sends a new version."""
    if await terms_are_locked(db, tenant_id, application_id):
        raise _refuse("An offer is out with these terms. Withdraw it to change them.")


async def approval_block(db: AsyncSession, app: PersonApplication) -> str | None:
    """Why final approval must wait for the offer, or None. Only the Company Driver agreement exists so far, so only
    company drivers must have signed one (owner 2026-12-11)."""
    if not hiring_terms.is_driver(app) or hiring_terms.read_terms(app).pay_type in ("inc", "oo"):
        return None
    row = await latest(db, int(app.tenant_id), int(app.id))
    if row is not None and row.status == "accepted":
        has_signature = await db.scalar(select(AgreementSignature.id).where(
            AgreementSignature.tenant_id == row.tenant_id, AgreementSignature.agreement_id == row.id))
        if has_signature is None:
            return "The signed agreement has no signature record. Please send the offer again."
        return None
    if row is not None and row.status == "sent" and not is_expired(row):
        return "The offer has been sent. You can approve the application once the applicant signs it."
    if row is not None and row.status == "declined":
        return "The applicant declined the offer. Please send a new offer before you can approve the application."
    return "Please send the offer to the applicant before you can approve the application."


def _evidence_refused(message: str) -> HTTPException:
    return HTTPException(status_code=409, detail={"code": "agreement_evidence_invalid", "message": message})


async def verified_signed_agreement(db: AsyncSession, app: PersonApplication, tenant_slug: str) -> CompensationAgreement | None:
    """Final approval, first step. None when this application has no signed agreement (worker types whose agreement is
    not written yet). Otherwise the accepted agreement, after its evidence is checked: terms hash, the one signature
    record with matching PDF hashes, and both stored PDFs against their hashes."""
    row = await latest(db, int(app.tenant_id), int(app.id), lock=True)
    if row is None or row.status != "accepted":
        return None
    if row.applied_at is not None or row.person_id is not None:
        raise _evidence_refused("This agreement was already applied to a person.")
    snap = row.terms_snapshot or {}
    if not snap.get("terms") or _sha(json.dumps(snap["terms"], sort_keys=True).encode()) != row.terms_sha256:
        raise _evidence_refused("The signed terms do not match their recorded fingerprint, so nothing was approved.")
    signature = await db.scalar(select(AgreementSignature).where(
        AgreementSignature.tenant_id == row.tenant_id, AgreementSignature.agreement_id == row.id))
    if signature is None:
        raise _evidence_refused("The signed agreement has no signature record, so nothing was approved.")
    if signature.presented_pdf_sha256 != row.unsigned_pdf_sha256 or signature.signed_pdf_sha256 != row.signed_pdf_sha256:
        raise _evidence_refused("The signature record does not match the stored agreement, so nothing was approved.")
    storage = get_durable_storage()
    for key, expected in ((row.unsigned_pdf_key, row.unsigned_pdf_sha256), (row.signed_pdf_key, row.signed_pdf_sha256)):
        try:
            data = await asyncio.to_thread(storage.read_bytes, key, STORAGE_MODULE, tenant_slug)
        except Exception:  # missing or unreadable file
            logger.exception("agreement_pdf_unreadable agreement_id=%s", row.id)
            raise _evidence_refused("A stored copy of the signed agreement cannot be read, so nothing was approved.")
        if _sha(data) != expected:
            raise _evidence_refused("A stored copy of the signed agreement was changed, so nothing was approved.")
    return row


def apply_signed_terms(app: PersonApplication, row: CompensationAgreement) -> None:
    """Replace the application's editable pay setup with the signed terms; everything approval applies to People, the
    Payee and the CompensationProfile is derived from this, never from what was typed after signing."""
    hiring_terms.save_terms(app, hiring_terms.HiringTerms(**row.terms_snapshot["terms"]), _now().date(), signed=True)


async def mark_applied(db: AsyncSession, app: PersonApplication, person: Person) -> None:
    """Inside the final approval: the signed agreement now belongs to the Person, and its link stops working. The
    CompensationProfile must exist and carry exactly the signed terms, or the whole approval fails."""
    row = await latest(db, int(app.tenant_id), int(app.id), lock=True)
    if row is None or row.status != "accepted" or row.applied_at is not None:
        return
    await db.flush()  # the database checks the person against the application
    profile = await db.scalar(
        select(CompensationProfile)
        .join(Payee, Payee.id == CompensationProfile.payee_id)
        .where(Payee.tenant_id == app.tenant_id, Payee.person_id == person.id, CompensationProfile.effective_to.is_(None)))
    if profile is None:
        raise _evidence_refused("The pay profile was not created, so nothing was approved.")
    if (profile.agreed_terms or {}) != (row.terms_snapshot or {}).get("terms"):
        raise _evidence_refused("The pay profile does not match the signed agreement, so nothing was approved.")
    row.person_id = person.id
    row.applied_at, row.applied_profile_id = _now(), profile.id
    await revoke_links(db, int(app.tenant_id), row.id)
    await db.flush()


async def summary(db: AsyncSession, tenant_id: int, application_id: int) -> dict | None:
    """What the hiring screen shows about the newest offer."""
    row = await latest(db, tenant_id, application_id)
    if row is None or row.status == "draft":
        return None
    signature = await db.scalar(
        select(AgreementSignature).where(
            AgreementSignature.tenant_id == tenant_id, AgreementSignature.agreement_id == row.id))
    snap = row.terms_snapshot or {}
    return {
        "number": f"AG-{snap.get('number', row.id):04d}",
        "version": row.agreement_no,
        "status": "expired" if is_expired(row) else row.status,
        "sent_to": snap.get("sent_to"),
        "sent_at": row.sent_at.isoformat() if row.sent_at else None,
        "expires_on": snap.get("expires_on"),
        "email_status": row.email_status,
        "signer_name": signature.signer_name if signature else None,
        "signed_at": signature.signed_at.isoformat() if signature else None,
        "declined_reason": row.declined_reason,
        "declined_by": snap.get("employee_name") if row.status == "declined" else None,
        "declined_at": row.responded_at.isoformat() if row.status == "declined" and row.responded_at else None,
    }


def from_snapshot(snap: dict) -> doc.CompanyDriverAgreement:
    return doc.CompanyDriverAgreement(
        company=doc.Company(**snap["company"]), employee_name=snap["employee_name"],
        terms=hiring_terms.HiringTerms(**snap["terms"]), number=snap["number"], version=snap["version"],
        sent_on=date.fromisoformat(snap["sent_on"]), expires_on=date.fromisoformat(snap["expires_on"]),
    )


async def _issue_link(db: AsyncSession, row: CompensationAgreement) -> str:
    """A new token for this version; any earlier one stops working."""
    await revoke_links(db, row.tenant_id, row.id)
    token = secrets.token_urlsafe(32)
    db.add(ApplicationAccessToken(
        tenant_id=row.tenant_id, application_id=None, agreement_id=row.id, token=None,
        token_hash=_sha(token.encode()), expires_at=row.expires_at, purpose=TOKEN_PURPOSE,
    ))
    return token


async def revoke_links(db: AsyncSession, tenant_id: int, agreement_id: int) -> None:
    await db.execute(
        update(ApplicationAccessToken)
        .where(ApplicationAccessToken.tenant_id == tenant_id, ApplicationAccessToken.agreement_id == agreement_id,
               ApplicationAccessToken.revoked_at.is_(None))
        .values(revoked_at=_now())
    )


async def _email_link(db: AsyncSession, row: CompensationAgreement, token: str, base_url: str) -> None:
    """After the offer is committed. A failed email is recorded, never rolls the offer back (§7.6). The agreement is
    locked while the email goes out, and a link that a newer resend already replaced is not emailed, so the newest
    email in the inbox always holds the working link."""
    row = await db.scalar(select(CompensationAgreement).where(CompensationAgreement.id == row.id)
                          .with_for_update().execution_options(populate_existing=True))
    still_valid = await db.scalar(select(ApplicationAccessToken.id).where(
        ApplicationAccessToken.agreement_id == row.id, ApplicationAccessToken.token_hash == _sha(token.encode()),
        ApplicationAccessToken.revoked_at.is_(None)).execution_options(populate_existing=True))
    if row.status != "sent" or still_valid is None:
        await db.rollback()
        return
    snap = row.terms_snapshot or {}
    company = snap["company"]["legal_name"]
    expires = doc.long_date(date.fromisoformat(snap["expires_on"]))
    body = "\n".join([
        f"Hi {snap['employee_name']},",
        "",
        f"{company} has sent you an employment offer. Open this link to read the agreement and sign it:",
        "",
        f"{base_url}/offer?token={token}",
        "",
        f"The offer is valid until {expires}.",
        "If you didn't expect this email, you can ignore it.",
    ])
    row.email_attempts = (row.email_attempts or 0) + 1
    row.last_email_at = _now()
    try:
        await send_company_email(to=snap["sent_to"], subject=f"Your offer from {company}", body=body, tenant_id=int(row.tenant_id),
                                 purpose="hr", event="employment_offer", actor=EmailActor.system("offer_service"))
        row.email_status, row.last_email_error = "sent", None
    except Exception as exc:  # recorded for the Resend button
        logger.exception("offer_email_failed agreement_id=%s", row.id)
        row.email_status, row.last_email_error = "failed", type(exc).__name__
    await db.commit()


async def send(
    db: AsyncSession, app: PersonApplication, *, tenant: PlatformTenant, sender: Person | None,
    sender_user_id: int | None, base_url: str,
) -> CompensationAgreement:
    """Freeze the saved terms, write the PDF, record the offer and email the link. Caller locked ``app``."""
    tenant_id = int(app.tenant_id)
    if app.status != "SUBMITTED" or app.person_id is not None:
        raise _refuse("An offer can be sent only before the person is hired.")
    if hiring_terms.stage(app) < 3:
        raise _refuse("Approve the application first.")
    previous = await latest(db, tenant_id, int(app.id), lock=True)
    if previous and previous.status in LIVE_STATUSES:
        if not is_expired(previous):
            raise _refuse("An offer is already out. Resend it, or withdraw it to send a new one.")
        previous.status = "expired"
        await revoke_links(db, tenant_id, previous.id)
        await db.flush()

    terms = hiring_terms.read_terms(app)
    if terms.pay_type != "payroll":
        raise _refuse("Only the Company Driver agreement is written so far.")
    today = _now().astimezone(_zone(tenant)).date()
    recipient = str((app.intake_payload or {}).get("email") or "").strip()
    if sender is None:
        raise _refuse("Your login is not linked to a person record, so you cannot sign for the company.")
    role_code = await db.scalar(
        select(PersonRole.role_code)
        .where(PersonRole.tenant_id == tenant_id, PersonRole.person_id == sender.id, PersonRole.is_active.is_(True))
        .order_by(PersonRole.is_primary.desc(), PersonRole.id)
        .limit(1))
    profile = await get_company_profile_row(db, tenant_id)
    if profile is None:
        raise _refuse("Company Profile is not set up.")

    row = CompensationAgreement(
        tenant_id=tenant_id, kind="initial_hire", application_id=app.id, status="draft",
        agreement_no=(previous.agreement_no + 1) if previous else 1,
        supersedes_agreement_id=previous.id if previous else None, created_by_user_id=sender_user_id,
    )
    db.add(row)
    await db.flush()
    number = (previous.terms_snapshot or {}).get("number", previous.id) if previous else row.id
    agreement = doc.from_application(
        app, profile, sender=sender, sender_role_code=role_code, number=number, version=row.agreement_no,
        sent_on=today, validity_days=int(tenant.offer_validity_days or 14),
    )
    found = [message for _, message in hiring_terms.missing(app, terms, today)]
    found += [m for m in doc.problems(agreement) if m not in found]
    if not recipient:
        found.append("The application has no email address.")
    if found:
        raise _refuse("The offer cannot be sent yet: " + " ".join(found))

    pdf = doc.render_pdf(agreement)
    key = f"{tenant.slug}/{STORAGE_MODULE}/{row.id}/unsigned-{uuid.uuid4().hex}.pdf"
    await put_bytes_at_storage_key(key, pdf, content_type="application/pdf", module=STORAGE_MODULE, tenant_slug=tenant.slug)

    snapshot = {
        "terms": terms.model_dump(mode="json"), "company": asdict(agreement.company),
        "employee_name": agreement.employee_name, "number": number, "version": row.agreement_no,
        "sent_on": agreement.sent_on.isoformat(), "expires_on": agreement.expires_on.isoformat(), "sent_to": recipient,
        "consent": {"version": doc.CONSENT_VERSION, "text": doc.CONSENT_TEXT},
    }
    row.terms_snapshot = snapshot
    row.terms_sha256 = _sha(json.dumps(snapshot["terms"], sort_keys=True).encode())
    row.effective_from = terms.start_date
    row.template_code = doc.TEMPLATE_CODE
    row.template_version = doc.TEMPLATE_VERSION
    row.template_sha256 = _sha(Path(doc.__file__).read_bytes())
    row.unsigned_pdf_key, row.unsigned_pdf_sha256 = key, _sha(pdf)
    row.sent_at, row.sent_by_user_id = _now(), sender_user_id
    row.expires_at = datetime.combine(agreement.expires_on, time(23, 59, 59), tzinfo=_zone(tenant))
    row.status = "sent"
    await db.flush()
    token = await _issue_link(db, row)
    await db.commit()
    await db.refresh(row)
    await _email_link(db, row, token, base_url)
    return row


async def resend(db: AsyncSession, tenant_id: int, application_id: int, *, base_url: str) -> None:
    row = await latest(db, tenant_id, application_id, lock=True)
    if row is None or row.status != "sent" or is_expired(row):
        raise _refuse("There is no open offer to resend.")
    token = await _issue_link(db, row)
    await db.commit()
    await db.refresh(row)
    await _email_link(db, row, token, base_url)


async def withdraw(db: AsyncSession, tenant_id: int, application_id: int, *, user_id: int | None) -> None:
    row = await latest(db, tenant_id, application_id, lock=True)
    if row is None or row.status not in LIVE_STATUSES:
        raise _refuse("There is no offer to withdraw.")
    app = await db.get(PersonApplication, application_id)
    if row.applied_at is not None or row.person_id is not None or app is None or app.person_id is not None \
            or app.status == "APPROVED":
        raise _refuse("The person is already hired, so this agreement cannot be withdrawn. "
                      "A change of pay is a new agreement.")
    row.status = "withdrawn"
    row.withdrawn_at, row.withdrawn_by_user_id = _now(), user_id
    row.withdraw_reason = "Withdrawn from the hiring screen"
    await revoke_links(db, tenant_id, row.id)


async def by_token(
    db: AsyncSession, tenant_id: int, token: str, *, lock: bool = False
) -> tuple[CompensationAgreement, ApplicationAccessToken]:
    """The applicant's offer. Unknown, expired, revoked and closed all give the same answer."""
    gone = HTTPException(status_code=404, detail="This offer link is not valid any more. Ask the company for a new one.")
    raw = (token or "").strip()
    if not raw:
        raise gone
    access = await db.scalar(select(ApplicationAccessToken).where(
        ApplicationAccessToken.tenant_id == tenant_id, ApplicationAccessToken.purpose == TOKEN_PURPOSE,
        ApplicationAccessToken.token_hash == _sha(raw.encode()), ApplicationAccessToken.revoked_at.is_(None),
        ApplicationAccessToken.expires_at > _now()))
    if access is None:
        raise gone
    query = select(CompensationAgreement).where(
        CompensationAgreement.tenant_id == tenant_id, CompensationAgreement.id == access.agreement_id)
    row = await db.scalar(query.with_for_update().execution_options(populate_existing=True) if lock else query)
    if row is None or row.status not in ("sent", "accepted", "declined"):
        raise gone
    if lock:
        # The lock may have been waited for while HR resent (revoking this link) or the offer expired: check again.
        access = await db.scalar(select(ApplicationAccessToken).where(
            ApplicationAccessToken.id == access.id, ApplicationAccessToken.revoked_at.is_(None),
            ApplicationAccessToken.expires_at > _now()).execution_options(populate_existing=True))
        if access is None or is_expired(row):
            raise gone
    app = await db.get(PersonApplication, row.application_id)
    if app is None or app.status == "REJECTED":
        raise gone
    return row, access


async def sign(
    db: AsyncSession, tenant: PlatformTenant, token: str, *, signer_name: str, consent: bool,
    ip_address: str | None, user_agent: str | None,
) -> None:
    row, access = await by_token(db, int(tenant.id), token, lock=True)
    if row.status != "sent":
        raise _refuse("This offer has already been answered.")
    name = " ".join(signer_name.split())
    if not name:
        raise _refuse("Type your full legal name.", 422)
    if not consent:
        raise _refuse("Tick the box to agree to sign electronically.", 422)
    now = _now()
    signed_local = now.astimezone(_zone(tenant))
    # The signed PDF is the exact PDF that was sent, plus one signature-record page: the wording is never redrawn.
    original = await asyncio.to_thread(get_durable_storage().read_bytes, row.unsigned_pdf_key, STORAGE_MODULE, tenant.slug)
    if _sha(original) != row.unsigned_pdf_sha256:
        logger.error("offer_unsigned_pdf_mismatch agreement_id=%s", row.id)
        raise _refuse("This agreement cannot be signed right now. Ask the company to send it again.")
    consent_version, consent_text = consent_for(row)
    snap = row.terms_snapshot
    page = doc.render_signature_page(
        company_name=snap["company"]["legal_name"], number=snap["number"], version=row.agreement_no,
        employee_name=snap["employee_name"], template_code=row.template_code, template_version=row.template_version,
        consent_version=consent_version, consent_text=consent_text,
        signature=doc.Signature(name=name, when=f"{doc.long_date(signed_local.date())} at {signed_local:%H:%M %Z}",
                                fingerprint=row.unsigned_pdf_sha256))
    pdf = doc.attach_signature_page(original, page)
    key = f"{tenant.slug}/{STORAGE_MODULE}/{row.id}/signed-{uuid.uuid4().hex}.pdf"
    await put_bytes_at_storage_key(key, pdf, content_type="application/pdf", module=STORAGE_MODULE, tenant_slug=tenant.slug)
    row.status = "accepted"
    row.accepted_at = row.responded_at = now
    row.signed_pdf_key, row.signed_pdf_sha256 = key, _sha(pdf)
    await db.flush()  # the database only accepts a signature for an accepted agreement with matching hashes
    db.add(AgreementSignature(
        tenant_id=row.tenant_id, agreement_id=row.id, access_token_id=access.id, signer_name=name[:200], method="typed",
        consent_text_version=consent_version, consent_text_sha256=_sha(consent_text.encode()), signed_at=now,
        ip_address=(ip_address or "")[:64] or None, user_agent=user_agent,
        presented_pdf_sha256=row.unsigned_pdf_sha256, signed_pdf_sha256=row.signed_pdf_sha256,
    ))
    await db.commit()


async def decline(db: AsyncSession, tenant_id: int, token: str, *, reason: str | None) -> None:
    """The applicant says why, so the company can fix a mistake and send a new offer (owner 2026-12-11)."""
    row, _access = await by_token(db, tenant_id, token, lock=True)
    if row.status != "sent":
        raise _refuse("This offer has already been answered.")
    why = (reason or "").strip()
    if not why:
        raise _refuse("Tell us why you are declining.", 422)
    row.status = "declined"
    row.responded_at = _now()
    row.declined_reason = why[:1000]
    await db.commit()
