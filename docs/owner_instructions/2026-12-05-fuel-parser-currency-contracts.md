# Fuel parser rules: currency in the JSON contracts (owner, 2026-12-05)

Pasted instruction, verbatim (only item 5 was received; items 1-4 are not in the repo):

```
5. Parser rules (JSON contracts) — same standard:
   - app/contracts/fuel_provider_profiles.json BVD currency_mappings: {"CN":"CAD","US":"USD","CAD":"CAD","USD":"USD"}.
     "US" is evidenced by real BVD invoice 838710 (every line CUR "US"); today US lines get NO currency — fix and prove
     with the USD sample.
   - Nationwide profile: same mapping for its Currency column values.
   - ONE source of truth: fuel_canonical.EVIDENCED_CURRENCY_CANONICAL and the profile mappings must not be two lists.
     Make the code read the profile mapping (or the profile point to the one list) — pick one, say which.
   - BVD field_semantics: add the owner-confirmed fact that for CN lines "Billed" is tax-included
     (Final = QTY x Billed; Pre Tax = Final / 1.13 for ON HST; real evidence 972201: 719.50 x 2.2390 = 1,610.96).
   - manual_fuel_receipt_extraction_v1.json and the AI handoff contract: currency output only CAD / USD; keep
     currency_raw as printed.
   - BVD quantity unit (litres for CN, gallons for US): ONLY if the owner confirms; otherwise leave null as today.
```

## Owner addition (verbatim, sent while working)

```
- BVD quantity unit: CN lines = litres, US lines = gallons (owner-confirmed 2026-12-04 from real invoices 972201
     [719.50 @ 2.2390/L] and 838710 [e.g. 169.07 @ 3.5490/gal]). Add as a currency-based unit rule on the BVD profile,
     like Nationwide's, citing that evidence.
```
