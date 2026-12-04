# Scenario 01: currency reaches Payroll in its own currency (owner, 2026-12-04)

Verbatim:

TASK (foundation/scenario-01): currency must reach Payroll correct — USD as USD, CAD as CAD.
Read first: CLAUDE.md, docs/owner_instructions/INDEX.md, docs/load_trip/FOUNDATION_SCENARIO_01.md, docs/fuel/MASTER.md,
docs/tolls/MASTER.md. Save this instruction verbatim in docs/owner_instructions/ with an INDEX row BEFORE starting.
No assumptions: stop and ask if anything differs.

OWNER RULE (2026-12-04): we are working the Dispatch flow, not Payroll. Every amount must reach Payroll correct and in
its own currency. No conversion, no netting USD against CAD, no exchange rates — those are Payroll work, later.
Same standing rules as the scenario: fill every field with realistic (fake, valid-format) values; read each value back
wherever the chain uses it.

1. BVD with both currencies (app/services/fuel_bvd_source_reconciliation.py ~395: CURRENCY_MULTIPLE_WITHOUT_SPLIT)
   A BVD file holding USD and CAD lines is refused as a whole today. Change it so the reconciliation runs PER CURRENCY
   (each currency's lines checked against that currency's totals in the file), and each transaction keeps its own
   currency. If the BVD file layout does not show which total belongs to which currency, stop and report with the
   file evidence — do not guess.
   Also fuel_bvd_stage.py ~413: the canonical sum vs Grand Total must compare per currency.
   Sample: if no real mixed-currency BVD file is available, ask the owner for one; if he has none, build one from the
   real BVD layout with realistic values, clearly named as a sample.

2. Manual toll currency
   Manual toll entry stores no currency (finding #14). Add a required currency (CAD / USD) on the manual toll form and
   API; store it on the toll transaction. Check manual fuel entry stores currency too; if not, same fix.

3. Totals that add currencies together
   fuel_classification_workflow.py ~78 (group totals), toll_process.py ~107 (processed_total), and any other screen or
   check that sums fuel or toll amounts: return and show totals PER CURRENCY (e.g. "USD 600.00 · CAD 200.00"), never
   one mixed number. grep fuel/toll services, routers and web for other sums and list what you changed.

4. REPORT ONLY (owner decides later): the owner-operator fixed discount (fuel_oo_pricing.py ~340-353,
   fixed_discount_per_unit) has no currency and no unit, so the same number is applied to a CAD litre and a USD gallon.
   Describe exactly what happens today with one CAD and one USD example. Do not change it.

PROOF (chain, on Demo through the screens, as the scenario does)
- Process one mixed-currency BVD sample: each line lands with its currency; checks pass per currency.
- Enter one USD and one CAD manual toll and fuel: currencies stored and shown.
- The draft pay run shows the fuel and toll lines in their own currencies, unconverted.
- Basic tests for the changed services (throwaway database where rows are written).

DONE
Update FOUNDATION_SCENARIO_01.md (findings table + what changed). Commit and push to foundation/scenario-01 (authorized);
deploy to Demo under the standing approval with a rollback image; report the hash. One short report, then stop.
