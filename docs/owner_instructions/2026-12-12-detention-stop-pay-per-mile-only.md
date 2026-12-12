# 2026-12-12 — Detention and stop pay: per-mile pay only (owner, verbatim)

> On a company driver who is working on hourly there should be a detention or stop pay does it make sense to you he is on hourly if he is waiting for 6 hours at shipper he is getting paid so why detention or stops

> commission NO there is tenu for commission which is not part of this on miles yes there is a detention and stops yes salary people too hide it no need it salary people get overtime

Decision: Detention rate and Stop pay exist only when the pay method is per mile. Hidden (and cleared) for hourly, salary and commission.

1. Hide the two fields unless method = mile. DONE (CompensationStep.tsx).
2. Clear saved values when method is not mile, so they cannot reach the agreement or Payroll. DONE (hiring_terms.py validator).
