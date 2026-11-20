# Payroll / Settlements — MASTER

> **DRIVER IS A ROLE, NOT A PERSON.** Everyone is a Person (`people`); driver, dispatcher, mechanic, HR and the rest are roles (`person_roles`). Never write "driver application", "driver approval", "driver compensation" or "driver person" for something every Person has: say person, and mention the role only as an attribute. (Owner rule; see `AGENTS.md` and `docs/people/MASTER.md` §1.)

**Status (2026-11-16):** The Payroll **product** is **not built yet**; the money design is being worked out with the owner one question at a time. Early payroll code exists (§4) but is **not** the target design — do not extend it without owner approval. This file replaces every other doc in `docs/payroll_settlements/` (git history only).

Related: load money fields — [`../load_trip/MASTER.md`](../load_trip/MASTER.md) §0.5; who gets paid / pay setup mode — [`../people/MASTER.md`](../people/MASTER.md) §3; fuel — [`../fuel/MASTER.md`](../fuel/MASTER.md); company contact on pay stubs — [`../finance_accounting/MASTER.md`](../finance_accounting/MASTER.md) §1.

---

## 1. Owner decisions (money)

- **Broker rate** (`loads.rate`) = what we bill the broker; changes only with a new rate con. **Customer rate** (`loads.customer_rate`) = what we pay the owner-operator or sell the load for. The difference is company profit. (load_trip MASTER §0.5)
- **Examples of driver payment arrangements (not exclusive choices or role-based defaults):**
  - **Company driver** — may be paid hourly or per mile; the load amount does not determine those rates.
  - **Owner-operator** — may be settled on load gross (customer rate) minus an agreed dispatch fee (% or per mile) and applicable deductions such as fuel, tolls and ELD.
  - The hiring approver selects the applicable compensation method and rate; a DRIVER role or owner-operator relationship never automatically selects a method (§3A).
- **Worker kinds at JAYSM:** employee driver, contractor company driver, owner-operator leased on, third-party carrier, and drivers supplied by a staffing company (the fifth kind is **not** in code yet). **Anyone who gets paid is a payee.**
- **Split loads** (yard handoff, two drivers on one load) must pay each driver correctly: city driver, company driver, O/O on miles, O/O on commission. A per-mile O/O who picks up at a yard is paid **his** miles, not the whole load's.
- **Truck and driver-pay settlement (owner decision 2026-11-18):** when a hired driver operates an **owner-operator-owned truck**, the driver is a separate Person paid their approved driver rate; **the driver's pay cost and the truck's operating expenses (including fuel and tolls) are deductions from that truck owner's owner-operator settlement**. A Fleet-classified **company, leased or rental** truck's operating costs are **company expenses**, regardless of legal title; these are not owner-operator settlement deductions. Driver pay is not determined by the truck owner; it follows the HR-approved compensation record. Historical truck/driver relationships and charge dates govern cost allocation, not today's assignment. Do not double-count the driver's pay or treat the operating driver's card identity as ownership of the truck's expenses.
- **Lease/rental scheduled company payments (owner decision 2026-11-18; target, not built):** The Fleet types are `company`, `owner_operator`, `leased` and `rental`. Company, leased and rental trucks have company-paid operating expenses. **Leased and rented units also create separate company payments to their equipment providers** under the actual agreement. Payroll/payment management must know the provider/payee, approved amount, frequency, term, due dates and payment status, and ensure timely payments with an audit trail and no duplicates. These provider payments are not driver wages or owner-operator settlement deductions. Finance/AP execution and reconciliation boundaries remain to be designed; current Payroll cannot be presumed to schedule or make payments. See [Fleet documentation](../assets_fleet/README.md).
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

**Owner decision (2026-11-18) — processed Fuel row verification and downstream cross-reference (not built):** Fuel MASTER §3.G defines **green** (system automatically verified), **orange** (administrator corrected inline and all checks passed again) and **no check** (missing/unverified) for **each canonical fuel transaction**. The source unit (e.g. `1129`) and displayed card last four are not Payroll keys. Payroll/Settlement must resolve the correct effective-dated truck, Person, Fleet financial owner/payee and category, then reference the **specific `fuel_transactions.id`** in an actual downstream cost/deduction/settlement line when applicable, with a traceable acknowledgment visible to Fuel. **A candidate flag, matching unit text or green/orange Fuel verification alone is not proof the line was accepted into Payroll, deducted or paid.** Do not invent a Payroll attachment for company-paid fuel that correctly has no O/O settlement deduction. When an authorized admin corrects a processed Fuel mapping, downstream validations/links must be checked again; open periods may consume approved corrections, while finalized/paid periods retain history and use new compensating/carry-forward entries. Prevent double allocation. This future interface is not operational and is not authorized for implementation by this note.

**Owner-operator settlement and future portal (owner decision 2026-11-18; not built):** The owner's settlement must show the full amount due, itemized truck expenses, **the cost of any hired driver operating that owner-operator truck**, other approved deductions, and the resulting net. The planned **owner-operator portal** will let the owner see the complete accounting and **pay their driver from that portal**. This is a future workflow; do not claim a payroll run, driver disbursement or portal is operational. The driver remains their own Person with HR-approved pay; the owner-operator is the settlement cost bearer. Fuel/Tolls provide source evidence, and Payroll/Settlement owns the deduction and statement records.

---

## 3. Pay setup during hiring

The **final hiring approver** determines compensation terms: in Onboarding for `combined` mode or from People for the HR-final step in `segmented` mode ([Onboarding MASTER §1](../application_onboarding/MASTER.md)). The approved terms and application snapshot are historical after final approval; later changes occur only in People. The current temporary exception for **missing compensation storage** is recorded in Onboarding MASTER §1.8; it does not change who owns approval. When compensation is recorded, validate the fields required by the admin-selected method, not by the person's role, and do not block an intermediate step because a field is only available to its later approver. The one compensation model is defined in §3A.

---

## 3A. Compensation — ONE model (owner decision 2026-11-18)

- **One compensation model for every Person**, regardless of role. Driver is only a role; Payroll is not built yet.
- **Two entry points, one system:** (1) Onboarding — hiring admin reviews/selects the full compensation terms for Combined final approval; (2) People — HR performs Segmented final approval and authorized HR/Payroll staff can later review or amend the current terms. Both use the **same service, rules and data**, never separate compensation implementations. This describes the target design; non-driver functionality is not complete today.
- **What to pay:** the final hiring approver selects the applicable method **and rate/parameters** from the existing compensation screen — per mile (CPM loaded/empty), percent of revenue (commission), flat per load, hourly, salary. All available methods can be chosen regardless of role; **no role defaults, preselection, or automatic method changes upon role change**. A role change may prompt an authorized person to approve new terms; it does not rewrite history.
- **Correct person:** approved compensation belongs to a Person through tenant-scoped `person_id`. The 24-character UUID-derived `people.user_id` and name provide additional checks/display at approval; they must not substitute for the database relationship or be compared only to values read from the very same record. **Employee number is assigned at final approval and must never be required before it.**
- **How Payroll uses approved terms (future module):** Payroll consumes the applicable HR-approved compensation method and rate/parameters to calculate payment (for example, approved hours × hourly rate or approved miles × mileage rate). Payroll does **not** independently choose another method or rate. Authorized HR/Payroll staff may approve later effective-dated changes from People; the **Onboarding application and approved snapshot are locked historical evidence** after final approval and never updated by later changes.
- **Preserve:** existing calculations, rates, effective-dated history (no overlap, past dates not rewritten).
- **Storage (owner 2026-11-20): `pc01` activated.** `payees` and `compensation_profiles` exist on demo (revision `pc01_payee_compensation`, re-parented on `pp01a`, applied 2026-11-20). Lookup is by `payees.person_id` with no Driver-row prerequisite; the payee's worker type follows `people.employment_relationship_type` (company driver → `EMPLOYEE_DRIVER`, owner-operator → `OWNER_OPERATOR_LEASED_ON`); `payee_type` is `DRIVER` for every payee until the payroll database design names the other kinds. Legacy `pay_profiles` (driver-keyed) is not the target. A company database that has not been migrated keeps the fail-safe (reads empty, writes refused, approval not blocked).
- **Requirements carried into the payroll design:** person_id-keyed lookup (one active compensation per person per tenant), no Driver-row prerequisite, admin-chosen worker/pay type, identity check (UUID + name), same tables for Onboarding and People.

---

## 3B. Owner-operator deduction agreement at hiring (owner design, 2026-11-20; **NOT BUILT**)

**Purpose:** In the final-approval setup (Combined: Onboarding Configure; Segmented: People → New hire), show a compact owner-operator deduction agreement beneath employment and compensation. Keep independent concepts separate: application type, occupational role, employment relationship, compensation method/rate, fee responsibility, charge schedule, and actual Payroll/Settlement deduction. This section records owner-requested UI/rules; it does **not** authorize implementation, create deductions, or claim a calculator exists. No automatic rates, payer defaults, or charges.

| # | Charge / setup | Owner-requested terms | Open boundary |
|---|---|---|---|
| 1 | Dispatch / company commission | Keep the agreed commission/fee in compensation setup. If the entered % is the **company deduction**, show the remainder payable; current `percent_rate` instead stores the **percentage paid** (e.g. 0.75 = 75% paid). | Do **not** also deduct `dispatch_fee_rate` for the same commission. Per-load vs other method agreement still matters. |
| 2 | Fuel and DEF | Keep transaction-based eligible charges. Fuel pricing must follow the previously approved four owner-operator fuel options in Fuel MASTER §3.C, Fleet responsibility, and source evidence. | Do not automatically apply a fuel discount to DEF without an explicit validated rule. Fuel/DEF transaction period is not necessarily the settlement period. |
| 3 | Tolls | Ask **who pays: Company or Owner**. For owner-paid tolls, deduct approved toll transactions **weekly**. | This requested payer choice can conflict with the existing Fleet rule that an owner-operator truck's tolls are the named owner's expense (§1; Fuel MASTER §3.C); reconcile precedence before implementing, do not silently override either rule. |
| 4 | Insurance | Enter the agreed **deduction amount** and choose **Monthly or Biweekly**. | No preselected frequency or amount. The entered amount belongs to the selected schedule, not an assumed proration. |
| 5 | ELD | Enter **how much** the recurring ELD service fee is; deduction **Monthly**. | No default amount or duplicate device fee. |
| 6 | Trailer rent | Include a trailer-rent agreement line. | Who pays, dollar amount, deduction frequency and lease/source linkage **not decided**. Leave blank until agreed. |
| 7 | Plates and permits | Ask **Company or Owner**. If Owner, charge on a **Yearly** schedule. | Amount, due date and allocation evidence still needed; company-paid is not an owner deduction. |
| 8 | IFTA | Ask **Company or Owner**; if Owner, handle deduction **Quarterly**. | Calculation/source and final liability treatment not yet approved. |
| 9 | Parking | Ask **Company or Owner**; if Owner, charge **Monthly**. | Agreed amount/evidence required; company-paid is not an owner deduction. |
| 10 | Cash advance | **Do not include** cash advances in this owner-operator hiring deduction form. | This does **not** delete or change existing Fuel cash-advance evidence and separate settlement processing. |
| 11 | Escrow / reserve | Capture **total amount to hold** and **amount to deduct each pay period**, with the pay-period frequency inherited from the separately chosen compensation/settlement schedule. | Holding ceiling, stop/release/refund conditions, disputes and recovery mechanics need separate approval. Do not infer them. |
| 12 | Hired-driver pay cost on an owner-operated truck | **Defer UI and calculation design** for this deduction. | Existing owner-approved financial-responsibility target in §1 and §2 remains; its implementation and billing flow come later. |
| 13 | Other expenses | **Deferred**: owner is still designing individual categories. | No catch-all auto-charge or unapproved default deduction. |

**UI shape:** Small dropdowns for payer and permitted cadence, and only the amount/rate inputs needed by that line; no large setup cards. Show the deduction table only for the relevant owner-operator agreement. "Company" means no owner-operator deduction for that item. Show effective dates/audit and a locked approved application snapshot; subsequent authorized changes belong to the Person's effective-dated setup in People, not edits to Onboarding history. **These are target design requirements, not existing endpoints/tables.** Billing frequency is not permission to deduct without an eligible amount and supporting source.

**Open before implementation:** Tolls payer override versus Fleet truck responsibility; trailer rent terms; IFTA source/basis; escrow release rules; integration of scheduling with settlement cutoffs and finalized periods. Preserve the settlement and fuel immutability rules in §2 and Fuel MASTER.

---

## 4. Code today (checked 2026-10-24, models re-checked 2026-11-16)

- **Entry-driven:** `pay_periods`, `pay_entries` (types `MILES`, `HOURS`, `GROSS`, `ADJUSTMENT`, `DEDUCTION`; amount or quantity × rate), `pay_runs` / `pay_run_items` (`app/routers/payroll.py`, `app/routers/pay_runs.py`).
- **No pay is computed from `loads.rate` or `loads.customer_rate`.** Load link is only optional metadata (`reference_code` matching a load id); `GET /payroll/loads/{id}/settlement` sums posted lines.
- **Two rate systems (both superseded by §3A — one model, payroll tables first):** modern `payees` + `compensation_profiles` (`gross_calc_type`: CPM, PERCENT_REVENUE, FLAT_PER_LOAD, HOURLY, SALARY, HYBRID; `percent_rate` is a fraction 0–1; `cpm_loaded` > 0, `cpm_empty` ≥ 0; effective-dated versions, never overlapping, past dates not rewritten; `dispatch_fee_basis` default `GROSS`, no calculator for other values) and legacy `pay_profiles` (per_mile / hourly / percentage / salary, read-only).
- `DEDUCTION` entries are stored positive and become negative signed lines in a run. A driver gets a payee only when classified (`company_driver` → employee driver, `owner_operator` → owner-operator); otherwise generation stops with `PAYRUN_PAYEE_CLASSIFICATION_REQUIRED`. A finalized run cannot be regenerated; finalize stores totals only (no per-load rate snapshot).
- Fuel has settlement-candidate fields; tolls, ELD, escrow and charge rules are **not** rolled into pay runs.
- Pay tables still key on `driver_id` (legacy `drivers`) until the People Payroll checkpoint (People MASTER §5).
- **Stop-gate:** installed tenant DBs had `pay_run_items` columns that differ from the ORM (old `driver_id` / `entry_type` / `amount`) and no `pay_documents` table; pay-run generation cannot run there until a reviewed migration exists. Re-verify before any payroll work.
