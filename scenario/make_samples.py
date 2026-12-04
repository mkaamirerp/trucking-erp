#!/usr/bin/env python3
"""Write the TEST sample documents (text-layer PDFs) into scenario/samples/. Standard library only."""
import pathlib

OUT = pathlib.Path(__file__).resolve().parent / "samples"


def pdf(path, pages, size=9):
    """Minimal PDF: each page is a list of text lines in Courier, so columns stay aligned."""
    objs = [b"<< /Type /Catalog /Pages 2 0 R >>", b"", b"<< /Type /Font /Subtype /Type1 /BaseFont /Courier >>"]
    kids = []
    for lines in pages:
        esc = [l.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)") for l in lines]
        body = f"BT /F1 {size} Tf 40 750 Td {size + 4} TL " + " ".join(f"({l}) Tj T*" for l in esc) + " ET"
        stream = body.encode("latin-1")
        n = len(objs) + 1
        objs.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 3 0 R >> >> /Contents {n + 1} 0 R >>".encode())
        objs.append(b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream")
        kids.append(f"{n} 0 R")
    objs[1] = f"<< /Type /Pages /Kids [{' '.join(kids)}] /Count {len(kids)} >>".encode()
    out, offsets = bytearray(b"%PDF-1.4\n"), []
    for i, o in enumerate(objs, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % i + o + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1) + b"".join(b"%010d 00000 n \n" % o for o in offsets)
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, xref)
    path.write_bytes(bytes(out))


def rate_con(number, rate, pickup, delivery, commodity, weight):
    def stop(kind, s):
        return [f"{kind}", f"  {s[0]}", f"  {s[1]}", f"  {s[2]}", f"  Date: {s[3]}    Time: {s[4]}", f"  Reference #: {s[5]}", ""]
    return [[
        "*** SAMPLE - TEST DOCUMENT - NOT A REAL BOOKING ***", "",
        "RATE CONFIRMATION", "TEST Sample Freight Brokerage Inc.", "100 Example Street, Toronto, ON M5V 2T6",
        "Phone: 416-555-0140    Email: dispatch@example.com", "Contact: TEST Broker Contact", "",
        f"Load / Order Number: {number}", "Date issued: 2026-12-04", "Carrier: Demo carrier", "",
        f"Equipment: 53 ft Dry Van    Commodity: {commodity}    Weight: {weight} lbs    Pallets: 22", "",
        *stop("PICKUP", pickup), *stop("DELIVERY", delivery),
        f"Total Carrier Rate: USD {rate}", "Payment terms: 30 days from receipt of signed POD", "",
        "*** SAMPLE - TEST DOCUMENT - NOT A REAL BOOKING ***",
    ]]


def main():
    OUT.mkdir(exist_ok=True)
    pdf(OUT / "RC_TEST_Toronto_Boston.pdf", rate_con(
        "TEST-RC-1001", "3,200.00",
        ("TEST Toronto Shipper", "200 Sample Road", "Toronto, ON M9W 5R1, Canada", "2026-12-07", "09:00", "PU-1001"),
        ("TEST Boston Receiver", "300 Example Avenue", "Boston, MA 02210, USA", "2026-12-08", "10:00", "DEL-1001"),
        "Packaged goods", "38000"))
    pdf(OUT / "RC_TEST_Albany_Markham.pdf", rate_con(
        "TEST-RC-1002", "2,400.00",
        ("TEST Albany Shipper", "400 Specimen Drive", "Albany, NY 12205, USA", "2026-12-09", "08:00", "PU-1002"),
        ("TEST Markham Receiver", "500 Fixture Parkway", "Markham, ON L3R 9Z7, Canada", "2026-12-10", "09:00", "DEL-1002"),
        "Paper rolls", "40000"))
    for n, load, place, day in (("1001", "Dec-26-0004", "TEST Boston Receiver, Boston, MA", "2026-12-04"),
                                ("1002", "Dec-26-0005", "TEST Markham Receiver, Markham, ON", "2026-12-04")):
        pdf(OUT / f"POD_TEST_RC_{n}.pdf", [[
            "*** SAMPLE - TEST DOCUMENT - NOT A REAL DELIVERY ***", "", "PROOF OF DELIVERY", "",
            f"Load: {load}    Broker reference: TEST-RC-{n}", f"Received at: {place}", f"Date: {day}",
            "Pallets received: 22    Exceptions: none", "", "Receiver signature: TEST RECEIVER (sample)", "",
            "*** SAMPLE - TEST DOCUMENT - NOT A REAL DELIVERY ***",
        ]])
    print(sorted(p.name for p in OUT.iterdir()))


if __name__ == "__main__":
    main()
