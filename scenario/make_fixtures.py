"""Synthetic SPECIMEN images for Scenario 01. Not real documents."""
import io
from PIL import Image, ImageDraw, ImageFont


def licence(side: str, name: str, number: str) -> bytes:
    page = Image.new("RGB", (1600, 1200), (40, 40, 40))
    card = Image.new("RGB", (1200, 756), (235, 240, 245))
    d = ImageDraw.Draw(card)
    f = ImageFont.load_default(size=44)
    lines = ["SPECIMEN - TEST ONLY - NOT A LICENCE", f"DRIVER'S LICENCE ({side})", name, number, "DOB 1990-05-05", "EXP 2029-12-31", "CLASS A  ONTARIO"]
    for i, t in enumerate(lines):
        d.text((60, 50 + i * 90), t, fill=(10, 10, 10), font=f)
    d.rectangle([0, 0, 1199, 755], outline=(0, 0, 120), width=8)
    page.paste(card, (200, 222))
    buf = io.BytesIO()
    page.save(buf, "JPEG", quality=92)
    return buf.getvalue()


def specimen(title: str, lines: list[str], fmt: str = "PDF") -> bytes:
    """A plain one-page SPECIMEN document with real text drawn on it."""
    page = Image.new("RGB", (1240, 1754), (255, 255, 255))
    d = ImageDraw.Draw(page)
    d.text((80, 60), "SPECIMEN - TEST ONLY", fill=(180, 0, 0), font=ImageFont.load_default(size=40))
    d.text((80, 130), title, fill=(0, 0, 0), font=ImageFont.load_default(size=44))
    for i, line in enumerate(lines):
        d.text((80, 230 + i * 48), line, fill=(0, 0, 0), font=ImageFont.load_default(size=30))
    buf = io.BytesIO()
    page.save(buf, fmt, resolution=150)
    return buf.getvalue()
