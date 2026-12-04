"""Run from the repo root: python3 scenario/make_bvd_samples.py

Generate SAMPLE BVD-style fuel invoices for TruckERP Scenario 01 (test data only).

Layout follows the real BVD invoice format (838710 / 972201). All amounts are computed:
Pre Tax = QTY x Billed; Disc Rate = Retail - Billed; Disc AMT = QTY x Disc Rate;
CN: Billed is tax-included, Final = QTY x Billed, Pre Tax = Final / 1.13, HST = Final - Pre Tax. US: no tax.
"""
from decimal import Decimal as D, ROUND_HALF_UP
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor, white, black

W, H = 1368, 1080
BLUE = HexColor("#0047AB"); YEL = HexColor("#F2BE22"); GREY = HexColor("#F2F2F2"); TXT = HexColor("#222222")
q2 = lambda x: D(x).quantize(D("0.01"), ROUND_HALF_UP)
f2 = lambda x: f"{q2(x):,.2f}"
f4 = lambda x: f"{D(x):.4f}"

COLS = [("Auth Code", 34), ("Driver Name", 135), ("Unit #", 240), ("Date", 300), ("Site #", 430), ("Site Name", 490),
        ("Site City", 570), ("Prov/ST", 645), ("Prod", 700), ("QTY", 735), ("Retail", 785), ("Billed", 830),
        ("Pre Tax AMT", 880), ("HST", 965), ("GST", 1000), ("PST", 1030), ("QST", 1060), ("Disc Rate", 1090),
        ("Disc AMT", 1160), ("Final AMT", 1225), ("CUR", 1300)]
X = dict(COLS)


def line_amounts(l, cur):
    qty, retail, billed = D(l["qty"]), D(l["retail"]), D(l["billed"])
    pre = q2(qty * billed) if l["prod"] != "S" else q2(l["amount"])
    rate = (retail - billed) if l["prod"] != "S" else D("0")
    disc = q2(qty * rate)
    if cur == "CN" and l["prod"] != "S":
        # BVD Canada: Billed is tax-included (972201: 719.50 x 2.2390 = 1,610.96 final; pre-tax = final / 1.13)
        final = q2(qty * billed); pre = q2(final / D("1.13")); hst = final - pre
        return dict(qty=qty, pre=pre, rate=rate, disc=disc, hst=hst, final=final)
    return dict(qty=qty, pre=pre, rate=rate, disc=disc, hst=D("0.00"), final=pre)


def line_out(c, y, cells):
    """One text object per printed line, so text extraction reads a row as a line (as the real invoice does)."""
    t = c.beginText()
    for x, value, font, colour in cells:
        t.setFont(font, 7 if font.startswith("Helvetica") else 10); t.setFillColor(colour)
        t.setTextOrigin(x, y); t.textOut(f"{value} ")
    c.drawText(t)


class Doc:
    def __init__(self, path, inv, cur):
        self.c = canvas.Canvas(path, pagesize=(W, H)); self.inv = inv; self.cur = cur
        self.page = 1; self.y = H - 40; self.total = 1
        self.c.setTitle(f"SAMPLE BVD-style invoice {inv['number']} (TruckERP test data)")

    def header(self):
        c, inv = self.c, self.inv
        c.setFillColor(YEL); c.rect(34, H - 92, 470, 36, fill=1, stroke=0)
        c.setFillColor(white); c.setFont("Helvetica-Bold", 8)
        c.drawString(38, H - 66, "Invoice")
        line_out(c, H - 84, [(x, t, "Helvetica-Bold", white) for t, x in
                             [("Number", 38), ("Invoice Date", 115), ("Start Date", 205), ("End Date", 295), ("Due Date", 385)]])
        c.setFillColor(TXT); c.setFont("Helvetica-Bold", 8); c.drawString(38, H - 106, inv["number"])
        c.setFont("Helvetica", 8)
        for (d, t), x in zip(inv["dates"], [115, 205, 295, 385]):
            c.drawString(x, H - 106, d); c.drawString(x, H - 117, t)
        c.setFont("Helvetica-Bold", 8)
        for i, s in enumerate(inv["client"]):
            c.drawString(700, H - 62 - i * 11, s)
        c.setFont("Helvetica-Bold", 14); c.setFillColor(BLUE)
        c.drawString(1180, H - 80, "FUEL CARD INVOICE"); c.setFillColor(TXT)
        c.setFont("Helvetica", 22); c.setFillColor(BLUE); c.drawString(34, H - 160, "Fuel Card Transactions")
        self.y = H - 185

    def footer(self):
        c = self.c; c.setFillColor(black); c.setFont("Times-Roman", 10)
        c.drawString(34, 18, f"Page {self.page} of {self.total} Pages")
        c.setFont("Helvetica", 7); c.setFillColor(HexColor("#888888"))
        c.drawRightString(W - 34, 18, "TEST SAMPLE for TruckERP - not issued by BVD Petroleum")

    def need(self, h):
        if self.y - h < 50:
            self.footer(); self.c.showPage(); self.page += 1; self.y = H - 40

    def col_header(self):
        c = self.c; c.setFillColor(BLUE); c.rect(34, self.y - 14, W - 68, 14, fill=1, stroke=0)
        c.setFillColor(white); c.setFont("Helvetica-Bold", 7)
        line_out(c, self.y - 10, [(x + 2, t, "Helvetica-Bold", white) for t, x in COLS])
        self.y -= 14

    def row(self, vals, shade=False, bold_box=None):
        c = self.c
        if shade:
            c.setFillColor(GREY); c.rect(34, self.y - 14, W - 68, 14, fill=1, stroke=0)
        if bold_box:
            c.setFillColor(BLUE); c.rect(X["Site Name"], self.y - 14, X["QTY"] - X["Site Name"], 14, fill=1, stroke=0)
        cells = []
        for k, v in sorted(vals.items(), key=lambda kv: X[kv[0]]):
            if v is None or v == "":
                continue
            in_box = bold_box and k in ("Site Name", "Prov/ST")
            font = "Helvetica-Bold" if (in_box or k == "Site Name" and v == "SUBTOTAL") else "Helvetica"
            cells.append((X[k] + 2, v, font, white if in_box else TXT))
        line_out(c, self.y - 10, cells)
        self.y -= 14

    def card(self, card_no, lines):
        cur = self.cur
        self.need(60 + 14 * (len(lines) * 2 + 6))
        c = self.c
        c.setFillColor(BLUE); c.rect(34, self.y - 16, 290, 16, fill=1, stroke=0)
        c.setFillColor(white); c.setFont("Helvetica", 10)
        t = c.beginText(38, self.y - 12); t.textOut(f"Transactions for card {card_no}"); c.drawText(t)
        self.y -= 18; self.col_header()
        sums = {}
        for grp in lines:  # one purchase = list of product lines sharing an auth code
            gq = gp = gh = gd = gf = D(0)
            for l in grp:
                a = line_amounts(l, cur)
                s = sums.setdefault(l["prod"], dict(qty=D(0), pre=D(0), hst=D(0), disc=D(0), final=D(0)))
                for k in s:
                    s[k] += a[k]
                gq += a["qty"]; gp += a["pre"]; gh += a["hst"]; gd += a["disc"]; gf += a["final"]
                self.row({"Auth Code": f"{l['auth']}-{l['prod']}", "Driver Name": l["driver"], "Unit #": l["unit"],
                          "Date": l["dt"], "Site #": l["site_no"], "Site Name": l["site"], "Site City": l["city"],
                          "Prov/ST": l["prov"], "Prod": l["prod"], "QTY": f2(a["qty"]) if l["prod"] != "S" else "0.00",
                          "Retail": f4(l["retail"]), "Billed": f4(l["billed"]), "Pre Tax AMT": f2(a["pre"]),
                          "HST": f2(a["hst"]), "GST": "0.00", "PST": "0.00", "QST": "0.00",
                          "Disc Rate": f4(a["rate"]), "Disc AMT": f2(a["disc"]), "Final AMT": f2(a["final"]),
                          "CUR": cur})
            self.row({"Site Name": "SUBTOTAL", "QTY": f2(gq), "Pre Tax AMT": f2(gp), "HST": f2(gh), "GST": "0.00",
                      "PST": "0.00", "QST": "0.00", "Disc AMT": f2(gd), "Final AMT": f2(gf)}, shade=True)
        z = dict(qty=D(0), pre=D(0), hst=D(0), disc=D(0), final=D(0))
        ta, tf, df = sums.get("TA", z), sums.get("TF", z), sums.get("DF", z)
        sc = sums.get("S", z)
        rate = lambda s: f2(s["disc"] / s["qty"]) if s["qty"] else "0.00"
        fuel = {k: ta[k] + tf[k] for k in z}

        def sumrow(label, prodlabel, s, shade):
            self.row({"Site Name": label, "Prov/ST": prodlabel, "QTY": f2(s["qty"]), "Pre Tax AMT": f2(s["pre"]),
                      "HST": f2(s["hst"]), "GST": "0.00", "PST": "0.00", "QST": "0.00", "Disc Rate": rate(s),
                      "Disc AMT": f2(s["disc"]), "Final AMT": f2(s["final"]), "CUR": cur if label != card_no else None},
                     shade=shade, bold_box=True)
        sumrow("SUBTOTAL", "TA", ta, True)
        sumrow("Card #", "TF", tf, False)
        sumrow(card_no, "Fuel Total", fuel, True)
        sumrow("", "DF", df, False)
        if sc["pre"]:
            self.row({"Site Name": "", "Prov/ST": "S", "QTY": f2(sc["pre"]), "Pre Tax AMT": f2(sc["pre"]),
                      "Final AMT": f2(sc["final"]), "CUR": cur}, shade=True, bold_box=True)
        tot = {k: fuel[k] + df[k] + sc[k] for k in z}
        self.row({"Site Name": "", "Prov/ST": "Sub Total", "Pre Tax AMT": f2(tot["pre"]), "HST": f2(tot["hst"]),
                  "GST": "0.00", "PST": "0.00", "QST": "0.00", "Disc AMT": f2(tot["disc"]),
                  "Final AMT": f2(tot["final"]), "CUR": cur}, shade=False, bold_box=True)
        self.y -= 24
        return sums

    def grand(self, all_sums):
        self.footer(); self.c.showPage(); self.page += 1; self.y = H - 40
        c, cur = self.c, self.cur
        c.setFont("Helvetica", 22); c.setFillColor(BLUE); c.drawString(34, self.y - 20, "Grand Totals"); self.y -= 34
        gx = [("PRODUCT", 34), ("QTY", 196), ("PRE TAX AMT", 310), ("HST", 470), ("GST", 540), ("PST", 600),
              ("QST", 660), ("DISC RATE", 740), ("DISC AMT", 890), ("FINAL AMOUNT", 1030), ("CUR", 1230)]
        c.setFillColor(BLUE); c.rect(34, self.y - 14, W - 68, 14, fill=1, stroke=0)
        c.setFillColor(white); c.setFont("Helvetica-Bold", 7)
        line_out(c, self.y - 10, [(x + 2, t, "Helvetica-Bold", white) for t, x in gx])
        self.y -= 14
        z = dict(qty=D(0), pre=D(0), hst=D(0), disc=D(0), final=D(0))
        tot = dict(z)
        for i, p in enumerate(["TA", "TF", "DF", "S", "Manual", "Express"]):
            s = {k: sum((cs.get(p, z)[k] for cs in all_sums), D(0)) for k in z}
            c.setFillColor(BLUE); c.rect(34, self.y - 14, 162, 14, fill=1, stroke=0)
            c.setFillColor(GREY if i % 2 == 0 else white); c.rect(196, self.y - 14, W - 230, 14, fill=1, stroke=0)
            if p in ("TA", "TF", "DF"):
                vals = [f2(s["qty"]), f2(s["pre"]), f2(s["hst"]), "0.00", "0.00", "0.00",
                        f2(s["disc"] / s["qty"]) if s["qty"] else "0.00", f2(s["disc"]), f2(s["final"]), cur]
                for k in z:
                    tot[k] += s[k] if k != "final" else 0
            else:
                vals = [None] * 8 + [f2(s["final"]), cur]
            tot["final"] += s["final"]
            line_out(c, self.y - 10, [(36, p, "Helvetica", white)] + [
                (x + 2, v, "Helvetica", TXT) for (_, x), v in zip(gx[1:], vals) if v is not None])
            self.y -= 14
        c.setFont("Helvetica-Bold", 7)
        vals = [f2(tot["qty"]), f2(tot["pre"]), f2(tot["hst"]), "0.00", "0.00", "0.00",
                f2(tot["disc"] / tot["qty"]) if tot["qty"] else "0.00", f2(tot["disc"]), f2(tot["final"]), cur]
        c.setFillColor(GREY); c.rect(34, self.y - 14, W - 68, 14, fill=1, stroke=0); c.setFillColor(TXT)
        line_out(c, self.y - 10, [(36, "Grand Total", "Helvetica-Bold", TXT)] + [
            (x + 2, v, "Helvetica-Bold", TXT) for (_, x), v in zip(gx[1:], vals)])
        self.y -= 50
        c.setFont("Helvetica-Bold", 7); c.drawString(34, self.y, "HST# 000000000RT0001"); c.drawString(34, self.y - 10, "QST# 0000000000TQ0001")
        c.setFont("Helvetica", 18); c.setFillColor(BLUE); c.drawString(880, self.y - 30, "Legend")
        ly = self.y - 40
        for i, (code, name) in enumerate([("Code", "Product Name"), ("TF", "Trailer"), ("TA", "Tractor"), ("DF", "DEF"),
                                          ("S", "Scale"), ("C", "Cash"), ("AD", "Additive"), ("O", "Oil"), ("L", "Lubricant")]):
            c.setFillColor(BLUE); c.rect(880, ly - 14, 118, 14, fill=1, stroke=0)
            c.setFillColor(GREY if i % 2 else white); c.rect(998, ly - 14, 336, 14, fill=1, stroke=0)
            font = "Helvetica-Bold" if i == 0 else "Helvetica"
            line_out(c, ly - 10, [(882, code, font, white), (1000, name, font, TXT)]); ly -= 14
        return tot

    def finish(self, path):
        self.footer(); self.c.save()
        # fill total page count
        from pypdf import PdfReader
        n = len(PdfReader(path).pages)
        data = open(path, "rb").read()
        return n


def build(path, inv, cur, cards, total=None):
    from pypdf import PdfReader
    if total is None:
        build(path, inv, cur, cards, total=1)
        total = len(PdfReader(path).pages)
    d = Doc(path, inv, cur); d.total = total; d.header()
    all_sums = [d.card(no, lines) for no, lines in cards]
    tot = d.grand(all_sums)
    d.footer(); d.c.save()
    return tot


CLIENT = ["Client info", "DEMO TRUCKING INC.", "Address:2450 MATHESON BLVD E, MISSISSAUGA,", "ON, Canada, L4W 4Y8",
          "Phone: (905) 555-0142", "Email:"]
PERIOD = [("2026-12-09", "00:00:00"), ("2026-12-02", "00:00:00"), ("2026-12-08", "23:59:59"), ("2026-12-10", "23:59:59")]


def P(auth, prod, driver, unit, dt, site_no, site, city, prov, qty, retail, billed, amount=None):
    return dict(auth=auth, prod=prod, driver=driver, unit=unit, dt=dt, site_no=site_no, site=site, city=city, prov=prov,
                qty=qty, retail=retail, billed=billed, amount=amount)


US_CARDS = [("4237201", [
    [P("A412088315", "TA", "BLAIR", "201", "2026-12-04 07:48:12", "12198", "LOVES #820", "Waterloo", "NY", "158.40", "4.1490", "3.4990"),
     P("A412088315", "DF", "BLAIR", "201", "2026-12-04 07:48:12", "12198", "LOVES #820", "Waterloo", "NY", "6.20", "4.7890", "4.7890")],
    [P("A412091422", "S", "BLAIR", "201", "2026-12-04 08:02:37", "12198", "LOVES #820", "Waterloo", "NY", "0.00", "0.0000", "0.0000", amount="14.75")],
    [P("A413376041", "TA", "BLAIR", "201", "2026-12-06 15:21:09", "12198", "LOVES #820", "Waterloo", "NY", "121.35", "4.0990", "3.4561")],
])]

CN_CARDS = [("4237101", [
    [P("A204811730", "TA", "ALEX", "101", "2026-12-03 06:15:44", "54228", "BOWMANVILLE", "BOWMANVILLE", "ON", "182.50", "2.1990", "2.1990")],
    [P("A205390218", "TA", "ALEX", "101", "2026-12-07 05:40:10", "58073", "BVD NIAGARA", "Niagara", "ON", "210.30", "2.2490", "2.2490")],
])]

if __name__ == "__main__":
    t1 = build("scenario/samples/BVD_SAMPLE_990101_USD.pdf", dict(number="990101", dates=PERIOD, client=CLIENT), "US", US_CARDS)
    t2 = build("scenario/samples/BVD_SAMPLE_990102_CAD.pdf", dict(number="990102", dates=PERIOD, client=CLIENT), "CN", CN_CARDS)
    print("US grand total", t1["final"], "CN grand total", t2["final"])
