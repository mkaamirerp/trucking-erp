"""A signed offer keeps the exact pages that were sent; signing adds one evidence page and redraws nothing."""
from __future__ import annotations

import io

from pypdf import PdfReader
from reportlab.lib.pagesizes import LETTER
from reportlab.pdfgen import canvas

from app.services import agreement_document as doc


def _sent_pdf(wording: str) -> bytes:
    out = io.BytesIO()
    c = canvas.Canvas(out, pagesize=LETTER, invariant=1)
    c.drawString(72, 700, wording)
    c.showPage()
    c.save()
    return out.getvalue()


def _signature_page() -> bytes:
    return doc.render_signature_page(
        company_name="Maple Road Freight Inc.", number=7, version=2, employee_name="Harpreet Singh Gill",
        template_code="company-driver", template_version="1", consent_version="1", consent_text=doc.CONSENT_TEXT,
        signature=doc.Signature(name="Harpreet Singh Gill", when="December 12, 2026 at 10:15 EST", fingerprint="ab" * 32))


def test_signed_pdf_keeps_original_pages_unchanged_and_adds_one_page():
    original = _sent_pdf("Probation is 60 days. Pay is $0.65 per mile.")
    signed = PdfReader(io.BytesIO(doc.attach_signature_page(original, _signature_page())))
    sent = PdfReader(io.BytesIO(original))
    assert len(signed.pages) == len(sent.pages) + 1
    assert signed.pages[0].extract_text() == sent.pages[0].extract_text()
    assert "Probation is 60 days" in signed.pages[0].extract_text()


def test_signature_page_carries_the_evidence_not_the_wording():
    text = PdfReader(io.BytesIO(_signature_page())).pages[0].extract_text()
    for needle in ("AG-0007 version 2", "Harpreet Singh Gill", "company-driver v1", "ab" * 32, doc.CONSENT_TEXT[:30]):
        assert needle in text
