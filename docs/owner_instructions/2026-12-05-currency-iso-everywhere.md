# Currency is ISO everywhere: items 1-4, proof, release (owner, 2026-12-05)

Completes 2026-12-05-fuel-parser-currency-contracts.md (item 5). Pasted instruction, verbatim:

````
Items 1-4 (you only got 5). "Same standard" = OWNER RULE 2026-12-04: every stored, returned and displayed currency is
ISO: CAD or USD. A provider's own code (BVD "CN"/"US", anything in a file) is kept ONLY as currency_raw, never shown.

1. Every importer and entry path uses the one profile mapping: BVD, Nationwide, toll imports (incl. the PDF toll import
   that stores no currency today — take it from the file if shown; if the file shows none, stop and report with
   evidence), manual fuel, manual toll. Unknown raw -> currency NULL + review, never guessed. List every path.
2. Stored data: new tenant revision on the branch head: UPDATE currency columns CN->CAD, US->USD (raw untouched);
   backfill empty currency and BVD quantity unit on already-processed rows FROM their stored raw values via the profile
   (no guessing; rows with no usable raw stay NULL + review); add CHECK (currency IN ('CAD','USD') OR NULL) on each
   currency column. Downgrade drops the checks. Report row counts changed.
3. API and screens show only the ISO column; manual forms offer only CAD / USD. Remove the web copies that map CN->CAD
   or litres themselves and the Nationwide hard-coded units — everything reads the profile. List what you changed.
4. Payroll draft labels CAD / USD; totals per currency as now.
Also: bump the provider profile version/date; note in the 838710 evidence that 3.5490 is Retail and 3.0725 Billed
(gallons either way).

PROOF on Demo through the screens: upload both BVD samples; Fuel list, mini payroll and pay run show CAD / USD with
correct units; raw CN/US still in source evidence. Tests: mapping (incl. unknown -> NULL + review), migration
(--throwaway up/down). Web build passes.

Then: yes — commit and push (code to foundation/scenario-01, instruction files to main) and deploy to Demo with a
rollback image. One short report, then stop.
````
