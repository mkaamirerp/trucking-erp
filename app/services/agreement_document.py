"""Agreement PDF from the frozen hiring terms (Onboarding MASTER §7). Company Driver template.

Wording, field map and writing rules are the owner's, verbatim:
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

from app.services.hiring_terms import HiringTerms

TEMPLATE_CODE = "company-driver"
TEMPLATE_VERSION = "1"

CONSENT_VERSION = "1"
CONSENT_TEXT = ("I have read this agreement, and I agree to sign it electronically. I understand my electronic "
                "signature has the same effect as a handwritten one.")

DRIVING_KIND = {"long_haul": "long-haul", "city_local": "local city", "shunt_yard": "yard shunting"}
TEAM = {"no": "driving solo", "primary": "as the lead driver of a team", "co_driver": "as a co-driver on a team"}
METHOD = {"mile": "Per mile", "hour": "Hourly"}  # commission for a company driver: owner decision pending
WEEKDAY = {1: "Monday", 2: "Tuesday", 3: "Wednesday", 4: "Thursday", 5: "Friday", 6: "Saturday", 7: "Sunday"}
VACATION_METHOD = {"every_pay": "paid with each pay", "accrue": "saved and paid when vacation is taken"}
PROVINCES = {
    "AB": "Alberta", "BC": "British Columbia", "MB": "Manitoba", "NB": "New Brunswick",
    "NL": "Newfoundland and Labrador", "NS": "Nova Scotia", "NT": "Northwest Territories", "NU": "Nunavut",
    "ON": "Ontario", "PE": "Prince Edward Island", "QC": "Quebec", "SK": "Saskatchewan", "YT": "Yukon",
}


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
class CompanyDriverAgreement:
    company: Company
    employee_name: str  # legal first and last name as confirmed on the application
    terms: HiringTerms
    licence_class: str
    number: int
    version: int
    sent_on: date
    expires_on: date
    probation_months: int | None = None


def offer_expiry(sent_on: date, validity_days: int, hire_date: date) -> date:
    """Sent date + company offer validity, or the day before the hire date, whichever is earlier."""
    return min(sent_on + timedelta(days=validity_days), hire_date - timedelta(days=1))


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
        (c.signer_name, "Name of the person signing for the company"),
        (c.signer_title, "Title of the person signing for the company"),
    ):
        need((value or "").strip(), f"{label} is missing.")
    name = (a.employee_name or "").strip()
    need(name, "The person's legal name is missing.")
    need(not name or not name.isupper(), "The person's name is all capitals: confirm the name as it should be written.")
    need(t.pay_type == "payroll", "This template is for a Company Driver only.")
    need(t.driving_kind in DRIVING_KIND, "Kind of driving is missing.")
    need(t.team in TEAM, "Single or team driver is missing.")
    need(province_name(t.province), "Province of employment must be a province or territory.")
    need((a.licence_class or "").strip(), "Licence class is missing.")
    need(t.hire_date, "Hire date is missing.")
    need(t.start_date, "Start date is missing.")
    need(t.method in METHOD, "Pay method must be per mile or hourly.")
    need(t.currency, "Pay currency is missing.")
    if t.method == "mile":
        need(t.rate_per_mile, "Rate per mile is missing.")
        need(t.empty_miles, "Say whether empty miles are paid.")
        need(t.empty_miles != "paid" or t.empty_rate, "Empty mile rate is missing.")
    if t.method == "hour":
        need(t.hourly_rate, "Rate per hour is missing.")
    need(_pay_frequency(t), "Pay frequency or payday is missing.")
    need(t.hold_weeks in (0, 1), "There is no approved wording yet for pay two weeks in arrears.")
    need(t.overtime, "Overtime is missing.")
    need(t.vacation_pct or t.vacation_weeks, "Vacation is missing.")
    need(not t.vacation_pct or t.vacation_method in VACATION_METHOD, "Vacation pay method is missing.")
    need(a.sent_on <= a.expires_on, "The hire date must be after today, so the offer can be signed before it.")
    return out


def render_pdf(a: CompanyDriverAgreement) -> bytes:
    """The unsigned agreement. Raises AgreementIncomplete instead of printing a blank or a code."""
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
        p(f"{c.address_street}, {c.address_city}, {c.address_region} {c.address_postal}", small),
        p(f"{c.phone} · {c.email}", small),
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
           f"The Employee must hold and keep a valid Class {a.licence_class} licence, a satisfactory driving abstract, "
           "a valid medical certificate, and any documents required to cross the border (such as a passport or FAST "
           "card) when assigned to cross-border work.")
    start = f"The hire date is {long_date(t.hire_date)}, and the first working day is {long_date(t.start_date)}."
    if a.probation_months:
        start += (f" The first {a.probation_months} months are a probation period. Nothing in this clause reduces the "
                  "Employee's minimum rights under the employment standards law that applies to the Company.")
    clause("3. Start date and probation" if a.probation_months else "3. Start date", start)

    rate = t.rate_per_mile if t.method == "mile" else t.hourly_rate
    rows = [("Pay method", METHOD[t.method]),
            ("Rate per mile" if t.method == "mile" else "Rate per hour", f"{money(rate)} {t.currency}")]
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
    story.append(p("The Company reimburses approved work expenses (such as lumper fees, scale tickets and parking) when "
                   "the Employee submits receipts. The Company may give a cash advance at the Employee's request; an "
                   "advance is repaid from the Employee's pay only as the Employee agrees in writing when the advance "
                   "is given."))

    arrears = ""
    if t.hold_weeks == 1:
        arrears = (" Pay is paid one week in arrears: each pay day pays for work up to the end of the previous week, so "
                   "trip records and paperwork can be completed. The first pay day is one week after the end of the "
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
         [p(""), p("Signed electronically, see below", small)]],
        colWidths=[3.25 * inch, 3.25 * inch], hAlign="LEFT")
    signatures.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 0), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    story.append(KeepTogether([
        Spacer(1, 12), signatures, Spacer(1, 6),
        p(f"Electronic signature record: agreement {number} v{a.version} · template {TEMPLATE_CODE} v{TEMPLATE_VERSION}"
          " · not signed yet", small),
    ]))

    out = io.BytesIO()
    SimpleDocTemplate(out, pagesize=LETTER, leftMargin=inch, rightMargin=inch, topMargin=0.6 * inch,
                      bottomMargin=0.6 * inch, title=f"Employment Agreement {number}", author=company_name,
                      invariant=1).build(story)
    return out.getvalue()
