# Payroll / Settlements

Driver pay, owner-operator settlement, pay runs, and settlement liability/payment.

## Locked decisions

| Document | Purpose |
|----------|---------|
| [`SETTLEMENT_RATE_OWNER_DECISION_2026-10-24.md`](./SETTLEMENT_RATE_OWNER_DECISION_2026-10-24.md) | Broker `rate` vs settlement `customer_rate`, effective rate, O/O vs company driver, finalize immutability |
| [`SETTLEMENT_RATE_PAYROLL_LOAD_CHAIN_REPORT_2026-10-24.md`](./SETTLEMENT_RATE_PAYROLL_LOAD_CHAIN_REPORT_2026-10-24.md) | Read-only load → pay run chain, current code behavior, snapshot options |

## Related

- [`PAYROLL_OO_FUEL_SETTLEMENT_LINKAGE.md`](./PAYROLL_OO_FUEL_SETTLEMENT_LINKAGE.md) — fuel deduction timing vs settlement
- [`HR_PAYROLL_ONBOARDING_LOGIC_ANCHOR.md`](./HR_PAYROLL_ONBOARDING_LOGIC_ANCHOR.md) — onboarding / compensation entry points
- Load commercial semantics: [`../load_trip/MASTER.md`](../load_trip/MASTER.md), [`.cursor/rules/owner-product-rules.mdc`](../../.cursor/rules/owner-product-rules.mdc)

## Current behavior — modern vs legacy pay (moved from People docs, as of 2026-10-30)

- `payees` + `compensation_profiles` are the modern rate system. `percent_rate` is a fraction
  (`0.75` = 75%), greater than 0 and at most 1. `cpm_loaded` must be greater than 0; `cpm_empty` may
  be 0. Versions are effective-dated (`effective_to` inclusive), never overlap, and past dates cannot
  be rewritten.
- `pay_profiles` is the legacy rate table. It is still readable; nothing here migrates or deletes it.
- Pay entries store `DEDUCTION` as a positive amount that reduces net. Pay-run generation maps it to
  source type `DEDUCTION` with a negative signed amount. `GROSS` and `ADJUSTMENT` stay earnings.
- A driver with no payee gets one only when their classification is known (`company_driver` ->
  employee driver, `owner_operator` -> owner-operator). Otherwise generation stops with
  `PAYRUN_PAYEE_CLASSIFICATION_REQUIRED`. No employee payee is ever assumed.
- A finalized pay run cannot be regenerated.

**Stop-gate:** installed tenant databases have `pay_runs`/`pay_run_items` columns that differ from the
ORM and have no `pay_documents` table. Pay-run generation cannot run on them until a reviewed
migration exists. See the remediation report.
