"""Agreement PDF from the frozen hiring terms (Onboarding MASTER §7). Company Driver template.

This is a template: the values come from the company profile, the application and the saved compensation setup
(``from_application``). Wording, field map and writing rules are the owner's, verbatim:
docs/owner_instructions/2026-12-11-company-driver-agreement-wording.md. Do not reword.

Rules: no raw code is ever printed (a code without wording stops the document), a required field that is empty stops
the document and every such field is listed, optional rows are removed. Pure functions: no database, no storage.
"""
from __future__ import annotations

import io
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.services import text_normalize
from app.models.company_profile import CompanyProfile
from app.models.person import Person
from app.models.person_application import PersonApplication
from app.services.hiring_terms import HiringTerms, read_terms

TEMPLATE_CODE = "company-driver"
TEMPLATE_VERSION = "1"

CONSENT_VERSION = "1"
CONSENT_TEXT = ("I have read this agreement, and I agree to sign it electronically. I understand my electronic "
                "signature has the same effect as a handwritten one.")

DRIVING_KIND = {"long_haul": "long-haul", "city_local": "local city", "shunt_yard": "yard shunting"}
TEAM = {"no": "driving solo", "primary": "as the lead driver of a team", "co_driver": "as a co-driver on a team"}
# The signer's title is their job role (person_roles.role_code). OTHER has no wording, so it cannot sign.
JOB_TITLE = {
    "DIRECTOR": "Director", "HR": "HR", "PAYROLL": "Payroll", "OFFICE_ADMIN": "Office Administrator",
    "DISPATCHER": "Dispatcher", "SAFETY": "Safety", "MECHANIC": "Mechanic", "DRIVER": "Driver",
}
METHOD = {"mile": "Per mile", "hour": "Hourly", "comm": "Commission"}
ARREARS_WEEKS = {1: "one week", 2: "two weeks"}  # 0: the arrears sentences are removed
GROSS_LOAD_PAY = ("Gross Load Pay is the amount the Company sets for each load, excluding HST, and is shown on every "
                  "pay statement.")
WEEKDAY = {1: "Monday", 2: "Tuesday", 3: "Wednesday", 4: "Thursday", 5: "Friday", 6: "Saturday", 7: "Sunday"}
VACATION_METHOD = {"every_pay": "paid with each pay", "accrue": "saved and paid when vacation is taken"}
PROVINCES = text_normalize.CA_PROVINCES


class AgreementIncomplete(ValueError):
    """The agreement cannot be written; ``problems`` names every field that stops it."""

    def __init__(self, problems: list[str]):
        super().__init__("; ".join(problems))
        self.problems = problems


@dataclass(frozen=True)
class Company:
    legal_name: str
    address_street: str
    address_city: str
    address_region: str
    address_postal: str
    phone: str
    email: str
    signer_name: str
    signer_title: str
    operating_name: str | None = None


@dataclass(frozen=True)
class Signature:
    name: str  # typed by the applicant
    when: str
    fingerprint: str  # sha256 of the PDF the applicant was shown


@dataclass(frozen=True)
class CompanyDriverAgreement:
    company: Company
    employee_name: str  # legal first and last name as confirmed on the application
    terms: HiringTerms
    number: int
    version: int
    sent_on: date
    expires_on: date


def offer_expiry(sent_on: date, validity_days: int, hire_date: date) -> date:
    """Sent date + company offer validity, or the day before the hire date, whichever is earlier."""
    return min(sent_on + timedelta(days=validity_days), hire_date - timedelta(days=1))


def from_application(
    app: PersonApplication, profile: CompanyProfile, *, sender: Person, sender_role_code: str | None,
    number: int, version: int, sent_on: date, validity_days: int,
) -> CompanyDriverAgreement:
    """Fill the template from the stored records. Whoever is logged in and sends the offer signs for the company
    (owner 2026-12-11): ``sender`` is that login's Person, ``sender_role_code`` their primary job role."""
    terms = read_terms(app)
    intake = app.intake_payload or {}
    company = Company(
        legal_name=profile.legal_name or "", address_street=profile.address_street or "",
        address_city=profile.address_city or "", address_region=profile.address_region or "",
        address_postal=profile.address_postal or "", phone=profile.company_phone or "",
        email=profile.company_email or "",
        signer_name=" ".join(x.strip() for x in (sender.first_name, sender.last_name) if x and x.strip()),
        signer_title=JOB_TITLE.get(sender_role_code or "", ""),
        operating_name=profile.operating_name,
    )
    name = " ".join(str(intake.get(k) or "").strip() for k in ("first_name", "last_name")).strip()
    expires = offer_expiry(sent_on, validity_days, terms.hire_date) if terms.hire_date else sent_on
    return CompanyDriverAgreement(company=company, employee_name=name, terms=terms, number=number, version=version,
                                  sent_on=sent_on, expires_on=expires)


def long_date(d: date) -> str:
    return f"{d:%B} {d.day}, {d.year}"


def money(value: Decimal) -> str:
    """$0.62, $20.00, $2,100.00; a rate with more decimals keeps them ($0.625)."""
    text = f"{value:,.4f}".rstrip("0")
    whole, _, cents = text.partition(".")
    return f"${whole}.{cents.ljust(2, '0')}"


def percent(value: Decimal) -> str:
    return f"{value:f}".rstrip("0").rstrip(".") + "%" if "." in f"{value:f}" else f"{value:f}%"


def ordinal(day: str) -> str | None:
    if day == "Last day":
        return "last day of the month"
    if not day.isdigit() or not 1 <= int(day) <= 31:
        return None
    n = int(day)
    suffix = "th" if 11 <= n % 100 <= 13 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"


def province_name(stored: str | None) -> str | None:
    text = (stored or "").strip()
    if text.upper() in PROVINCES:
        return PROVINCES[text.upper()]
    return next((name for name in PROVINCES.values() if name.lower() == text.lower()), None)


def _pay_frequency(t: HiringTerms) -> str | None:
    if t.frequency in ("WEEKLY", "BIWEEKLY") and t.payday in WEEKDAY:
        every = "every week" if t.frequency == "WEEKLY" else "every two weeks"
        return f"{every}, on {WEEKDAY[t.payday]}"
    if t.frequency == "SEMI_MONTHLY":
        first, second = ordinal(t.payday_first or ""), ordinal(t.payday_second or "")
        return f"twice a month, on the {first} and the {second}" if first and second else None
    if t.frequency == "MONTHLY":
        first = ordinal(t.payday_first or "")
        return f"once a month, on the {first}" if first else None
    return None


def problems(a: CompanyDriverAgreement) -> list[str]:
    """Everything that stops this agreement from being written."""
    t, c = a.terms, a.company
    out: list[str] = []

    def need(ok: object, message: str) -> None:
        if not ok:
            out.append(message)

    for value, label in (
        (c.legal_name, "Company legal name"), (c.address_street, "Company street address"),
        (c.address_city, "Company city"), (c.address_region, "Company province"),
        (c.address_postal, "Company postal code"), (c.phone, "Company phone"), (c.email, "Company email"),
        (c.signer_name, "Your name (you sign for the company)"),
        (c.signer_title, "Your job role (it is printed as your title)"),
    ):
        need((value or "").strip(), f"{label} is missing.")
    name = (a.employee_name or "").strip()
    need(name, "The person's legal name is missing.")
    need(not name or not name.isupper(), "The person's name is all capitals: confirm the name as it should be written.")
    need(t.pay_type == "payroll", "This template is for a Company Driver only.")
    need(t.driving_kind in DRIVING_KIND, "Kind of driving is missing.")
    need(t.team in TEAM, "Single or team driver is missing.")
    need(province_name(t.province), "Province of employment must be a province or territory.")
    need((t.licence_class or "").strip(), "Licence class is missing.")
    need(t.hire_date, "Hire date is missing.")
    need(t.start_date, "Start date is missing.")
    need(t.method in METHOD, "Pay method must be per mile, hourly or commission.")
    need(t.method != "comm" or t.commission_pct, "Commission percentage is missing.")
    need(t.currency, "Pay currency is missing.")
    if t.method == "mile":
        need(t.rate_per_mile, "Rate per mile is missing.")
        need(t.empty_miles, "Say whether empty miles are paid.")
        need(t.empty_miles != "paid" or t.empty_rate, "Empty mile rate is missing.")
    if t.method == "hour":
        need(t.hourly_rate, "Rate per hour is missing.")
    need(_pay_frequency(t), "Pay frequency or payday is missing.")
    need(t.overtime, "Overtime is missing.")
    need(t.vacation_pct or t.vacation_weeks, "Vacation is missing.")
    need(not t.vacation_pct or t.vacation_method in VACATION_METHOD, "Vacation pay method is missing.")
    need(a.sent_on <= a.expires_on, "The hire date must be after today, so the offer can be signed before it.")
    return out


def render_pdf(a: CompanyDriverAgreement, *, signature: Signature | None = None) -> bytes:
    """The agreement, unsigned or with the signature record. Raises AgreementIncomplete instead of printing a blank
    or a code."""
    found = problems(a)
    if found:
        raise AgreementIncomplete(found)
    t, c = a.terms, a.company

    base = getSampleStyleSheet()["Normal"]
    body = ParagraphStyle("body", parent=base, fontName="Helvetica", fontSize=10, leading=14, spaceAfter=6)
    small = ParagraphStyle("small", parent=body, fontSize=8.5, leading=11, textColor=colors.HexColor("#555555"), spaceAfter=0)
    company_style = ParagraphStyle("company", parent=body, fontName="Helvetica-Bold", fontSize=14, leading=18, spaceAfter=2)
    title = ParagraphStyle("title", parent=body, fontName="Helvetica-Bold", fontSize=17, leading=21, spaceBefore=16, spaceAfter=2)
    heading = ParagraphStyle("heading", parent=body, fontName="Helvetica-Bold", fontSize=11, spaceBefore=8, spaceAfter=4)
    bullet = ParagraphStyle("bullet", parent=body, leftIndent=14, bulletIndent=2, spaceAfter=2)

    def p(text: str, style: ParagraphStyle = body) -> Paragraph:
        return Paragraph(escape(text), style)

    company_name = c.legal_name + (f" DBA {c.operating_name}" if (c.operating_name or "").strip() else "")
    province = province_name(t.province)
    number = f"AG-{a.number:04d}"

    story = [
        p(company_name, company_style),
        p(f"{c.address_street}, {c.address_city}, {text_normalize.province(c.address_region) or ''} "
          f"{c.address_postal}", small),
        p(f"{text_normalize.format_phone(c.phone)} · {c.email}", small),
        Spacer(1, 6),
        p(f"Agreement {number}, version {a.version}", small),
        p(f"Sent {long_date(a.sent_on)}", small),
        p(f"Offer valid until {long_date(a.expires_on)}", small),
        p("Employment Agreement", title),
        p("Company Driver", body),
    ]

    def clause(head: str, *paragraphs: str) -> None:
        story.append(p(head, heading))
        story.extend(p(x) for x in paragraphs if x)

    clause("1. Parties",
           f'This agreement is between {company_name} (the "Company") and {a.employee_name} (the "Employee").')
    clause("2. Position",
           "The Company employs the Employee as a Company Driver, operating Company trucks and trailers. "
           f"The work is {DRIVING_KIND[t.driving_kind]}, {TEAM[t.team]}. The province of employment is {province}. "
           "The Employee reports to the Company and follows lawful directions from Company dispatch and management. "
           "No dispatch instruction changes this agreement.",
           f"The Employee must hold and keep a valid Class {t.licence_class} licence, a satisfactory driving abstract, "
           "a valid medical certificate, and any documents required to cross the border (such as a passport or FAST "
           "card) when assigned to cross-border work.")
    start = f"The hire date is {long_date(t.hire_date)}, and the first working day is {long_date(t.start_date)}."
    if t.probation_days:
        start += (f" The first {t.probation_days} days are a probation period. Nothing in this clause reduces the "
                  "Employee's minimum rights under the employment standards law that applies to the Company.")
    clause("3. Start date and probation" if t.probation_days else "3. Start date", start)

    rows = [("Pay method", METHOD[t.method])]
    if t.method == "mile":
        rows.append(("Rate per mile", f"{money(t.rate_per_mile)} {t.currency}"))
    if t.method == "hour":
        rows.append(("Rate per hour", f"{money(t.hourly_rate)} {t.currency}"))
    if t.method == "comm":
        rows.append(("Commission", f"{percent(t.commission_pct)} of the Gross Load Pay ({t.currency})"))
    if t.method == "mile" and t.empty_miles == "paid":
        rows.append(("Empty miles", f"Paid at {money(t.empty_rate)} per mile"))
    if t.detention_rate:
        rows.append(("Detention", f"{money(t.detention_rate)} per hour"))
    if t.stop_pay:
        rows.append(("Extra stops", f"{money(t.stop_pay)} per stop"))
    table = Table([[p(k), p(v)] for k, v in rows], colWidths=[1.8 * inch, 4.7 * inch], hAlign="LEFT")
    table.setStyle(TableStyle([
        ("LINEBELOW", (0, 0), (-1, -1), 0.5, colors.HexColor("#cccccc")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
    ]))
    story += [p("4. Pay", heading), table, Spacer(1, 6)]
    if t.method == "mile":
        story.append(p("Miles are calculated by the Company's routing system for each trip, and the Employee can see "
                       "them on every pay statement."))
    if t.method == "comm":
        story.append(p(GROSS_LOAD_PAY))
    story.append(p("The Company reimburses approved work expenses (such as lumper fees, scale tickets and parking) when "
                   "the Employee submits receipts. The Company may give a cash advance at the Employee's request; an "
                   "advance is repaid from the Employee's pay only as the Employee agrees in writing when the advance "
                   "is given."))

    arrears = ""
    if t.hold_weeks:
        weeks = ARREARS_WEEKS[t.hold_weeks]
        arrears = (f" Pay is paid {weeks} in arrears: each pay day pays for work up to the end of the previous week, so "
                   f"trip records and paperwork can be completed. The first pay day is {weeks} after the end of the "
                   "first week of work.")
    clause("5. Pay schedule", f"The Employee is paid {_pay_frequency(t)}.{arrears}")

    overtime = ("Overtime is paid as required by the employment standards law that applies to the Company."
                if t.overtime == "none" else
                f"Overtime is paid at one and a half times the regular rate for hours worked over {t.overtime} in a "
                "week, as required by the employment standards law that applies to the Company.")
    clause("6. Hours of work and overtime",
           "The Employee follows the hours-of-service rules and records all duty time on the electronic logging device. "
           f"{overtime} Hours vary with assignments, and the Company does not guarantee a minimum number of hours or "
           "miles.")

    vacation = (f"Vacation pay is {percent(t.vacation_pct)} of wages, {VACATION_METHOD[t.vacation_method]}."
                if t.vacation_pct else
                f"The Employee receives {t.vacation_weeks.normalize():f} weeks of paid vacation per year.")
    clause("7. Vacation pay",
           f"{vacation} The Employee receives public holidays and holiday pay as required by the employment standards "
           "law that applies to the Company.")

    deducted = ["income tax"]
    if t.cpp == "deduct":
        deducted.append("Canada Pension Plan contributions")
    if t.ei == "deduct":
        deducted.append("Employment Insurance premiums")
    listed = deducted[0] if len(deducted) == 1 else ", ".join(deducted[:-1]) + " and " + deducted[-1]
    clause("8. Deductions",
           f"The Company deducts {listed} as required by law. Income tax is based on the TD1 forms the Employee "
           "completes. The Company makes no other deduction from wages unless the law allows it or the Employee agrees "
           "to it in writing.")

    story.append(p("9. Driver responsibilities", heading))
    for line in (
        "Hold a valid licence of the required class, and tell the Company right away if it is suspended, restricted or about to expire.",
        "Follow hours-of-service rules, keep accurate logs, and comply with drug and alcohol testing requirements.",
        "Complete pre-trip and post-trip inspections, and report defects, accidents and incidents immediately.",
        "Carry no unauthorized passengers, and use Company equipment only for Company work.",
        "Submit bills of lading, proof of delivery and receipts promptly.",
    ):
        story.append(Paragraph(escape(line), bullet, bulletText="•"))

    clause("10. Company property",
           "Trucks, trailers, keys, logging devices, fuel cards, documents, ELD records and any other equipment or "
           "records the Company provides remain Company property. The Employee returns them in good order when "
           "employment ends.")
    clause("11. Confidentiality",
           "The Employee keeps customer, rate and shipment information confidential, during and after employment.")
    clause("12. Ending employment",
           "Either party may end employment by giving the notice required by the employment standards law that applies "
           "to the Company. Nothing in this agreement gives the Employee less than that law requires. Final pay, "
           "including any vacation pay owed, is paid within the time that law requires.")
    clause("13. General",
           "This agreement, together with the Company policies given to the Employee, is the whole agreement. Any "
           "change to pay or terms is made by a new written agreement that both parties sign. The laws of "
           f"{province} and the federal laws of Canada that apply govern this agreement.")

    signatures = Table(
        [[p("For the Company"), p("Employee")],
         [p(f"{c.signer_name}, {c.signer_title}"), p(a.employee_name)],
         [p(""), p("Signed electronically, see below", small)]]
        + ([[p(""), p(signature.name)]] if signature else []),
        colWidths=[3.25 * inch, 3.25 * inch], hAlign="LEFT")
    signatures.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 0), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    story.append(KeepTogether([
        Spacer(1, 12), signatures, Spacer(1, 6),
        p(f"Electronic signature record: agreement {number} v{a.version} · template {TEMPLATE_CODE} v{TEMPLATE_VERSION}"
          + (f" · document fingerprint {signature.fingerprint[:4]}…{signature.fingerprint[-4:]} · signed "
             f"{signature.when} · IP address recorded" if signature else " · not signed yet"), small),
    ]))

    out = io.BytesIO()
    SimpleDocTemplate(out, pagesize=LETTER, leftMargin=inch, rightMargin=inch, topMargin=0.6 * inch,
                      bottomMargin=0.6 * inch, title=f"Employment Agreement {number}", author=company_name,
                      invariant=1).build(story)
    return out.getvalue()


def render_signature_page(
    *, company_name: str, number: int, version: int, employee_name: str, signature: Signature,
    template_code: str, template_version: str, consent_version: str, consent_text: str,
) -> bytes:
    """One page of signature evidence. It is added after the original pages; the agreement wording is never redrawn,
    so an offer signed after a template change still carries exactly the wording that was sent."""
    base = getSampleStyleSheet()["Normal"]
    body = ParagraphStyle("body", parent=base, fontName="Helvetica", fontSize=10, leading=14, spaceAfter=6)
    head = ParagraphStyle("head", parent=body, fontName="Helvetica-Bold", fontSize=15, leading=19, spaceAfter=10)
    small = ParagraphStyle("small", parent=body, fontSize=8.5, leading=11, textColor=colors.HexColor("#555555"))
    rows = [
        ("Agreement", f"AG-{number:04d} version {version}"),
        ("Company", company_name),
        ("Employee", employee_name),
        ("Signed electronically by", signature.name),
        ("Signed on", signature.when),
        ("Template", f"{template_code} v{template_version}"),
        ("Consent wording", f"version {consent_version}"),
        ("IP address", "recorded with the signature"),
    ]
    table = Table([[Paragraph(f"<b>{k}</b>", body), Paragraph(escape(v), body)] for k, v in rows],
                  colWidths=[1.9 * inch, 4.6 * inch], hAlign="LEFT")
    table.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.5, colors.HexColor("#cccccc")), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    story = [
        Paragraph("Electronic signature record", head), table, Spacer(1, 10),
        Paragraph(f"<b>Consent given:</b> {escape(consent_text)}", body), Spacer(1, 6),
        Paragraph(f"Fingerprint (SHA-256) of the agreement pages that were sent and signed: {signature.fingerprint}", small),
    ]
    out = io.BytesIO()
    SimpleDocTemplate(out, pagesize=LETTER, leftMargin=inch, rightMargin=inch, topMargin=inch, bottomMargin=inch,
                      title=f"Signature record AG-{number:04d}", author=company_name, invariant=1).build(story)
    return out.getvalue()


def attach_signature_page(original_pdf: bytes, page_pdf: bytes) -> bytes:
    """The original pages unchanged, then the signature record page."""
    from pypdf import PdfReader, PdfWriter

    writer = PdfWriter()
    for source in (original_pdf, page_pdf):
        for page in PdfReader(io.BytesIO(source)).pages:
            writer.add_page(page)
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()
