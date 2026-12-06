# Owner instruction 2026-12-07 — Person 137 licence and hire-date discrepancies (verbatim)

Remaining acceptance report reviewed.

Good progress. Before closing the Owner-Operator implementation, investigate the two discrepancies you reported:

1. Person 137's driving licence information is missing from the Dispatch roster. Trace the data from application intake through submitted snapshot, final approval, authoritative People records and roster API. Identify exactly where the information is lost.

2. Hiring terms show December 7, 2026, but the roster shows December 6, 2026. Trace the stored hire date, approval date, timezone handling and roster mapping. Determine whether the wrong date is stored or displayed.

Investigation only. Do not introduce duplicate fields or independent fixes.

Use terminal-based testing against the actual running Demo containers and existing authenticated accounts.

The New Assets pending-registration design has been approved and saved separately. Do not start implementing it yet.

Keep the Owner-Operator instruction PARTIAL.
