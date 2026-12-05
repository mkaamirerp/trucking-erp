"""Digital (text) PDFs of the owner's NY Tolls by Mail bill 20068839902 (scan 'tolls.pdf', CamScanner 2026-11-30).

Run from the repo root: python3 scenario/make_toll_samples.py
Writes two files:
  - TOLLS_BY_MAIL_20068839902_DIGITAL.pdf : faithful transcription (real July 2026 dates), for parser tests.
  - TOLLS_BY_MAIL_SCENARIO01_USD.pdf      : same bill with every date shifted +137 days so the trips fall on
    2026-12-04..12-08 (Scenario 01 Toronto -> Boston -> Albany -> Toronto window). Amounts, plate, plazas unchanged.
No logos, barcodes or QR codes. Every page carries a footer saying it is a transcription for TruckERP testing.
"""
from datetime import date, timedelta
from decimal import Decimal as D
import sys
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter
from reportlab.lib.colors import HexColor, black

W, H = letter
GREY = HexColor("#D9D9D9")
OUT = sys.argv[1] if len(sys.argv) > 1 else "scenario/samples"

# Lane Txn ID, plate, agency, entry, exit, class, MM/DD/YY, time, amount  (transcribed from the scan)
ROWS = [
    ("34125858568", "ON PB48591", "NYSTA", "", "Grand Island N", "5H", "07/20/26", "18:40", "7.42"),
    ("34125383416", "ON PB48591", "NYSTA", "50", "48", "5H", "07/20/26", "19:27", "12.61"),
    ("34125356425", "ON PB48591", "NYSTA", "48", "47", "5H", "07/20/26", "22:02", "4.83"),
    ("34125199501", "ON PB48591", "NYSTA", "47", "46", "5H", "07/20/26", "22:11", "6.73"),
    ("34125126084", "ON PB48591", "NYSTA", "46", "45", "5H", "07/20/26", "22:21", "4.78"),
    ("34125066370", "ON PB48591", "NYSTA", "45", "44", "5H", "07/20/26", "22:31", "1.61"),
    ("34129849361", "ON PB48591", "NYSTA", "41", "39", "5H", "07/21/26", "00:12", "12.89"),
    ("34129715172", "ON PB48591", "NYSTA", "39", "36", "5H", "07/21/26", "00:23", "2.75"),
    ("34129641183", "ON PB48591", "NYSTA", "36", "35", "5H", "07/21/26", "00:25", "1.67"),
    ("34129563564", "ON PB48591", "NYSTA", "35", "34A", "5H", "07/21/26", "00:28", "0.98"),
    ("34129421802", "ON PB48591", "NYSTA", "34A", "25A", "5H", "07/21/26", "02:20", "49.15"),
    ("34129354495", "ON PB48591", "NYSTA", "25A", "25", "5H", "07/21/26", "02:23", "2.08"),
    ("34129205475", "ON PB48591", "NYSTA", "25", "24", "5H", "07/21/26", "02:31", "2.49"),
    ("34129121411", "ON PB48591", "NYSTA", "24", "23", "5H", "07/21/26", "02:35", "2.48"),
    (None, "ON PB48591", "NYSTA", "23", "B3", "5H", "07/21/26", "03:03", "18.34"),  # Txn ID partly hidden on scan
    ("34133476148", "ON PB48591", "NYSTA", "B3", "23", "5H", "07/22/26", "16:51", "18.34"),
    ("34133615684", "ON PB48591", "NYSTA", "23", "24", "5H", "07/22/26", "16:57", "2.48"),
    ("34133787329", "ON PB48591", "NYSTA", "25", "25A", "5H", "07/22/26", "17:11", "2.08"),
    ("34134084268", "ON PB48591", "NYSTA", "34A", "35", "5H", "07/22/26", "19:10", "0.98"),
    ("34134199563", "ON PB48591", "NYSTA", "35", "36", "5H", "07/22/26", "19:13", "1.67"),
    ("34134575735", "ON PB48591", "NYSTA", "44", "45", "5H", "07/22/26", "20:14", "1.61"),
    ("34134614376", "ON PB48591", "NYSTA", "45", "46", "5H", "07/22/26", "20:24", "4.78"),
    ("34134680719", "ON PB48591", "NYSTA", "46", "47", "5H", "07/22/26", "20:34", "6.73"),
    ("34141088998", "ON PB48591", "NYSTA", "47", "46", "5H", "07/23/26", "09:46", "6.73"),
    ("34140904216", "ON PB48591", "NYSTA", "46", "45", "5H", "07/23/26", "10:00", "4.78"),
    ("34145994601", "ON PB48591", "NYSTA", "44", "45", "5H", "07/24/26", "18:34", "1.61"),
    ("34144308038", "ON PB48591", "NYSTA", "", "Grand Island S", "4L", "07/24/26", "20:29", "3.05"),
    ("", "", "NYSTA", "", "Toll Admin. Surcharge", "", "07/30/26", "", "2.00"),
]
ILLEGIBLE_ID_FAITHFUL = "34129?????90"   # only "3..." and "...90" readable on the scan
ILLEGIBLE_ID_SCENARIO = "34129028390"    # invented for the scenario copy (noted in README)


def shift(mmddyy, days):
    m, d, y = mmddyy.split("/")
    t = date(2000 + int(y), int(m), int(d)) + timedelta(days=days)
    return t.strftime("%m/%d/%y")


def build(path, days, txn_fill, label):
    c = canvas.Canvas(path, pagesize=letter)
    c.setTitle(f"NY Tolls by Mail bill 20068839902 - digital transcription ({label})")
    sd = lambda s: shift(s, days) if s else s
    bill_date, due = sd("07/30/26"), sd("10/26/26")
    total = sum(D(r[8]) for r in ROWS)
    assert total == D("187.65")

    def footer(n):
        c.setFont("Helvetica", 7); c.setFillColor(HexColor("#777777"))
        c.drawString(36, 20, f"Digital transcription for TruckERP testing ({label}) of the owner's scanned bill; "
                             "not an official toll invoice.")
        c.drawRightString(W - 36, 20, f"Page {n} of 3"); c.setFillColor(black)

    # ---- page 1
    c.setFont("Helvetica-Bold", 20); c.drawCentredString(W / 2, H - 50, "TOLLS BY MAIL")
    c.setFont("Helvetica-Bold", 9); c.drawCentredString(W / 2, H - 64, "OFFICIAL TOLL INVOICE")
    c.setFont("Helvetica", 8)
    c.drawString(36, H - 44, "MTA Bridges and Tunnels | Port Authority NY NJ"); c.drawString(36, H - 55, "New York State Thruway Authority | Bridge Authority")
    c.setFont("Helvetica-Bold", 11)
    c.drawRightString(W - 36, H - 44, f"BILL DATE: {bill_date}")
    c.drawRightString(W - 36, H - 58, "ACCOUNT No: 770226795")
    c.drawRightString(W - 36, H - 72, "TOLL BILL No: 20068839902")
    c.setFont("Helvetica-Bold", 14); c.drawRightString(W - 36, H - 96, "BUSINESS TOLL BILL")
    c.setFont("Helvetica", 9)
    for i, s in enumerate(["00544585-000393", "ENTERPRISES JAYSM", "14 CITADEL CRES", "BRAMPTON, ON L6P1X9"]):
        c.drawString(36, H - 130 - i * 11, s)
    c.setFont("Helvetica-Bold", 8)
    c.drawString(330, H - 130, "ATTENTION: In addition to this Toll Bill, your account has outstanding toll")
    c.drawString(330, H - 141, "violation(s). Please visit e-zpassny.com/paytoll to view and pay this Toll Bill.")
    c.setFillColor(GREY); c.rect(36, H - 330, 300, 140, fill=1, stroke=0); c.setFillColor(black)
    c.setFont("Helvetica-Bold", 12); c.drawString(44, H - 210, "Summary of Charges - PAST DUE")
    c.setFont("Helvetica", 10)
    for i, (k, v) in enumerate([("Overdue Balance", "$187.65"), ("Late/Other Fees", "$5.00"), ("Credits", "$0.00")]):
        c.drawString(44, H - 232 - i * 15, k); c.drawRightString(320, H - 232 - i * 15, v)
    c.setFont("Helvetica-Bold", 10); c.drawString(44, H - 285, "Total Past Due Amount"); c.drawRightString(320, H - 285, "$192.65")
    c.setFont("Helvetica", 10); c.drawString(44, H - 300, "Must be Received by*"); c.drawRightString(320, H - 300, due)
    c.setFont("Helvetica", 7); c.drawString(44, H - 322, "Use account number 770226795 to view transaction details at e-zpassny.com.")
    c.setFont("Helvetica-Bold", 12); c.drawString(360, H - 210, "PAY TOLL")
    c.setFont("Helvetica", 9)
    for i, s in enumerate(["Online at e-zpassny.com", "By Check (see coupon below)", "Call 1-800-333-8655"]):
        c.drawString(360, H - 230 - i * 14, s)
    c.setDash(3, 3); c.line(36, H - 470, W - 36, H - 470); c.setDash()
    c.setFont("Helvetica-Bold", 9)
    for i, s in enumerate(["ENTERPRISES JAYSM", "14 CITADEL CRES", "BRAMPTON, ON L6P1X9"]):
        c.drawString(36, H - 495 - i * 11, s)
    c.drawRightString(W - 36, H - 495, "TOLL BILL No: 20068839902")
    c.setFont("Helvetica-Bold", 10)
    c.drawString(360, H - 520, "Total Amount Due"); c.drawRightString(W - 40, H - 520, "$192.65")
    c.drawString(360, H - 535, "Must Be Received by"); c.drawRightString(W - 40, H - 535, due)
    c.drawString(360, H - 552, "Amount Enclosed   US$ ____________")
    c.setFont("Helvetica", 9)
    for i, s in enumerate(["Mail payment to:", "Tolls by Mail Payment Processing Center", "PO Box 15183", "Albany, NY 12212-5183"]):
        c.drawString(360, H - 580 - i * 11, s)
    footer(1); c.showPage()

    # ---- pages 2-3: activity table
    cols = [("Lane Txn ID", 36), ("License Plate", 112), ("Agency", 182), ("Entry", 226), ("Exit Facility (Plaza)", 262),
            ("Class", 400), ("Date", 432), ("Time", 482), ("Toll Amount", 520)]

    def table(rows, y, title):
        c.setFillColor(GREY); c.rect(36, y - 14, W - 72, 14, fill=1, stroke=0); c.setFillColor(black)
        c.setFont("Helvetica-Bold", 9); c.drawCentredString(W / 2, y - 10, title); y -= 14
        c.setFont("Helvetica-Bold", 8)
        for t, x in cols:
            c.drawString(x + 2, y - 11, t)
        y -= 16
        c.setFont("Helvetica", 8)
        for r in rows:
            txn = r[0] if r[0] is not None else txn_fill
            vals = [txn, r[1], r[2], r[3], r[4], r[5], sd(r[6]), r[7], f"${r[8]}"]
            for (t, x), v in zip(cols, vals):
                if t == "Toll Amount":
                    c.drawRightString(W - 40, y - 10, v)
                else:
                    c.drawString(x + 2, y - 10, v)
            c.setStrokeColor(GREY); c.line(36, y - 14, W - 36, y - 14); c.setStrokeColor(black)
            y -= 15
        return y

    c.setFont("Helvetica-Bold", 10)
    c.drawRightString(W - 36, H - 40, "ACCOUNT No: 770226795"); c.drawRightString(W - 36, H - 54, "TOLL BILL No: 20068839902")
    c.setFont("Helvetica", 8); c.drawString(36, H - 80, "Plaza Descriptions available at e-zpassny.com/plazas")
    table(ROWS[:13], H - 90, "Toll Activity Detail")
    c.setFont("Helvetica-Bold", 8); c.drawRightString(W - 40, H - 90 - 14 - 16 - 13 * 15 - 12, "(Continued)")
    footer(2); c.showPage()

    c.setFont("Helvetica-Bold", 10)
    c.drawRightString(W - 36, H - 40, "Page 3 of 3"); c.drawRightString(W - 36, H - 54, "TOLL BILL No: 20068839902")
    y = table(ROWS[13:], H - 80, "Toll Activity Detail (Continued)")
    c.setFont("Helvetica-Bold", 9); c.drawString(400, y - 12, "Total Tolls"); c.drawRightString(W - 40, y - 12, f"${total}")
    footer(3); c.save()


if __name__ == "__main__":
    build(f"{OUT}/TOLLS_BY_MAIL_20068839902_DIGITAL.pdf", 0, ILLEGIBLE_ID_FAITHFUL, "original dates")
    build(f"{OUT}/TOLLS_BY_MAIL_SCENARIO01_USD.pdf", 137, ILLEGIBLE_ID_SCENARIO, "Scenario 01, dates +137 days")
    print("ok")
