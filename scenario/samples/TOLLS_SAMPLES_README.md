# NY Tolls by Mail samples (Scenario 01, test data)

Source: the owner's own scanned bill (CamScanner, 2026-11-30): NY **Tolls by Mail, Business Toll Bill 20068839902**, account 770226795,
ENTERPRISES JAYSM, plate **ON PB48591**, 27 Thruway (NYSTA) tolls + $2.00 admin surcharge = **$187.65**, plus $5.00 late fee = $192.65.
Transcribed 2026-12-05 by Claude into text PDFs (the scan is an image, the app cannot read it). No logos, barcodes or QR codes;
each page footer says it is a transcription for TruckERP testing. Regenerate: `python3 scenario/make_toll_samples.py`.

| File | Dates | Use |
|---|---|---|
| `TOLLS_BY_MAIL_20068839902_DIGITAL.pdf` | original (2026-07-20..07-30) | faithful copy, parser tests |
| `TOLLS_BY_MAIL_SCENARIO01_USD.pdf` | every date +137 days (trips 2026-12-04..12-08, bill 12/14/26, due 03/12/27) | Scenario 01: tolls reach Blair's statement by plate |

- **Currency: USD.** Evidence on the bill: coupon "Amount Enclosed US$" (NY toll agency).
- **Route:** Grand Island N -> Thruway exits 50 ... 24 -> 23 -> B3 (Berkshire, toward Massachusetts) on 7/20-21, and back B3 -> 23 ... 45 -> Grand Island S on 7/22-24 — the same shape as Scenario 01 Toronto -> Boston -> Albany -> Toronto.
- **One Lane Txn ID is partly hidden on the scan** (7/21 03:03, 23 -> B3, $18.34): the faithful copy prints `34129?????90`; the scenario copy uses an invented `34129028390`.
- Class 5H = 5 axles (tractor + trailer); the last toll is class 4L.
- For the scenario, the owner-operator's truck (unit 201, Blair) must carry plate **ON PB48591** so tolls match by plate.
