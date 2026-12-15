"""Invoice PDF (reportlab). One function; the same numbers the screen shows. No logo, no external fonts."""
from __future__ import annotations

import io
import json
from datetime import date

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from xml.sax.saxutils import escape


def money(cents: int) -> str:
    sign = "-" if cents < 0 else ""
    return f"{sign}${abs(cents) / 100:,.2f}"


def _p(text: str | None, style) -> Paragraph:
    return Paragraph(escape(text or "").replace("\n", "<br/>"), style)


def invoice_pdf(*, invoice, company_name: str, account_no: str, seller, paid_cents: int, credited_cents: int) -> bytes:
    ss = getSampleStyleSheet()
    body = ParagraphStyle("b", parent=ss["Normal"], fontSize=9.5, leading=13)
    small = ParagraphStyle("s", parent=body, fontSize=8.5, textColor=colors.HexColor("#555555"))
    big = ParagraphStyle("h", parent=ss["Heading1"], fontSize=20, leading=24, spaceAfter=2)
    right = ParagraphStyle("r", parent=body, alignment=2)
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=letter, leftMargin=0.8 * inch, rightMargin=0.8 * inch, topMargin=0.8 * inch, bottomMargin=0.8 * inch,
                            title=f"Invoice {invoice.invoice_no}", author=seller.legal_name or "TruckERP")
    status = {"PAID": "PAID", "VOID": "VOID", "ISSUED": "DUE"}.get(invoice.status, invoice.status)
    seller_lines = "\n".join(x for x in (seller.legal_name, seller.address, f"Tax no. {seller.tax_number}" if seller.tax_number else None) if x)
    head = Table([[[Paragraph("Invoice", big), _p(f"{invoice.invoice_no} · {status}", body)], _p(seller_lines or "TruckERP", right)]],
                 colWidths=[3.4 * inch, 3.5 * inch])
    head.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP")]))
    bill = Table([[[_p("Bill to", small), _p(company_name, ParagraphStyle("bt", parent=body, fontName="Helvetica-Bold")), _p(f"Account {account_no}", body)],
                   _p(f"Issued {invoice.issued_at.date().isoformat()}\nPeriod {invoice.period_start.isoformat()} to {invoice.period_end.isoformat()}\n"
                      f"Due {invoice.due_on.isoformat()}", right)]], colWidths=[3.4 * inch, 3.5 * inch])
    bill.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP")]))
    rows = [[_p("Description", body), _p("Amount (CAD)", right)]]
    for ln in json.loads(invoice.lines):
        desc = escape(ln["description"]) + (f"<br/><font size=8 color='#666666'>{escape(ln['detail'])}</font>" if ln.get("detail") else "")
        rows.append([Paragraph(desc, body), _p(money(ln["amount_cents"]), right)])
    items = Table(rows, colWidths=[5.2 * inch, 1.7 * inch])
    items.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, 0), 0.8, colors.HexColor("#999999")), ("LINEBELOW", (0, 1), (-1, -1), 0.25, colors.HexColor("#dddddd")),
                               ("VALIGN", (0, 0), (-1, -1), "TOP"), ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold")]))
    due = max(0, invoice.total_cents - paid_cents - credited_cents) if invoice.status != "VOID" else 0
    tot = [["Subtotal after discount", money(invoice.subtotal_cents - invoice.discount_cents)]]
    if invoice.tax_cents or invoice.tax_label:
        tot.append([invoice.tax_label or "Tax", money(invoice.tax_cents)])
    tot.append(["Total", money(invoice.total_cents)])
    if paid_cents:
        tot.append(["Paid", money(paid_cents)])
    if credited_cents:
        tot.append(["Credit notes", money(credited_cents)])
    tot.append(["Amount due", money(due)])
    totals = Table([[_p(a, right), _p(b, right)] for a, b in tot], colWidths=[1.9 * inch, 1.3 * inch], hAlign="RIGHT")
    totals.setStyle(TableStyle([("FONTNAME", (0, len(tot) - 1), (-1, len(tot) - 1), "Helvetica-Bold"), ("LINEABOVE", (0, len(tot) - 1), (-1, len(tot) - 1), 0.8, colors.black)]))
    story = [head, Spacer(1, 16), bill, Spacer(1, 18), items, Spacer(1, 10), totals, Spacer(1, 22)]
    if seller.payment_instructions and invoice.status != "PAID":
        story += [_p("How to pay", ParagraphStyle("hp", parent=body, fontName="Helvetica-Bold")), _p(seller.payment_instructions, body),
                  _p(f"Please quote {invoice.invoice_no} or {account_no}.", body), Spacer(1, 12)]
    if invoice.status == "VOID":
        story += [_p(f"This invoice was voided on {invoice.voided_at.date().isoformat() if invoice.voided_at else ''}.", body)]
    if seller.invoice_footer:
        story += [_p(seller.invoice_footer, small)]
    doc.build(story)
    return buf.getvalue()
