# Bestpass toll CSV samples (anonymized real data)

Source: the owner's real Bestpass account exports, emailed by Bestpass support in July 2025 (owner approved storing an
anonymized copy, 2026-12-05). Same layout, columns, dates, amounts, agencies, plazas, classes and transaction IDs as the
originals. Only identifying values were replaced, consistently across files:

| Field | Replacement |
|---|---|
| Account number / name | 90472, `DEMO TRUCKING INC.` |
| Posting Account | 91886, 2900447, 2000990602793 |
| Cost Center (person names) | Blair, Alex, Casey; `Unassigned` kept |
| Units | messy formats kept: `A201`, `201`, `101`, `I101`, `102`, `B102` |
| Tags / Device Number | `B6099000201`, `B6099000102`, `B6099000202`, `PD61530-ON` |
| Plates (all ON) | `PB48591` (truck 201), `PC27410` and temp `TEMPPC27410` (truck 101), `PD61530` |

| File | Rows | Layout |
|---|---|---|
| `BESTPASS_portal_toll_activity_download_SAMPLE.csv` | 470 | portal "Toll Activity Download", 31 columns (Post Date, Tag No, License Plate + State, Unit, Cost Center, entry/exit plaza, Toll Class, Miles, Amount, Discounted Amount, Fee Amount, Agency, Service, PrePaid, Discounted, Type, Transaction Id, Credit Status, AccountNumber, AccountName) |
| `BESTPASS_support_account_export_SAMPLE.csv` | 793 | support export, 26 columns, quoted, `$` amounts, credits as `($3.84)` |
| `BESTPASS_support_plate_tolls_SAMPLE.csv` | 58 | same 26-column layout, plate-read tolls (Description `Plate Toll`, Device Number `<plate>-ON`) |

What the real data shows (design input for a Bestpass reader):
- Every line has tag AND plate AND unit AND cost center; one tag moved between two trucks and one truck ran on a TEMP plate
  -> match by DATED tag/plate assignment, never "tag = truck forever".
- Two dates: Post Date (billed) vs Exit Date (travelled). Trips/payroll use the exit date.
- Reversals: 65 negative lines in the portal file; `($x.xx)` credits in the support files. They cancel charges.
- Agencies: NYSTA, MassPike, PTC, ILTOLL, OTC, NFBC (Lewiston-Queenston bridge, $34.00), MdTA, MeTA, ITRCC — all US.
  No currency column. **Owner-confirmed 2026-12-05: Bestpass is always USD.** Bestpass does **not** cover 407 ETR (separate CAD account, separate reader).
- Discount is applied by Bestpass at month end (support email), so Discounted Amount can differ from Amount.
- Dates are 2025 (Apr–Jul); for Scenario 01 they would need shifting like the Tolls by Mail sample.
