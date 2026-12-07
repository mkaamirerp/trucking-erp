# 2026-12-07 — AAMVA structured parser: items 1–4 approved with conditions

Verbatim:

> Approved items 1–4 with the following conditions:
>
> 1. Use structured AAMVA parsing with header, subfile boundaries and line-by-line field extraction. Preserve a controlled tolerant fallback, but ensure it does not silently truncate names or addresses.
>
> 2. Adopt and verify the IIN database. Correct Colorado GM to CO and Newfoundland NF to NL. Keep issuing jurisdiction separate from residential jurisdiction.
>
> 3. Parse dates according to the verified issuing country and AAMVA version. Never guess between multiple date formats. Invalid dates remain empty for manual entry.
>
> 4. Name truncation flags are informational warnings only. No identity matching, blocking or mandatory confirmation.
>
> 5. Retain the original MIT copyright and licence notice for any copied code.
>
> 6. Use the existing parser as the single source of truth for Onboarding and People. Do not create competing parsers.
>
> 7. Test HOLIDAY, SUNDAY CREEK ROAD, New York, Ontario, Quebec, Canadian and American dates, unknown issuers, different issuing and residential jurisdictions, and malformed headers.
>
> 8. Do not change OpenCV, OCR orientation, ZXing scanning, database schema or unrelated workflows.
>
> 9. Defer legacy version 1 field expansion, name suffix and REAL ID until separately approved.
>
> 10. Run targeted parser tests only, then verify on the actual Demo container and show the extracted results.
>
> Update the DL MASTER and owner instruction INDEX with the implementation status.
>
> Stop for owner acceptance.
