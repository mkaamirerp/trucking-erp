# BVD fuel invoice samples (Scenario 01, test data only)

Made 2026-12-04 by Claude at the owner's request, in the layout of real BVD invoices 838710 (USD) and 972201 (CAD).
Not issued by BVD; client, card numbers, auth codes and HST/QST numbers are fake. Regenerate: `python3 scenario/make_bvd_samples.py`.

| File | Card | Driver / unit | Lines | Total |
|---|---|---|---|---|
| `BVD_SAMPLE_990101_USD.pdf` | 4237201 | BLAIR / 201 | 2026-12-04 TA 158.40 gal + DF 6.20 + scale 14.75 (LOVES #820 Waterloo NY); 2026-12-06 TA 121.35 | USD 1,018.08 |
| `BVD_SAMPLE_990102_CAD.pdf` | 4237101 | ALEX / 101 | 2026-12-03 TA 182.50 L (Bowmanville ON); 2026-12-07 TA 210.30 L (BVD Niagara ON) | CAD 874.28 |

Rules copied from the real invoices:
- US: Pre Tax = QTY x Billed; Disc Rate = Retail - Billed; Disc AMT = QTY x Disc Rate; no tax.
- CAD (CUR `CN`): **Billed is tax-included**. Final = QTY x Billed; Pre Tax = Final / 1.13; HST = Final - Pre Tax (972201: 719.50 x 2.2390 = 1,610.96 final).
- One currency per invoice (both real samples). Whether BVD ever mixes USD and CAD on one invoice is unconfirmed.

Notes for the run:
- These are different fills from the earlier manual samples (TEST-201 USD 600, TEST-101 CAD 200); void or keep those on purpose.
- Unit numbers are plain (201, 101) and driver names first-name only, as on real invoices; matching must go by card/unit.
- Client is "DEMO TRUCKING INC."; change `CLIENT` in the script if the Demo company's legal name differs.
