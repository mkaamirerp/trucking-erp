# Payroll / Settlements — MASTER

> **DRIVER IS A ROLE, NOT A PERSON.** Everyone is a Person (`people`); driver, dispatcher, mechanic, HR and the rest are roles (`person_roles`). Never write "driver application", "driver approval", "driver compensation" or "driver person" for something every Person has: say person, and mention the role only as an attribute. (Owner rule; see `AGENTS.md` and `docs/people/MASTER.md` §1.)

**Status (2026-11-16):** The Payroll **product** is **not built yet**; the money design is being worked out with the owner one question at a time. Early payroll code exists (§4) but is **not** the target design — do not extend it without owner approval. This file replaces every other doc in `docs/payroll_settlements/` (git history only).

Related: load money fields — [`../load_trip/MASTER.md`](../load_trip/MASTER.md) §0.5; who gets paid / pay setup mode — [`../people/MASTER.md`](../people/MASTER.md) §3; fuel — [`../fuel/MASTER.md`](../fuel/MASTER.md); company contact on pay stubs — [`../finance_accounting/MASTER.md`](../finance_accounting/MASTER.md) §1.

---

## 1. Owner decisions (money)

- **Broker rate** (`loads.rate`) = what we bill the broker; changes only with a new rate con. **Customer rate** (`loads.customer_rate`) = what we pay the owner-operator or sell the load for. The difference is company profit. (load_trip MASTER §0.5)
- **Two ways a driver is paid:**
  - **Company driver** — hourly or per mile. The load amount does not matter.
  - **Owner-operator** — settled on load gross (customer rate) **minus** a company-set dispatch fee (% or per mile), then deductions: fuel, tolls, ELD, other.
- **Worker kinds at JAYSM:** employee driver, contractor company driver, owner-operator leased on, third-party carrier, and drivers supplied by a staffing company (the fifth kind is **not** in code yet). **Anyone who gets paid is a payee.**
- **Split loads** (yard handoff, two drivers on one load) must pay each driver correctly: city driver, company driver, O/O on miles, O/O on commission. A per-mile O/O who picks up at a yard is paid **his** miles, not the whole load's.
- A truck has nothing to do with payroll except a payment on it.
- **Finalized means closed:** a finalized pay run / settlement is never silently changed; corrections are new, traceable entries. Finalizing and paying are separate steps.
- Who may edit pay-related values comes later via RBAC ([`../rbac/MASTER.md`](../rbac/MASTER.md)).

**Open (owner):** blank customer rate — copy the broker rate on save (today's code) or leave empty meaning "same as broker" (load_trip MASTER §18).

---

## 2. Fuel and other charges vs O/O settlement (design lock, not built)

**Ownership:** Fuel owns the fuel transaction (provider source, invoice, transaction date, amount, unit/driver snapshot, classification, history). Payroll owns pay period, weekly/biweekly cycle, hold period, collection cutoff, settlement assignment, finalization, carry-forward, payment / partial payment, statement number, adjustments. **One source per concern; the link between them is explicit.**

**Non-negotiable rules:**
1. Transaction date and settlement period are separate truths; work period and hold/collection window are separate concepts.
2. Hold policy belongs to Payroll. Fleets may hold a weekly settlement one or two weeks to collect charges.
3. A late charge may still attach to its original work period while that settlement is collectible.
4. A **finalized** settlement is not reopened by normal fuel ingestion; later charges **carry forward** to the next open settlement with provenance. The fuel transaction date never changes because of carry-forward.
5. O/O statement number and fuel provider invoice number stay distinct.
6. Payroll keeps an explicit, traceable link back to each `fuel_transaction`; Fuel can display/search the statement reference but does not own assignment.
7. Company-driver fuel is **not** automatically a driver deduction.
8. Partial payment / adjustment / carryover must not be blocked by a simple copied settlement-number field. The fuel-to-settlement link may not stay one-to-one.
9. Owners/admins can navigate both directions during a dispute (statement ↔ fuel transaction), and search by statement number or by fuel week vs settlement period. Weekly "month" labels are not payroll truth.

**Before building:** audit `PayPeriod`, `PayEntry`, `PayRun` / `PayRunItem`, settlement / liability / allocation models, existing source-reference fields and `FuelTransaction` downstream fields; then choose between a `fuel_transaction_id` on a pay line, an existing generic source reference, or a dedicated link table. No duplicate link table before that audit.

---

## 3. Pay setup during hiring

Pay structure is set either during onboarding (`combined` mode) or later by HR in People (`segmented` mode) — People MASTER §3. Mandatory pay fields stay mandatory in **both** modes; a field hidden from one user must not block that user's save (the next owner of the step completes it). Not driver-only: other roles define their own downstream setup.

---

## 3A. Compensation — ONE model (owner decision 2026-11-18)

- **One compensation model for every Person**, regardless of role. Driver is only a role; Payroll is not built yet.
- **Two entry points, one system:** (1) Onboarding — admin sets compensation at hiring approval; (2) People — authorized admin/HR views or updates it. Both use the **same service, rules and data**; no second implementation.
- **Same model whoever approves and whatever the role:** the methods are the ones on the compensation screen today — per mile (CPM loaded/empty), percent of revenue (commission), flat per load, hourly, salary. The admin chooses; **no defaults based on role**.
- **Ownership:** compensation belongs to the Person by tenant-scoped `person_id`. The 24-character `people.user_id` and the name are extra identity checks on approval. **Employee number is assigned at final approval and must never be required before it.**
- **Preserve:** existing calculations, rates, effective-dated history (no overlap, past dates not rewritten).
- **Storage requires the Payroll tables first.** The payroll database is designed from scratch before compensation gets a live table. Pending `pc01` (`payees`, `compensation_profiles`) stays pending and is **not** activated or assumed as the final schema; legacy `pay_profiles` (driver-keyed) is **not** the target. Until then, compensation reads/writes must fail safe (no server error) — open item — and **compensation is optional at hiring approval** (see `docs/application_onboarding/MASTER.md` §1).
- **Requirements carried into the payroll design:** person_id-keyed lookup (one active compensation per person per tenant), no Driver-row prerequisite, admin-chosen worker/pay type, identity check (UUID + name), same tables for Onboarding and People.

---

## 4. Code today (checked 2026-10-24, models re-checked 2026-11-16)

- **Entry-driven:** `pay_periods`, `pay_entries` (types `MILES`, `HOURS`, `GROSS`, `ADJUSTMENT`, `DEDUCTION`; amount or quantity × rate), `pay_runs` / `pay_run_items` (`app/routers/payroll.py`, `app/routers/pay_runs.py`).
- **No pay is computed from `loads.rate` or `loads.customer_rate`.** Load link is only optional metadata (`reference_code` matching a load id); `GET /payroll/loads/{id}/settlement` sums posted lines.
- **Two rate systems (both superseded by §3A — one model, payroll tables first):** modern `payees` + `compensation_profiles` (`gross_calc_type`: CPM, PERCENT_REVENUE, FLAT_PER_LOAD, HOURLY, SALARY, HYBRID; `percent_rate` is a fraction 0–1; `cpm_loaded` > 0, `cpm_empty` ≥ 0; effective-dated versions, never overlapping, past dates not rewritten; `dispatch_fee_basis` default `GROSS`, no calculator for other values) and legacy `pay_profiles` (per_mile / hourly / percentage / salary, read-only).
- `DEDUCTION` entries are stored positive and become negative signed lines in a run. A driver gets a payee only when classified (`company_driver` → employee driver, `owner_operator` → owner-operator); otherwise generation stops with `PAYRUN_PAYEE_CLASSIFICATION_REQUIRED`. A finalized run cannot be regenerated; finalize stores totals only (no per-load rate snapshot).
- Fuel has settlement-candidate fields; tolls, ELD, escrow and charge rules are **not** rolled into pay runs.
- Pay tables still key on `driver_id` (legacy `drivers`) until the People Payroll checkpoint (People MASTER §5).
- **Stop-gate:** installed tenant DBs had `pay_run_items` columns that differ from the ORM (old `driver_id` / `entry_type` / `amount`) and no `pay_documents` table; pay-run generation cannot run there until a reviewed migration exists. Re-verify before any payroll work.
