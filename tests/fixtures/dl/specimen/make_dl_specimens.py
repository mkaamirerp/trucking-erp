"""SPECIMEN driver's licence test cards (front + back with AAMVA PDF417). Not real documents."""
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import pdf417gen

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
W, H = 1012, 638  # 85.6 x 54 mm at ~300 dpi
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONTB = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def f(size, bold=False):
    try:
        return ImageFont.truetype(FONTB if bold else FONT, size)
    except OSError:
        return ImageFont.load_default(size=size)


PEOPLE = [
    dict(key="alex_citydriver", last="CITYDRIVER", first="ALEX", middle="", number="C1234-56789-80512",
         dob="19880512", iss="20220512", exp="20270512", sex="1", hgt="178 cm",
         street="45 SAMPLE AVE", city="MISSISSAUGA", prov="ON", postal="L5B1A1", cls="AZ"),
    dict(key="blair_owneroperator", last="OWNEROPERATOR", first="BLAIR", middle="", number="O8765-43210-75820",
         dob="19750820", iss="20210820", exp="20260820", sex="2", hgt="168 cm",
         street="12 TEST CRES", city="BRAMPTON", prov="ON", postal="L6T2B2", cls="AZ"),
]


def aamva(p):
    els = [
        ("DCA", p["cls"]), ("DCB", "NONE"), ("DCD", "NONE"),
        ("DBA", p["exp"]), ("DCS", p["last"]), ("DAC", p["first"]),
        ("DBD", p["iss"]), ("DBB", p["dob"]), ("DBC", p["sex"]), ("DAU", p["hgt"]),
        ("DAG", p["street"]), ("DAI", p["city"]), ("DAJ", p["prov"]), ("DAK", p["postal"]),
        ("DAQ", p["number"]), ("DCF", "SPECIMEN" + p["dob"][2:]), ("DCG", "CAN"),
        ("DDE", "N"), ("DDF", "N"), ("DDG", "N"), ("DCK", "SPECIMENTEST01"),
    ]
    sub = "DL" + "\n".join(c + v for c, v in els) + "\r"
    header_len = 21 + 10  # compliance+ANSI+IIN+ver+jver+entries (21) + one subfile designator (10)
    designator = f"DL{header_len:04d}{len(sub):04d}"
    return "@\n\x1e\rANSI 636012" + "08" + "01" + "01" + designator + sub


def fmt(d):
    return f"{d[0:4]}/{d[4:6]}/{d[6:8]}"


def ribbon(card):
    d = ImageDraw.Draw(card)
    # corner ribbon, top-right, away from all data fields and the barcode
    d.rectangle([W - 400, 0, W, 46], fill=(178, 34, 34))
    d.text((W - 385, 9), "SPECIMEN · NOT A LICENCE", font=f(22, True), fill=(255, 255, 255))


def front(p):
    card = Image.new("RGB", (W, H), (232, 238, 244))
    d = ImageDraw.Draw(card)
    d.rectangle([0, 0, W, 90], fill=(38, 62, 102))
    d.text((28, 18), "DRIVER'S LICENCE · TEST CARD", font=f(30, True), fill=(255, 255, 255))
    d.text((28, 56), "Generated for TruckERP parser testing", font=f(18), fill=(205, 215, 230))
    ribbon(card)
    # photo box with silhouette
    d.rectangle([34, 120, 284, 440], fill=(205, 212, 222), outline=(120, 130, 145), width=2)
    d.ellipse([109, 160, 209, 270], fill=(150, 160, 175))
    d.pieslice([74, 270, 244, 470], 180, 360, fill=(150, 160, 175))
    d.text((92, 448), "SPECIMEN", font=f(24, True), fill=(178, 34, 34))
    x = 318
    rows = [
        ("4d NUMBER", p["number"]),
        ("1,2 NAME", f"{p['last']},"),
        ("", p["first"] + (" " + p["middle"] if p["middle"] else "")),
        ("8 ADDRESS", p["street"]),
        ("", f"{p['city']}, {p['prov']} {p['postal'][:3]} {p['postal'][3:]}"),
    ]
    y = 116
    for lab, val in rows:
        if lab:
            d.text((x, y), lab, font=f(17), fill=(85, 95, 110))
            y += 22
        d.text((x, y), val, font=f(30, True), fill=(15, 20, 30))
        y += 42
    y += 6
    cols = [("4a ISS", fmt(p["iss"])), ("4b EXP", fmt(p["exp"])), ("3 DOB", fmt(p["dob"]))]
    for i, (lab, val) in enumerate(cols):
        cx = x + i * 225
        d.text((cx, y), lab, font=f(17), fill=(85, 95, 110))
        d.text((cx, y + 22), val, font=f(26, True), fill=(15, 20, 30))
    y += 70
    cols = [("9 CLASS", p["cls"]), ("15 SEX", "M" if p["sex"] == "1" else "F"), ("16 HGT", p["hgt"])]
    for i, (lab, val) in enumerate(cols):
        cx = x + i * 225
        d.text((cx, y), lab, font=f(17), fill=(85, 95, 110))
        d.text((cx, y + 22), val, font=f(26, True), fill=(15, 20, 30))
    d.text((34, H - 44), "Test card only. Not issued by any government. Not valid identification.", font=f(18), fill=(120, 40, 40))
    d.rectangle([0, 0, W - 1, H - 1], outline=(38, 62, 102), width=6)
    return card


def back(p):
    card = Image.new("RGB", (W, H), (240, 243, 247))
    d = ImageDraw.Draw(card)
    ribbon(card)
    d.text((34, 14), "TEST CARD · REVERSE", font=f(22, True), fill=(38, 62, 102))
    codes = pdf417gen.encode(aamva(p), columns=13, security_level=5)
    bc = pdf417gen.render_image(codes, scale=3, ratio=3, padding=12, fg_color="#000000", bg_color="#FFFFFF")
    maxw = W - 80
    if bc.width > maxw:
        bc = bc.resize((maxw, int(bc.height * maxw / bc.width)), Image.NEAREST)
    card.paste(bc, ((W - bc.width) // 2, 70))
    d.text((34, H - 44), "Test card only. Not issued by any government. Not valid identification.", font=f(18), fill=(120, 40, 40))
    d.rectangle([0, 0, W - 1, H - 1], outline=(38, 62, 102), width=6)
    return card


def on_table(card, angle):
    page = Image.new("RGB", (1600, 1200), (58, 54, 50))
    c = card.rotate(angle, expand=True, resample=Image.BICUBIC, fillcolor=(58, 54, 50))
    page.paste(c, ((1600 - c.width) // 2, (1200 - c.height) // 2))
    return page


OUT.mkdir(parents=True, exist_ok=True)
for p in PEOPLE:
    fr, bk = front(p), back(p)
    fr.save(OUT / f"{p['key']}_front.png")
    bk.save(OUT / f"{p['key']}_back.png")
    on_table(fr, 2).save(OUT / f"{p['key']}_front_photo.jpg", quality=92)
    on_table(bk, -2).save(OUT / f"{p['key']}_back_photo.jpg", quality=92)
    print("made", p["key"])
