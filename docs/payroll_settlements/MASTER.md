# Payroll / Settlements — MASTER

> **GR-6 — DRIVER IS A ROLE, NOT A PERSON.** Everyone is a Person (`people`); driver is only one role in `person_roles`. Hiring, applications, employment, compensation, deductions, payees, payroll, documents and access belong to the Person, never to "the driver". Use "driver" only for driver-only things (licence, hours of service, medical, trip assignment). Full rule: [GOLDEN_RULES.md GR-6](../architecture/GOLDEN_RULES.md).

> **TruckERP constitutional compliance (owner decision 2026-11-21):** The [Six Golden Rules](../architecture/GOLDEN_RULES.md) govern this MASTER. No module-specific text may override Single Source of Truth, Domain Ownership, Centralized Authorization, Workflow Eligibility or Immutable History. The [DB integrity register](../reports/db-integrity/MASTER.md) contains investigation evidence, not authorization to fix.
>
> **Module-specific compliance:** People & HR owns approved employment and compensation terms. Company settings define applicable company policies. Payroll executes settlements according to those terms and policies. Fuel/Tolls/other source domains retain their live charges; Payroll holds only a traceable source-linked applied deduction/settlement line, with verified tenant/Person/payee responsibility and eligible source status. Universal Payroll disputes return correction to the source owner, or permitted Payroll staff use the source service under RBAC. Finalized settlements stay immutable; later corrections are traceable adjustments. Sections 2A, 2B and 3D describe the target design. Payroll execution is pending.



**Status (2026-11-16):** The Payroll **product** is **not built yet**; the money design is being worked out with the owner one question at a time. Early payroll code exists (§4) but is **not** the target design — do not extend it without owner approval. This file replaces every other doc in `docs/payroll_settlements/` (git history only).

Related: load money fields — [`../load_trip/MASTER.md`](../load_trip/MASTER.md) §0.5; who gets paid / pay setup mode — [`../people/MASTER.md`](../people/MASTER.md) §3; fuel — [`../fuel/MASTER.md`](../fuel/MASTER.md); company contact on pay stubs — [`../finance_accounting/MASTER.md`](../finance_accounting/MASTER.md) §1.

---

## 0. Implementation boundary — basic Payroll first (owner direction 2026-12-16)

**Current work: operational Payroll / Settlements, not a native statutory tax engine.** This clarifies the existing [December 6 basic-payroll instruction](../owner_instructions/2026-12-06-implement-payroll-master-as-specified.md) and [three-method instruction](../owner_instructions/2026-12-06-payroll-module-three-methods.md); it does not replace the approved business rules below.

- **Mileage:** eligible completed work, saved Trip miles, approved loaded/empty rate and effective-dated agreement. Example: 8,509 eligible miles at $0.65 = $5,530.85 base earnings. Company employee: wages, no HST. Driver Inc./eligible contractor: separate applicable sales tax only where required and correctly registered, following the approved settlement rules.
- **Hourly:** approved hours × agreed hourly rate (e.g. dispatcher $35/hour). Salary remains an approved compensation method under §3A; do not delete it, invent additional methods, or assume that timesheets already exist. Employee gross pay must include applicable required wage components (e.g. overtime/vacation) before statutory processing; where TruckERP cannot calculate those correctly, use a reviewed external payroll workflow.
- **Owner-operator:** eligible work under §1 and §3E; commission uses the approved **customer rate**, never automatically the broker rate. Apply the agreed company commission and authorized source-linked deductions; preserve currency, carry-forward, approved expense responsibility, and applicable HST treatment. Example: $7,699 customer rate before company commission/deductions; net cannot be determined without the agreement and charges.
- **Employee statutory processing:** in this phase TruckERP prepares approved earnings and applicable authorized deductions; a tenant may enter/export those inputs to its existing payroll provider (e.g. QuickBooks Payroll or ADP, subject to available product/permissions). Record or reconcile the resulting employee withholdings, employer contributions, net pay and payment status with traceable references before treating the pay as complete. An employee gross amount is not an approved net payment; payment by cash, cheque or bank transfer does not remove statutory obligations. No assumption of direct payroll API access, automatic tax calculation, or double payments. Employer compliance remains the tenant's responsibility.
- **Keep the operational foundation:** one Person/payee model, approved compensation versions, eligibility and source links, settlement lines, review/finalization, separate payment recording, adjustments and audit history. Keep every existing commission, pay-schedule, charge, dispute, currency and history rule in this MASTER. Reuse existing tables/services after checking actual code and schema; do not create competing identity or source-of-truth tables or authorize new migrations through this note.
- **One Finance workspace, distinct ownership:** Payroll owns earnings/settlements; Accounting owns ledger/posting/reconciliation. UI may group both without merging their data ownership. The [Finance MASTER](../finance_accounting/MASTER.md) remains authoritative for finance design.

**Deferred / separately retained:** Native Canadian and US statutory calculations, official effective-dated formulas and statutory tax tables, tax-specific accumulated balances, government remittance/reporting and year-end processing remain future development, not removed. Full CRA, IRS, Symmetry, commercial SDK, open-source and adapter findings are retained in [PayrollResearch.md](../PayrollResearch.md). Section 3E remains the approved design record; statutory engine work is deferred, not deleted, and employee legal obligations must still be satisfied through the chosen processing path. Full accounting/ledger implementation remains separately scoped.

**Read before implementation:** The dated status labels below describe different checkpoints; newer Demo build notes (3C, 3G-1 and the routine-raise note in 3A) coexist with older design-only labels and the legacy code snapshot (§4). Verify actual current code, migrations, tenant schema and Demo behavior before claiming feature readiness or building anything. This scope note is documentation only, not approval to deploy or change database schema.

---

## 1. Owner decisions (money)

- **Broker rate** (`loads.rate`) = what we bill the broker; changes only with a new rate con. **Customer rate** (`loads.customer_rate`) = what we pay the owner-operator or sell the load for. The difference is company profit. (load_trip MASTER §0.5)
- **Examples of driver payment arrangements (not exclusive choices or role-based defaults):**
  - **Company driver** — may be paid hourly or per mile; the load amount does not determine those rates.
  - **Owner-operator** — the Onboarding compensation choice is **per mile** or **Company Commission (%)**. Company Commission means the percentage the company keeps of the load's **customer rate** (not the broker/rate-confirmation rate). Any additional approved expenses are separate. There is no second dispatch-fee or company-fee choice in the new agreement.
  - **Currency (owner 2026-12-05):** per mile is paid in the company currency; only Company Commission follows each load's currency (§3H).
  - The hiring approver selects the applicable compensation method and rate; a DRIVER role or owner-operator relationship never automatically selects a method (§3A).
- **Onboarding compensation choices (owner 2026-11-21): Company and Owner-Operator only.** Worker classifications in older Payroll code are not additional choices on this compensation screen. **Anyone who gets paid is a payee.**
- **Owner-operator on Company Commission — who gets the Load (owner 2026-12-06):** the owner-operator is responsible for picking up the Load at the shipper and delivering it to the receiver. He gets the Load's **full customer rate minus the Company Commission % agreed at onboarding**. **Nobody else shares his gross or commission**: commission goes to the owner-operator whose Trip picked the Load up at the shipper, never to whoever made the final delivery. If the company does a pickup or delivery for him (e.g. a city driver delivers while he is away), the company charges him a **delivery charge** (§3G), deducted on his statement and linked to that Trip/Load.
- **City driver:** paid **hourly by the company** and has nothing to do with the rate con or the Load's customer rate. Doing a pickup or delivery on an owner-operator's Load does not change his pay.
- **Split loads** (yard handoff, two drivers on one load): each driver is paid under **his own** agreement — hourly, per mile, or commission as above. A per-mile O/O who picks up at a yard is paid **his** miles, not the whole load's.
- **Truck and driver-pay settlement (owner decision 2026-11-18):** when a hired driver operates an **owner-operator-owned truck**, the driver is a separate Person paid their approved driver rate; **the driver's pay cost and applicable owner-borne truck expenses are allocated to that owner-operator**; **tolls specifically follow the Company/Owner-Operator payer selected in the hiring agreement (§3B row 3), not an automatic assumption that every O/O-truck toll is owner-paid**. A Fleet-classified **company, leased or rental** truck's operating costs are **company expenses**, regardless of legal title; these are not owner-operator settlement deductions. Driver pay is not determined by the truck owner; it follows the HR-approved compensation record. Historical truck/driver relationships and charge dates govern cost allocation, not today's assignment. Do not double-count the driver's pay or treat the operating driver's card identity as ownership of the truck's expenses.
- **Lease/rental scheduled company payments (owner decision 2026-11-18; target, not built):** The Fleet types are `company`, `owner_operator`, `leased` and `rental`. Company, leased and rental trucks have company-paid operating expenses. **Leased and rented units also create separate company payments to their equipment providers** under the actual agreement. Payroll/payment management must know the provider/payee, approved amount, frequency, term, due dates and payment status, and ensure timely payments with an audit trail and no duplicates. These provider payments are not driver wages or owner-operator settlement deductions. Finance/AP execution and reconciliation boundaries remain to be designed; current Payroll cannot be presumed to schedule or make payments. See [Fleet documentation](../assets_fleet/README.md).
- **Finalized means closed:** a finalized pay run / settlement is never silently changed; corrections are new, traceable entries. Finalizing and paying are separate steps.
- Who may edit pay-related values comes later via RBAC ([`../rbac/MASTER.md`](../rbac/MASTER.md)).

**Decided (owner 2026-12-02):** customer rate is required and entered by a person; it is never copied from the broker/RC rate (load_trip MASTER, rates).

---

## 2. Fuel and other charges vs O/O settlement (design lock, not built)

**Ownership:** Fuel owns the fuel transaction (provider source, invoice, transaction date, amount, unit/driver snapshot, classification, history). People & HR owns approved employment terms, and company settings define applicable company policies (§3D). Payroll derives pay periods, payday, hold and collection cutoff from those terms and policies. Payroll owns settlement assignment, finalization, carry-forward, payment and partial payment, statement numbers, and adjustments. Settlement lines retain a traceable link to their source.

**Non-negotiable rules:**
1. Transaction date and settlement period are separate truths; work period and hold/collection window are separate concepts.
2. Payroll applies the approved hold and applicable company policy when determining the collection window (§3D).
3. A late charge may still attach to its original work period while that settlement is collectible.
4. A **finalized** settlement is not reopened by normal fuel ingestion; later charges **carry forward** to the next open settlement with provenance. The fuel transaction date never changes because of carry-forward.
5. O/O statement number and fuel provider invoice number stay distinct.
6. Payroll keeps an explicit, traceable link back to each `fuel_transaction`; Fuel can display/search the statement reference but does not own assignment.
7. Company-driver fuel is **not** automatically a driver deduction.
8. Partial payment / adjustment / carryover must not be blocked by a simple copied settlement-number field. The fuel-to-settlement link may not stay one-to-one.
9. Owners/admins can navigate both directions during a dispute (statement ↔ fuel transaction), and search by statement number or by fuel week vs settlement period. Weekly "month" labels are not payroll truth.

**Payroll-only insufficient-settlement rule (not an Onboarding approval check):** If eligible owner-operator charges exceed the current settlement earnings, record the unpaid shortfall as an outstanding balance for the next settlement, in its original currency (§3H), not as a negative cash disbursement. Employee deductions remain constrained by written authorization and applicable law. This concerns a future **Payroll pay run/settlement**, not the agreement form, and no processing code is authorized here.

**Before building:** audit `PayPeriod`, `PayEntry`, `PayRun` / `PayRunItem`, settlement / liability / allocation models, existing source-reference fields and `FuelTransaction` downstream fields; then choose between a `fuel_transaction_id` on a pay line, an existing generic source reference, or a dedicated link table. No duplicate link table before that audit.

**Owner decision (2026-11-18) — processed Fuel row verification and downstream cross-reference (not built):** Fuel MASTER §3.G defines **green** (system automatically verified), **orange** (administrator corrected inline and all checks passed again) and **no check** (missing/unverified) for **each canonical fuel transaction**. The source unit (e.g. `1129`) and displayed card last four are not Payroll keys. Payroll/Settlement must resolve the correct effective-dated truck, Person, Fleet financial owner/payee and category, then reference the **specific `fuel_transactions.id`** in an actual downstream cost/deduction/settlement line when applicable, with a traceable acknowledgment visible to Fuel. **A candidate flag, matching unit text or green/orange Fuel verification alone is not proof the line was accepted into Payroll, deducted or paid.** Do not invent a Payroll attachment for company-paid fuel that correctly has no O/O settlement deduction. When an authorized admin corrects a processed Fuel mapping, downstream validations/links must be checked again; open periods may consume approved corrections, while finalized/paid periods retain history and use new compensating/carry-forward entries. Prevent double allocation. This future interface is not operational and is not authorized for implementation by this note.

**Owner-operator settlement and future portal (owner decision 2026-11-18; not built):** The owner's settlement must show the full amount due, itemized truck expenses, **the cost of any hired driver operating that owner-operator truck**, other approved deductions, and the resulting net. The planned **owner-operator portal** will let the owner see the complete accounting and **pay their driver from that portal**. This is a future workflow; do not claim a payroll run, driver disbursement or portal is operational. The driver remains their own Person with HR-approved pay; the owner-operator is the settlement cost bearer. Fuel/Tolls provide source evidence, and Payroll/Settlement owns the deduction and statement records.

---

## 2A. Universal deduction dispute and correction workflow (owner decision 2026-11-21; **NOT BUILT**)

This is a **general Payroll mechanism for every deduction/charge**, not a Fuel-specific feature. It covers Fuel, Tolls, HR-managed agreements and deductions (including insurance, ELD, parking and other applicable charges), and future expense types/source modules. The Fuel-specific settlement-source rules in §2 continue to apply to Fuel, but must **not** be hardcoded as the only dispute/correction path.

**Ownership and flow:**
1. The **source module owns the underlying source transaction, charge or agreement** and its valid corrections: e.g. Fuel owns fuel data, Tolls owns toll data, HR owns HR-managed deduction terms. **Payroll owns** reviewing deductions, opening disputes and consuming corrected source information for Payroll processing.
2. An authorized Payroll user can **open a dispute** against a questionable deduction. Payroll routes the dispute to the responsible source department/admin (Fuel, Tolls, HR or another applicable owner).
3. That authorized source admin **corrects the source** under the source module's rules. The corrected information and its reference/audit trail **come back to Payroll** for the affected deduction.
4. Alternatively, the company may give an individual Payroll user **explicit permission to edit the source directly**. Such editing still occurs through the source module's controlled validation and audit path, not by silently replacing the deduction's amount in Payroll. These permissions belong to the RBAC MASTER.
5. Each deduction must remain **traceable to its source and correction history**. A finalized/paid Payroll record remains historically frozen; later source corrections do not silently rewrite it. Any financial effect after finalization is handled by a separately traceable subsequent adjustment, subject to the eventual Payroll design.

**Implementation boundary:** This section records the approved cross-module responsibility and dispute/correction loop **only**. It does not decide dispute hold scope, notifications, approvals, adjustment scheduling, UI, or detailed permission identifiers; those are deferred until Payroll is built. There is no existing universal dispute engine claimed here. **No Fuel-only dispute logic.**

---

## 2B. Deduction source of truth, identity and settlement records (owner decision 2026-11-21; **NOT BUILT**)

**One source of truth:** Fuel transactions stay in Fuel tables; Tolls transactions stay in Tolls tables; HR-managed agreements and charges stay with the responsible source records. The same applies to Insurance, ELD, Parking, IFTA and new expense types as appropriate. **Payroll must not copy entire live source transactions into a duplicate Fuel/Tolls table or hardcode a Fuel-only intake path.**

**Person identity and responsibility:** Within the current company, resolve the authoritative Person by **`tenant_id` + `people.id`** (`person_id`). Display the Employee ID (`people.employee_number`; e.g. 300), name and immutable 24-character `people.user_id` to help the administrator verify the intended person; none replaces the internal tenant-scoped relationship key. Before any deduction, resolve the correct **financially responsible payee**, which may differ from the operating driver or person who purchased the item (e.g. fuel for an owner-operator's truck).

**Payroll consumption:** Payroll reads or receives eligible, source-validated charges under each module's authoritative rules, including the applicable approved amount and financial responsibility. A Fuel candidate flag, review status or intermediate amount field alone is **not** an instruction to deduct or proof a charge has already been collected (see Fuel MASTER §3.G). For each actual deduction, Payroll records its **own settlement/deduction line** with the source module, exact source transaction/charge reference, financially responsible payee, applicable period, and amount **actually applied**. The line is Payroll's accounting/settlement record, **not** a second live source-transaction record. A source transaction must not be deducted twice.

**Corrections:** Apply the universal dispute/return-to-Payroll workflow in §2A. Open settlements may incorporate authorized source corrections, retaining traceability. Finalized/paid settlements are immutable; a later correction uses a separate traceable adjustment, never a silent historical rewrite.

**Boundary:** This is design only; the detailed ingestion mechanism, deduction records/schema, cutoff processing and Payroll execution will be decided when Payroll is built. No migrations or implementation are authorized here.

---

## 3. Pay setup during hiring

The **final hiring approver** determines compensation terms: in Onboarding for `combined` mode or from People for the HR-final step in `segmented` mode ([Onboarding MASTER §1](../application_onboarding/MASTER.md)). The approved terms and application snapshot are historical after final approval; later changes occur only in People. The current temporary exception for **missing compensation storage** is recorded in Onboarding MASTER §1.8; it does not change who owns approval. When compensation is recorded, validate the fields required by the admin-selected method, not by the person's role, and do not block an intermediate step because a field is only available to its later approver. The one compensation model is defined in §3A.

---

## 3A. Compensation — ONE model (owner decision 2026-11-18)

- **One compensation model for every Person**, regardless of role. Driver is only a role; Payroll is not built yet.
- **Two entry points, one system:** (1) Onboarding — hiring admin reviews/selects the full compensation terms for Combined final approval; (2) People — HR performs Segmented final approval. Authorized staff can later review the terms or amend them through the same People & HR service, subject to RBAC. Both entry points use the **same service, rules and data**. This describes the target design; non-driver functionality is not complete today.
- **Onboarding compensation options (owner decision 2026-11-21):** **Company:** per mile (loaded/empty), hourly, or yearly salary. **Owner-Operator:** per mile (loaded/empty) or **Company Commission (%)**. This is one percentage: the company keeps X% of the **load customer rate**; the owner-operator's share before other authorized deductions is 100% − X%. The current `percent_rate` field stores **% paid**, so its value must be converted correctly when the approved UI is implemented. There is **no separate dispatch fee or company fee**. **Flat per load and Hybrid are excluded from this design**, even though legacy enums/models may still contain them. **Driver incorporated / LLC (type 2, owner 2026-12-02):** per mile, paid to his corporation, no deductions, no owner-operator expense lines, HST separate if registered, T4A box 048 at year end (driver types: [People MASTER §1A item 2](../people/MASTER.md)). No method is chosen automatically from the occupational role. A role change can prompt an authorized new agreement but must not rewrite historical approval.
- **Correct person:** approved compensation belongs to a Person through tenant-scoped `person_id`. The 24-character UUID-derived `people.user_id` and name provide additional checks/display at approval; they must not substitute for the database relationship or be compared only to values read from the very same record. **Employee number is assigned at final approval and must never be required before it.**
- **How Payroll uses approved terms (future module):** Payroll consumes the applicable HR-approved compensation method and rate/parameters to calculate payment (for example, approved hours × hourly rate or approved miles × mileage rate). People & HR owns approval of later effective-dated terms through People. The **approved application and compensation snapshot stay locked as historical evidence**.
- **Preserve:** existing calculations, rates, effective-dated history (no overlap, past dates not rewritten).
- **Compensation & agreements on the Person (owner 2026-12-03):** not one record HR keeps editing — the People profile lists the **current** agreement, **upcoming** signed agreements and **previous** (closed) ones, each with its effective dates and rates. Payroll uses the agreement that applies to each work period.
- **How the screen decides its fields (code design, owner 2026-12-03):** by independent factors — occupational role (driving pay: mileage, detention, stop pay), employment relationship (employee rules, source deductions, vacation), payment recipient (person or corporation), compensation method, jurisdiction, company policy. The screen still shows the three driver types; this is how it is built, not three separate compensation systems.
- **Effective date of a change after hiring (owner 2026-12-02):** when HR changes a person's compensation in People, **HR picks the effective date**. The earliest allowed date is **the day after the last pay run** (paid or only processed); anything earlier is closed and never recalculated. An amount missed in a closed period is paid as a **one-time adjustment on the next pay**. The old terms stay as history, and a new agreement goes out to sign (§3F). The compensation section is the same one used at hiring (Combined: Onboarding Step 5; Segmented: People → New hire); Combined/Segmented stays as it is (owner 2026-12-02).
- **Storage (owner 2026-11-20): `pc01` activated.** `payees` and `compensation_profiles` exist on demo (revision `pc01_payee_compensation`, re-parented on `pp01a`, applied 2026-11-20). Lookup is by `payees.person_id` with no Driver-row prerequisite; the payee's worker type follows `people.employment_relationship_type` (`employee` → `EMPLOYEE`, `driver_inc` → `DRIVER_INC`, `owner_operator` → `OWNER_OPERATOR`); `payee_type` is `DRIVER` for every payee until the payroll database design names the other kinds. Legacy `pay_profiles` (driver-keyed) is not the target. A company database that has not been migrated keeps the fail-safe (reads empty, writes refused, approval not blocked).
- **Requirements carried into the payroll design:** person_id-keyed lookup (one active compensation per person per tenant), no Driver-row prerequisite, admin-chosen worker/pay type, identity check (UUID + name), same tables for Onboarding and People.

---


### Post-hire pay changes: a routine raise (owner 2026-12-12, [instruction](../owner_instructions/2026-12-12-post-hire-raise-simple.md); built, Demo-tested)

- After hiring, pay is changed only in the Person's People compensation profile (`PATCH /people/{id}/compensation-setup`, tenant admin as today). The onboarding application and the signed hiring agreement are permanent records and are never changed.
- A routine raise needs **no new agreement, no signature and no approval stage**. The admin enters the new rate and picks the **effective date**.
- The change is a new effective-dated `compensation_profiles` version: the previous version is closed the day before and keeps its rate; versions never overlap; past dates are refused. Payroll uses the version that covers the work date (`pay_calc.agreement_for_work_dates`).
- **A version that a signed agreement was applied to (`compensation_agreements.applied_profile_id`) or that a pay statement was calculated from is never edited in place**, not even on its own start date: the change is refused with "choose a later effective date". A version that nothing uses, starting the same day, may still be corrected in place.
- When the rate itself changes, the person gets an email: previous rate, new rate, effective date ("Your new rate will automatically apply to eligible work performed from the effective date."). A failed or impossible email (no address) never undoes the change; the outcome is one audit row, `compensation_change_notice`. The admin who made the change is in the existing People audit row (`people_compensation_patch`).
- **A raise must start on the first day of a pay period** (owner 2026-12-12), because Payroll refuses to draft one statement whose work falls under two versions. Weekly and bi-weekly periods are Monday-to-Sunday weeks counted from the Monday of the start date; monthly periods are calendar months; semi-monthly has no defined periods, so it is not checked. A date inside a period is refused (409) and the message lists the next three period starts. The check applies when the schedule is known.
- The new version's `agreed_terms` carries the new rate keys (`method`, rate, currency, frequency; per-mile-only keys dropped when the method changes); the schedule, deductions and escrow keys Payroll reads are kept as agreed. The version it replaces is never touched.
- Effective dates ("not in the past", "today") are the company's date (its timezone), not UTC.

## 3B. Owner-operator deduction agreement at hiring (owner design, 2026-11-20; **NOT BUILT**)

**Purpose:** In the final-approval setup (Combined: Onboarding Configure; Segmented: People → New hire), show a compact owner-operator deduction agreement beneath employment and compensation. Keep independent concepts separate: application type, occupational role, employment relationship, compensation method/rate, fee responsibility, charge schedule, and actual Payroll/Settlement deduction. This section records owner-requested UI/rules; it does **not** authorize implementation, create deductions, or claim a calculator exists. No automatic rates, payer defaults, or charges.

| # | Charge / setup | Owner-requested terms | Open boundary |
|---|---|---|---|
| 1 | **Company Commission (%)** | One agreed percentage **the company keeps** of the load's **customer rate**; e.g. Company Commission 10% = 90% payable to owner-operator before other approved deductions. The existing `percent_rate` stores the opposite (% paid), so the conversion must be explicit when built. | Do not separately charge `dispatch_fee_*`, "company fee", or any duplicate commission. This is a compensation term, **not** a separate deduction line. |
| 2 | Fuel and DEF | Keep transaction-based eligible charges. Fuel pricing must follow the previously approved four owner-operator fuel options in Fuel MASTER §3.C, Fleet responsibility, and source evidence. | Do not automatically apply a fuel discount to DEF without an explicit validated rule. Fuel/DEF transaction period is not necessarily the settlement period. |
| 3 | Tolls | **Who pays: Company or Owner-Operator** — chosen and saved at final hiring approval; **no amount at hiring**. **Owner-Operator:** actual verified Toll-module charges flow to Payroll for deduction on that person's agreed pay cycle. **Company:** company expense; no owner-operator deduction or extra action on this Onboarding screen. | Toll owns the source transaction and Payroll owns the deduction. No automatic payment/settlement calculation in Onboarding; the downstream interface remains unbuilt. |
| 4 | Insurance (special case) | Amount, **period** and **due date** picked at hiring. **Period: per month (default) or per year — no quarterly insurance** (owner 2026-11-20; second default in compensation setup). **Monthly:** insurance is paid in advance, so the **whole amount is taken once a month on the last pay on or before the due day**; the other pays take $0 for this line (biweekly: one pay $0, the other the full amount — owner: "most common practice"). The admin may instead choose **split across pays** (§3C): any option is allowed **as long as the monthly / yearly total comes out exact** (owner). **Yearly premium:** spread over **every pay of the year** — amount ÷ pays per year (52 / 26 / 24 / 12), cents on the last pay; year total exact. **Several insurances** = several lines, each its own expense type (e.g. Insurance – Cargo, Insurance – Physical damage) with its own amount and due day (§3G). | No preselected amount. |
| 5 | ELD | Ask Company or Owner. If Owner: enter the **amount and period** (e.g. $45 per month); deducted per **§3C**. | No default amount or duplicate device fee. |
| 6 | Trailer rent | Include a trailer-rent agreement line. | Rent terms are set in the **Fleet** page when Fleet is designed (not this build). Leave out of this screen until then. |
| 7 | Plates and permits | Ask **Company or Owner** only — **no amount at hiring** (owner 2026-11-20). If Owner: the **actual yearly plate charge** is deducted once, on the first pay after it is billed. | Company-paid is not an owner deduction. |
| 8 | IFTA | At hiring **choose only the payer: Company or Owner-Operator**. No amount or calculation here. If Owner-Operator, Payroll handles the actual quarterly IFTA charge once known after filing; if Company, the company handles its liability and **there is no O/O deduction**. | IFTA source/filing and any settlement calculations belong to the appropriate operational/Payroll module, not Onboarding. |
| 9 | Parking | Ask **Company or Owner**. If Owner: enter the **amount and period** (e.g. $250 per month); deducted per **§3C**. | Company-paid is not an owner deduction. |
| 10 | Cash advance | **Do not include** cash advances in this owner-operator hiring deduction form. | This does **not** delete or change existing Fuel cash-advance evidence and separate settlement processing. |
| 11 | Escrow / reserve | **Any kind of driver** — owner-operators **and company drivers** (for company drivers it works like an insurance-deductible reserve, though not called that) (owner 2026-11-20). Switch: **No escrow / Escrow** — the company decides per hire. If Escrow: **total amount to hold** and the **amount and the period it covers** (e.g. $400 per month); taken on the person's pay frequency per **§3C**; stops when the total is reached. | **Kept simple for now (owner 2026-11-20):** no interest or release rules yet; held balance is returned on the final settlement. |
| 12 | Hired-driver pay cost on an owner-operated truck | **Defer UI and calculation design** for this deduction. Same later item: **one corporation with several people or trucks** (the corporation paid is not always the person driving) (owner 2026-12-03). | Existing owner-approved financial-responsibility target in §1 and §2 remains; its implementation and billing flow come later. |
| 13 | Other expenses | Added as **new expense types** (§3G) — name + how it is charged — without a migration. | No catch-all auto-charge or unapproved default deduction. |

**UI shape:** A Company/Owner payer switch per line; for recurring bills (insurance, ELD, parking, escrow) the amount, **currency** (§3H) and period (§3C); tolls, plates and IFTA take **no amount at hiring** (actual charges); no frequency per line; no large setup cards. Show the deduction table for every owner-operator: **the same deductions apply whether he is paid per mile or by commission** (owner 2026-11-20). Not shown for company hires. "Company" means no owner-operator deduction for that item. Show effective dates/audit and a locked approved application snapshot; subsequent authorized changes belong to the Person's effective-dated setup in People, not edits to Onboarding history. **These are target design requirements, not existing endpoints/tables.** Billing frequency is not permission to deduct without an eligible amount and supporting source.

**Onboarding boundary (owner decision 2026-11-21):** Collect and approve agreed terms only — employment kind, pay method/rate, **Company Commission (%)** where selected, pay schedule, payer choices, recurring amounts, fuel option, escrow and signatures. Do not calculate a pay slip, a negative balance, carry-forward, IFTA liability or actual Toll deductions here. Toll payer is **resolved by the approved hiring agreement**; Company-paid items do not become O/O deductions. Actual Toll/IFTA charges and settlement exceptions are Payroll concerns. Trailer rent and hired-driver-cost UI remain deferred. Preserve the source and finalized-period controls in §2 and Fuel MASTER.

---

## 3C. Recurring deduction schedule (owner decision 2026-11-20; **NOT BUILT**)

> **Basic build (2026-12-06, Demo):** `app/services/pay_schedule.py` + `pay_runs.py` implement the rules below for the pay-run draft: paydays (3D weekly/biweekly formula, hold, weekend/Ontario-holiday to the business day before, semi-monthly/monthly dates), monthly parts by pay date, insurance (once / split / yearly), quarterly-yearly bills, escrow to its total, shortfall carry-forward in the original currency, conversion at the pay run's typed rate. **Not built:** plates/IFTA actual charges (no source), employee payday company setting (employee statements show no payday), employee escrow, overtime, vacation, source deductions, the release of escrow on the final settlement, US holidays (weekends only). Tests: `tests/test_pay_schedule.py`, `tests/test_pay_calc.py`; Demo chains: `scenario/dispatch_pay_chain.py`, `scenario/carry_forward_chain.py`.

**Purpose (future Payroll behavior, not an Onboarding payslip):** one rule for turning an agreed recurring charge (insurance, ELD, parking, escrow, …) into the deductions taken from each pay. Applies to every recurring line in §3B. Transaction-based charges (fuel, DEF, tolls) are not recurring and follow §2 / Fuel MASTER.

**What each recurring deduction stores**
- **Amount**, its **currency** (set in the agreement at hiring, §3H) and the **period it covers**: **per month, per quarter or per year only** (owner 2026-11-20: no "per week" / "per 2 weeks" bills). Quarterly and yearly bills also store their **due date**.
- **No frequency per line (owner 2026-11-20, supersedes "chosen per deduction line"):** every deduction is taken on the **person's pay frequency**, chosen once in compensation setup (weekly, biweekly, semi-monthly, monthly — `SettlementFrequency`, no default). A deduction can never be taken more often than the person is paid.

**Rule — "fixed amount, skip the extra pay" (locked for every-2-weeks pay)**

Recurring bills entered at hiring: ELD, parking, escrow (§3B). **Insurance has its own timing rules (§3B row 4)** and does not use the split rule unless the admin picks "split across pays". Tolls, plates and IFTA are **actual charges** with no amount at hiring (§3B rows 3, 7, 8).
1. **Quarterly and yearly bills** (e.g. IFTA, plates): the **whole amount is charged once**, on the **first pay dated on or after the due date** (owner 2026-11-20). No split.
2. **Monthly bills:** if the person is paid monthly, take the amount on the first pay of the month. If paid more often, split it into equal parts by the **standard number of pays in a month** and take one part per pay, in pay-date order. Pays beyond the standard count in that month take **nothing** for this line.

| Person's pay frequency | Parts per month | Example: $1,500 per month | Extra pay |
|---|---|---|---|
| Every 2 weeks (26 pays/yr) | 2 | $750 on the 1st and 2nd pay dated in the month | 3rd pay in the month: $0 (twice a year) → 24 × $750 = $18,000 |
| Weekly (52 pays/yr) | 4 | $375 on the first four pays dated in the month | 5th pay in the month: $0 |
| Twice a month (1st and 15th, 24 pays/yr) | 2 | $750 every pay | none |
| Monthly | 1 | $1,500 on the first pay dated in the month | none |

3. **Which month a pay belongs to** is decided by its **pay date** (settlement date), not by the work period it covers.
4. **Cents:** money is Decimal. Each part is rounded to the cent; any remainder goes on the **last part of that month**, so each month totals exactly the agreed amount (e.g. $1,234.57 weekly → $308.64, $308.64, $308.64, $308.65).
5. The deduction line shows the **same amount every pay** (except the last-part cent adjustment). The settlement shows the skipped pay as no charge for that line, never as a negative or catch-up.

6. **First and last month of an agreement (owner 2026-11-20):** take **only the parts whose pay dates fall inside the agreement**. Example: starts mid-month with one biweekly pay left that month → $750 that month, not $1,500.

**Boundary:** These are schedule **terms** recorded in Onboarding. Whether a later settlement is negative, has insufficient earnings, or carries a balance forward is solely a **Payroll execution** concern — never an Onboarding approval conflict.

**Rejected (owner 2026-11-20):** (A) spreading the yearly total over every pay ($18,000 ÷ 26 = $692.31) — does not match the monthly bill; (B) changing the per-pay amount by how many pays fall in the month ($750 or $500) — a moving number looks like an error to the owner-operator (industry practice: recurring deductions are the same number every time).

**Open before implementation**
- None. Weekly confirmed (owner 2026-11-20): the yearly total must always come out exact — $1,500 per month weekly = $375 × 4 per month, 5th pay $0 → 48 × $375 = $18,000.

---

## 3D. Pay schedule, payday and hold (owner decision 2026-11-20; **NOT BUILT**)

> Basic build: see the note under 3C.

Pay frequency and hold are set by the final hiring approver in compensation setup, per person, next to the pay method. Every pay and every deduction (§3C) follows it.

**Schedule and cutoff authority (owner clarification):** People & HR owns the person's approved employment and compensation terms. Company settings define applicable company policies, including the employee payday and biweekly cycle described below. Payroll applies the effective terms and policies to derive pay periods, cutoff timing, payday and hold when it executes settlements. Changes to individual terms go through authorized, effective-dated People & HR approval. Company-wide payday and cycle configuration and the deduction cutoff mechanics remain target design.

**Hire date and start date (owner 2026-11-20):** both are captured in compensation setup. **Hire date** = the day the hire is agreed. **Start date** = the first day of work; pay periods, the first payday and vacation-pay anniversaries (§3E) count from the start date. Both are **mandatory at Approve, not at Save**: the admin can save partial setup and come back; Approve checks everything and refuses with the missing fields listed ([Onboarding MASTER](../application_onboarding/MASTER.md)).

**Payday**
- **Weekly and biweekly — payday weekday (one of M T W T F S S; owner 2026-11-20):**
  - **Company employees:** one **company setting** in the admin/configuration page, the same for every employee; shown read-only on the hiring screen. (Settings page not built — TODO.md.)
  - **Owner-operators:** the admin picks the weekday per person at hiring (Onboarding) or in People/HR. No default.
  - The first payday is **calculated**, never typed.
- **Biweekly cycle (which weeks):** target is one company default set in the admin/configuration page (TODO.md). **Until that page exists:** the cycle starts from each person's start date, as designed.
- **Semi-monthly:** the admin sets **two dates** in the month (e.g. 1st and 16th). **Monthly:** **one date** (e.g. last day).

**Hold (pay in arrears)**
- The admin picks **No hold, 1 week or 2 weeks** — the **same list for every pay frequency**, semi-monthly and monthly included (owner 2026-11-20). **Default: 1 week** (owner decision; the only default in compensation setup). Weekly staff (dispatchers, office) usually 1 week; drivers on biweekly 1 or 2 weeks, admin decides.
- **Leaving:** held pay is always paid on the **final settlement**, never lost. Hold is not escrow (§3B row 11 has its own release rules).

**Formula — weekly and biweekly**
1. Work weeks run **Monday to Sunday**. The first pay period starts on the **Monday of the start date's week** (owner 2026-11-20); he is paid only for the days he worked. The hire date is not used.
2. Period length: weekly = 1 week, biweekly = 2 weeks; each period starts the day after the previous one ends.
3. **Payday of a period = the chosen weekday in the period's last week (Mon–Sun) + the hold** (Friday payday, 1-week hold = the Friday of the week after the period ends; Monday payday, 1-week hold = the Monday right after the period ends).

| Start Mon Nov 23, 2026 · Friday payday | Period | No hold | 1 week hold | 2 weeks hold |
|---|---|---|---|---|
| Weekly | Nov 23 – Nov 29 | Fri Nov 27 | **Fri Dec 4** | Fri Dec 11 |
| Biweekly | Nov 23 – Dec 6 | Fri Dec 4 | **Fri Dec 11** | Fri Dec 18 |

4. **Holiday or weekend payday → the business day before** (owner 2026-11-20; e.g. Fri Dec 25 → Thu Dec 24). Semi-monthly and monthly dates follow the same rule.

**Later (not this build):** company pay settings page — payday weekday for employees and the biweekly company cycle (TODO.md).

---

## 3E. Company employees: source deductions, vacation pay, overtime (owner 2026-11-20; design, **NOT BUILT**)

**Applies to Company hires (employees) only.** An employee is an employee regardless of occupational role. **Owner-Operators** use their separate agreement; employee source-deduction/vacation/overtime fields do not appear for them. Staffing and Contractor are **not choices on the current Onboarding compensation screen**. **Escrow** (§3B row 11) is the one deduction that can also apply to company drivers: No escrow / Escrow, company decides. **Distances are always miles** (owner 2026-11-20). **Per-mile pay counts the Trip's saved miles** (owner 2026-12-06, supersedes "backend configuration"): miles come from **Geoapify** (car route), using the method the company picks in **Settings** — **city to city**, **ZIP/postal code to ZIP/postal code**, or **full address to address** (code `MileSource`). A setting change applies to new Trips only; saved miles are never recalculated. Payroll reads only the saved miles and never calls a map provider. The hiring screen keeps the label **"Google miles"** (industry term, label only — never the Google API); Payroll and pay statements say **"Miles"**. Full rule: [Load MASTER §0.8A](../load_trip/MASTER.md).

### Source deductions (Canada, CRA)
- **Employee deductions every pay:** CPP (+ CPP2 above the first earnings ceiling), EI premium, federal income tax, provincial income tax (province of employment).
- **Employer cost every pay:** CPP employer contribution (equal to the employee's) and EI employer premium (1.4 × the employee's).
- **Formula source:** CRA *Payroll Deductions Formulas* (T4127) for the **year of the pay date** and the **pay frequency** (weekly 52, biweekly 26, semi-monthly 24, monthly 12 periods).
- **Rates are data, never code:** yearly table per year (and province) holding CPP/CPP2/EI rates and maximums, tax brackets and basic personal amounts; updated when CRA publishes (January, and mid-year if CRA reissues).
- **Collected at hire (compensation step, employees only):** province of employment; CPP-exempt and EI-exempt flags (with reason). SIN comes from the application. **TD1 federal and provincial claim amounts (basic personal amount, dependants) and any extra tax per pay come from the person's own TD1 forms, sent with the offer (hiring stage 3) as a web page or PDF; no TD1 returned = basic personal amount — not typed by the admin** (owner 2026-12-02; Onboarding MASTER §1.0).
- **Taxable pay** = gross pay including overtime and any vacation pay paid out in that pay.
- Every amount is a separate line on the pay statement. CRA remittance (PD7A), T4 slips and year-end are **Payroll module** work.

### Vacation pay
- **How others do it:** Canadian payroll pays vacation as a **% of gross wages**; Frappe tracks vacation time as Leave (leave type, allocation, earned leave, encashment). TruckERP: % of wages now; vacation **time** off is a later Time-off module.
- **Admin sets the % at hire.** The screen shows the **legal minimum** and refuses less: Ontario 4% (under 5 years), 6% (5 years+); federally regulated (Canada Labour Code): 4%, 6% after 5 years, 8% after 10 years. The % rises automatically on the anniversary when the law requires it.
- **Method (admin picks, no default):** **Accrue** — vacation pay is banked each pay and paid when vacation is taken or on request; the balance shows on the pay statement; or **Pay every pay** — added as its own line on each pay (needs the employee's written agreement, see §3F).
- **Leaving:** any unpaid vacation pay is paid on the final pay.

### Overtime
- **Admin picks at hire:** No overtime / after **40**, **44**, **50** or **60** hours per week. **Rate: 1.5×** the regular rate.
- **Legal reminders shown next to the choice:** Ontario general 44 h; local cartage drivers 50 h; highway transport drivers 60 h, counting only hours directly responsible for the truck; federally regulated highway drivers 60 h. The admin may pick a **lower** threshold (more generous); a higher one than the law allows is refused.
- **Week:** Monday–Sunday (same as §3D). **Hours source (owner 2026-12-04, [record](../owner_instructions/2026-12-04-dispatch-clock-eld-for-audit.md)):** a city driver's hours come from the **clock dispatch starts** at check-in (dispatch has the authority). Other staff from timesheets (later).
- **POD and pay (owner 2026-12-04, [record](../owner_instructions/2026-12-04-pod-and-pay.md)):** **Company drivers and Driver Inc. have nothing to do with the POD: they work, they get paid.** For an **owner-operator on commission the POD plays a major role.** **Owner later the same day ([record](../owner_instructions/2026-12-04-pay-rules-and-dispatch-focus.md)):** company drivers working on miles are paid **once the Trip is done**, on the scheduled pay cycle, and bear no fuel, toll, late or other charge beyond the agreed deductions. **Owner-operators are paid once the POD is cleared and the company has been paid**, usually one or two weeks behind. HR sets the rules and Payroll implements them.
- **Formula (hourly):** overtime pay = (hours − threshold) × hourly rate × 1.5.
- **Per-mile and salary employees:** overtime is still owed; how the regular rate is worked out is decided in the **Payroll module** (not this build).
- **Detention and stop pay:** rates agreed at hire for drivers (all three driver types); calculation is designed in the **Payroll module**. **No layover — overtime is used instead** (owner 2026-12-02).

---

## 3F. Signed compensation agreement (owner 2026-11-20; **NOT BUILT** — see TODO.md)

> **Architecture (2026-12-07):** business rules approved, schema proposed and not built: one agreement record and signing engine for hire and later compensation changes (applied through `compensation_profiles`), bank details and official TD1 forms stored independently of any agreement, ReportLab for PDF generation (Payroll statements are not redesigned). See Onboarding MASTER §7.

- When HR clicks **Send offer** (hiring stage 3, Onboarding MASTER §1.0) TruckERP generates a **PDF of the compensation for that application/job**: pay method and rates, pay frequency, payday and hold, every deduction with amount and period, fuel option, escrow, and for employees vacation pay, overtime and source-deduction claims.
- A **link is sent to the person to sign digitally**, together with the TD1 and bank forms. These are **three separate documents** on one page: the agreement, the tax forms, the direct deposit form. **Changing bank details never needs a new agreement; changing compensation always does** (owner 2026-12-03). **The signature is required before the final approval** (owner 2026-12-02). The signed PDF is stored with the application and, at final approval, on the Person (People documents).
- **Cash advances are not part of this agreement** (owner 2026-11-20): the driver takes them on the fuel card (e.g. at the Love's pump), they arrive as fuel-card transactions, and Payroll deducts them — handled by **Fuel and Payroll** (Fuel MASTER; §2).
- This signed PDF is the **written authorization** the law requires before deductions from an employee's wages, and the written lease/agreement for an owner-operator.
- ~~Deductions start right away, even before the person signs (owner 2026-11-20).~~ **Superseded 2026-12-02:** the agreement is signed before the final approval, so deductions always have a signed authorization.
- **Terms change later** (in People): a **new PDF** is generated and sent to sign; earlier signed versions stay in history.

---

## 3G. Expense types — new expense lines without a migration (owner 2026-11-20; **NOT BUILT** — see TODO.md)

- **One pay item list (owner 2026-12-02):** the list covers **earnings and deductions** (as in Odoo salary rules / Frappe salary components), not deductions only. Each item is marked earning or deduction; each person's agreement picks items from it. Earnings examples: base pay, overtime, vacation pay, stat holiday pay, bonus, detention, stop pay. Employee deductions: CPP, EI, income tax, garnishment. Employer share (CPP, EI) is kept separate and is not taken from pay. The rules below apply to the whole list.

- **A new expense is data, never a new column.** Two tables, created **once**:
  1. **Expense types** (per company): name, **how it is charged**, active, locked (system types).
  2. **Person deductions** (one row per line on a person's agreement): person/payee, expense type, who pays (Company / Owner-operator), amount, currency (§3H), period, due date or due day, once-or-split, escrow total, effective dates.
- **How it is charged** is a fixed short list, each with its math already in code: **monthly bill** (§3C), **insurance rule** (§3B row 4), **escrow** (§3B row 11), **actual charge** (tolls, plates, IFTA — §3B rows 3, 7, 8). A new type only **reuses** one of these → no migration, no code change. Only a brand-new way of charging needs code.
- **System types (locked):** insurance, ELD, parking, escrow, tolls, plates, IFTA, fuel. Companies add their own (e.g. Phone, Insurance – Cargo).
- **Where new types are created (owner 2026-11-20):** in company settings **and** right on the compensation screen ("+ Add expense line" → pick a type or "+ New type": name + how it is charged).
- Several insurances = several lines of different insurance types.
- **Delivery charge (owner 2026-12-06; NOT BUILT):** future expense type for a pickup or delivery the company did for an owner-operator on his Load (§1). Charged to that owner-operator, linked to the Trip/Load; amount and how it is charged to be decided when built.
- The agreement PDF (§3F) and the pay statement list whatever lines the person has.

---

## 3G-1. Charges added by Payroll, with balances (owner 2026-12-10, [record](../owner_instructions/2026-12-10-payroll-expenses-and-cash-advance.md); **BUILT 2026-12-10, on Demo**)

> Tables `pay_charge_types`, `pay_charges`, `pay_statement_lines.charge_id` (migration `pc02_pay_charges`); `app/services/pay_charges.py`; screen Pay runs → Charges. Instalments are taken by a pay run that is not voided (there is no finalize step yet), only from pay left in the charge's currency (no conversion), and only for Persons the run includes (those with a completed Trip). Not built: paying back money wrongly taken.

- Payroll can charge a Person for anything, at any time: cash advance, lost key, lost phone, long-distance phone bill, hotel, car rental, accident deductible, and so on. The list is open: **a new kind of charge is a new row, never a new column**.
- Three lists: (1) **expense types** (§3G); (2) **one row per charge** on a Person: type, total, amount per pay; (3) **one row per amount actually taken** on a pay statement, linked to its charge.
- **Paid** and **balance left** are calculated from list 3, never typed. A charge can be taken at once or in instalments (e.g. a $5,000 accident deductible) and stops when the balance is zero. If a pay is too small, the rest stays owing.
- Cash advance is added by Payroll, not on the hiring form.

---

## 3H. Pay currency and conversion (owner 2026-12-05, [record](../owner_instructions/2026-12-06-owner-operator-pay-currency-answers.md); **NOT BUILT**)

**Company currency**
- The company's currency is its country's currency (CAD for a Canadian company, USD for a US company).
- **No silent USD default.** The owner must confirm the company currency **before the first pay run**.

**Currency of earnings**

| Who | Paid in |
|---|---|
| Company employees (hourly, per mile, salary) | Company currency |
| Driver Inc. | Company currency |
| Owner-operator, **per mile** (power only, no trailer) | Company currency, whatever the broker paid |
| Owner-operator, **Company Commission (%)** | **Each load's currency** (broker rate and customer rate are always the same currency: [Load MASTER §0.5](../load_trip/MASTER.md)) |
| Driver hired by an owner-operator | Company currency |

**Drivers** (company, or hired by an owner-operator) see only their miles/hours and pay in the company currency — **never currencies, conversions or rates**.

**Owner-operator settlement** (whether or not the owner-operator drives)
1. Each charge keeps its own currency and is **taken from earnings in the same currency first**. It is converted only for the shortfall, from the other currency's balance.
2. Conversion works **both ways**: a USD charge against CAD earnings, and a CAD charge against USD earnings.
3. The cost of a hired driver is converted against the truck owner's balance **only on the owner-operator's statement**, the same as fuel and tolls.
4. Two positive balances are paid as **two payments, one USD and one CAD**, with no conversion.
5. A shortfall carried to the next settlement (§2) **stays in its original currency** and is converted only when it is actually taken from the other currency, at **that** pay run's rate.
6. Agreement lines (insurance, ELD, parking, escrow) each get their **currency in the agreement at hiring** (§3B).

**Exchange rate**
- The **company's own bank rate**, **typed in by payroll on each pay run**, saved with that pay run and **never recalculated**. No bank spread is added: it is the bank's real rate.
- The statement **does not show the rate**. It shows each converted charge in both currencies, e.g. `Tolls USD 359.25 = CAD 502.95`.

---

## 3I. Payroll emails (owner 2026-12-12: approved as the starting base; **NOT BUILT**)

Mockup: TD1 request [`../payroll/email_payroll_td1_request.html`](../payroll/email_payroll_td1_request.html). Layout, safety and wording rules for every HR and Payroll email are in [Onboarding MASTER §8](../application_onboarding/MASTER.md) (one source; not repeated here). Payroll emails: TD1 request, direct deposit request, pay statement ready, pay rate change notice. They are sent from the company mailbox resolved for Payroll (the Payroll override if set, otherwise the master), with the From name "Employee Name | Company Name" (company name only if automated). No SIN, bank details or pay amounts in any email body. Exceptions (owner 2026-12-12): the pay rate change notice shows the previous rate, new rate and effective date (see §3A); and **the settlement statement is sent as a PDF attachment, not link-only (owner O-1)**: each employee receives only their own settlement, Payroll owns the original PDF and the email service stores no copy. TD1, SIN and banking requests stay secure-link only. If no verified mailbox exists, payroll work continues and a secure link can be copied for manual sharing (O-3).

**Email Delivery — Action Required (owner O-8, revised 2026-12-12; mandatory acceptance criterion; NOT BUILT).** Design: `docs/email/IMPLEMENTATION_PLAN_A-F.md` (A.4, A.8, phase 14, tests E.11) and `docs/email/TruckERP_Email_Architecture_Complete.md` §54–§55.
- The Payroll dashboard has a persistent list titled "Email Delivery — Action Required" with every unresolved **failed, uncertain, blocked and required-but-unsent** payroll email (settlement statements, and the other emails the owner names as required).
- The list survives logout, payroll-period closure and employee absence: it is not tied to a session, a period or a person. Any authorized employee can resolve an item.
- From an item the employee can: open the original settlement; read the failure reason; see the **current** recipient address from People; and **resend the original PDF without recalculating or reopening payroll**.
- A successful resend resolves the item and removes it from the list. The complete original history (the first request, its recipient and every attempt) is kept unchanged; the resend is recorded as its own linked record.
- An uncertain outcome is never resent automatically.
- **Email stays mandatory (owner N-4, 2026-12-12).** Printing a statement, handing it over, or putting it in the driver's box with the paycheque does **not** satisfy the email requirement: the email still goes out for the record. An item stays actionable until a send is accepted. There is no manual dismissal and no "handled by hand" action.
- **Report Not Delivered (owner N-6).** In the sending history an authorised employee can report that an accepted email did not arrive (reason, reporter and time recorded). The item returns to the Action Required list, the original provider-acceptance record is kept, and Resend uses the **current** address from People. A successful resend resolves the item.
- **Payroll owns its correspondence (owner N-5).** Payroll decides which of its communications are required, who sends and when, and fixes failures. Required versus manual/automatic sending are separate settings. The unified Email Service only executes and records; it owns no payroll workflow. Payroll mail is sent from the Payroll mailbox (override, else master) with the acting employee as the visible sender.
- **Retention (owner N-7).** Payroll records and their email history are kept at least seven years, longer where the law requires. Contact-address history reuses the append-only `audit_events` trail; no second history table.
- **Source of status is the unified Email Service only.** Payroll has no email tracking table and no copy of the PDF (Payroll owns it).
- Existing RBAC applies. The same list and component are built for reuse by HR, Dispatch, Accounting and other departments.

## 4. Code today (checked 2026-10-24, models re-checked 2026-11-16)

- **Entry-driven:** `pay_periods`, `pay_entries` (types `MILES`, `HOURS`, `GROSS`, `ADJUSTMENT`, `DEDUCTION`; amount or quantity × rate), `pay_runs` / `pay_run_items` (`app/routers/payroll.py`, `app/routers/pay_runs.py`).
- **Code today, not the approved future commission formula:** No pay is computed from `loads.rate` or `loads.customer_rate`. Load link is only optional metadata (`reference_code` matching a load id); `GET /payroll/loads/{id}/settlement` sums posted lines.
- **Existing implementation only (not approved new compensation choices): Two rate systems (both superseded by §3A — one model, payroll tables first):** modern `payees` + `compensation_profiles` (`gross_calc_type`: CPM, PERCENT_REVENUE, FLAT_PER_LOAD, HOURLY, SALARY, HYBRID; `percent_rate` is a fraction 0–1; `cpm_loaded` > 0, `cpm_empty` ≥ 0; effective-dated versions, never overlapping, past dates not rewritten; `dispatch_fee_basis` default `GROSS`, no calculator for other values) and legacy `pay_profiles` (per_mile / hourly / percentage / salary, read-only).
- `DEDUCTION` entries are stored positive and become negative signed lines in a run. A driver gets a payee only when classified (`employee` → employee, `driver_inc` → Driver Inc., `owner_operator` → owner-operator); otherwise generation stops with `PAYRUN_PAYEE_CLASSIFICATION_REQUIRED`. A finalized run cannot be regenerated; finalize stores totals only (no per-load rate snapshot).
- Fuel has settlement-candidate fields; tolls, ELD, escrow and charge rules are **not** rolled into pay runs.
- Pay tables still key on `driver_id` (legacy `drivers`) until the People Payroll checkpoint (People MASTER §5).
- **Stop-gate:** installed tenant DBs had `pay_run_items` columns that differ from the ORM (old `driver_id` / `entry_type` / `amount`) and no `pay_documents` table; pay-run generation cannot run there until a reviewed migration exists. Re-verify before any payroll work.
