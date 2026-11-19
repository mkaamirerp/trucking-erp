# Fuel / Fuel Card — MASTER

> **DRIVER IS A ROLE, NOT A PERSON.** Everyone is a Person (`people`); driver, dispatcher, mechanic, HR and the rest are roles (`person_roles`). Never write "driver application", "driver approval", "driver compensation" or "driver person" for something every Person has: say person, and mention the role only as an attribute. (Owner rule; see `AGENTS.md` and `docs/people/MASTER.md` §1.)

**Status:** Code-reconciled architecture and open work. Reviewed on `people-slice-1` on 2026-11-15. **Not Gold.** "Implemented" below means present in repository code, not confirmed deployed or fully hardened. **One Fuel business module**; no provider-specific post-Process application. Code, migrations, configuration, financial records and deployment are unchanged by this documentation consolidation.

## 1. Essential architecture

**One controlled funnel:** provider/source acquisition (PDF/CSV/API/SFTP/manual) → approved provider/profile → one Fuel orchestration boundary with provider-specific extraction helpers → temporary native staging and original evidence → review/effective corrections → provider-specific source money controls → **Process** → canonical `fuel_source_batches`, `fuel_source_controls`, `fuel_transactions` → one shared operational, classification, historical resolution and financial-responsibility pipeline → downstream payroll/accounting **consumption**, not posting during Fuel Process.

- **Provider wall:** BVD and Nationwide source labels, documents and extraction remain provider-native; after Process, canonical field definitions, processed history, search, dashboard, financial classification, settlement candidacy and shared operational UI must not fork by provider. New providers add an adapter/profile, not a parallel Fuel application.
- **Three independent clocks:** provider invoice/statement period; Fuel accepted Process time (`fuel_source_batches.finalized_at` for newly staged canonical batches); company settlement/payroll period. One must never be substituted for another.
- **Evidence versus interpretation:** original file/API payload is immutable. Machine-extracted staging rows can be reviewed and corrected. Process commits accepted/effective values to the permanent provider-native and canonical records; it never overwrites the original file. Post-Process corrections require audited/controlled events, not silent financial history mutation.
- **Tenant and money isolation:** all operational Fuel data belongs in its own tenant database/storage. Provider profiles and money calculations must be deterministic and backend-authoritative; use Decimal, maintain explicit currency and unit of measure, never guess ambiguous evidence or let AI decide financial amounts.
- **Process is not payroll:** Fuel may determine category, financial responsibility, derived O/O amount and deduction candidacy. It does not generate settlement lines, disburse payments or post accounting entries within Process.

## 2. Done in code — concise feature definitions

| Area | Implemented code-level definition |
|---|---|
| Provider catalog and connections | Backend-owned provider catalog and tenant connection records, configuration and credential-handling endpoints; connection **Test** and **Sync** explicitly return adapter-not-implemented, not successful live integrations |
| BVD source path | Digital PDF extraction → 24h temporary staging → reviewed/corrected effective rows → source-money and duplicate gates → Process creates permanent BVD evidence and FINALIZED canonical batch/transactions/controls; retry/idempotency paths exist |
| Nationwide source path | Provider-native PDF extraction, staging, corrections, reconciliation, Process and canonical projection using its distinct source columns, currencies and controls |
| Canonical Fuel | Shared source batches, transactions and controls with provider identity, source-row lineage, amount/currency, classification and financial fields |
| Generic review and reconciliation | Source review queue, corrections and deterministic control-total reconciliation endpoints; these generic endpoints coexist with staged BVD/Nationwide-specific flows |
| Manual entry | Direct entry or receipt-assisted draft, edit, validate, Process to canonical and discard; receipt extraction is not permission for AI to approve posting |
| Duplicate checks | BVD/Nationwide document identity, filename/SHA and tenant/provider-scoped duplicate checks; CSV transaction fingerprint utilities exist, not proof of a wired generic CSV import |
| Classification and responsibility | Category/classification events, historical ownership lookups, effective O/O pricing functions and persisted financial-responsibility/settlement-candidate evaluation |
| Processed history | Shared `GET /fuel/processed`, `GET /fuel/processed/{batch_id}`, dashboard statistics, processed operational read model and UI shell; provider-native source details remain drill-down evidence |
| UI | Fuel home, provider connections, review queue/workspace, BVD and Nationwide source views, processed evidence views and manual entry components |

**Important distinctions:** Existing `/fuel/bvd/...` and `/fuel/nationwide/...` routes are compatibility/provider-source paths, **not** two distinct post-Process business models. Historical pre-staging BVD imports may lack canonical `finalized_at`; **do not invent or backfill a Process date** or erase older readable imports. The BVD staged path persists **accepted** rows at Process, while preserving the **original PDF** as raw truth; old text that says permanent BVD columns must always remain untouched parser output is superseded for this path.

**Code anchors:** `app/routers/fuel.py`, `app/models/fuel.py`, `app/services/fuel_bvd_stage.py`, `fuel_nationwide_stage.py`, `fuel_bvd_canonical_projection.py`, `fuel_nationwide_canonical_projection.py`, `fuel_manual_entry_stage.py`, `fuel_processed_read.py`, `fuel_reconciliation.py`, `fuel_classification_persistence.py`, `fuel_financial_responsibility_refresh.py`, `fuel_source_duplicate_gate.py`, `fuel_provider_connections.py` and `fuel_provider_catalog.py`. Relevant tenant migration files start `*fuel*` and include manual-entry migration `m7n8o9p0q1r2`. The maintained Fuel UI visual reference is `FUEL_UI_CONTRACT_WIREFRAME.html` (not a second architecture master).

## 3. Work to complete — preserve the business detail

### A. Source fidelity, staged Process safety and provider-wall generalization

**Target:** A provider row must not become money-moving canonical data until the provider structure, all required source totals, human corrections and mapping constraints are proven.

- **Current implementation boundary:** BVD/Nationwide have separate native staging/services. A shared canonical read path exists, but a fully unified provider-neutral `process_fuel_import` lifecycle for arbitrary providers has **not been proven** by these files. Do not merge services just to reduce file count. Preserve accepted BVD/Nationwide transactions and original-source fidelity.
- **BVD staging acceptance:** upload makes temporary `fuel_bvd_import_stage`, `fuel_bvd_stage_row`, append-only stage corrections, not permanent BVD rows. Process uses **latest effective reviewed values**, applies provider source reconciliation/duplicate checks, persists source evidence and canonical data, finalizes the batch and only then deletes temporary data. `stage_id` is the import ID. The permanent `fuel_bvd` rows are the **accepted structured values**, not the immutable original parser output; the original document is immutable. Permanent post-Process `fuel_bvd_field_correction` history is a separate authorized change boundary.
- **Unfinished BVD safety checklist; re-verify each item before implementing:** correction revert chains (e.g. DF → S → DF) and null/error validation; orphaned temp files on failed DB writes; cleanup commits/session poisoning; idempotent retry when permanent Process succeeds but cleanup fails; retryable orphan cleanup; active-stage TTL extension and automatic 24-hour expiration; bounded/efficient active/permanent duplicate lookup; clear storage failure responses. Some retry hooks already exist—do not label every historical TODO as unfixed without specific current-code tests.
- **Provider-native correctness:** BVD has card-group context (not a transaction column) and provider control/grand totals; Nationwide has distinct account/card, Ex-GST price, network, discount/fee and mixed CAD/USD controls. Do not coerce Nationwide rows into BVD schema. Preserve rows in original order and source identity, including all provider labels, discounts, taxes, fees and per-card controls. Classification, money and historical resolution must use reviewed effective values, not stale first-pass extraction.
- **Gate:** source controls are **not purchases**; a source row cannot be simultaneously a transaction and control. Unresolved/invalid controls must never produce a false PASS. Strict reconciliation must respect currency and scope (statement/card/unit/product) and must never sum CAD and USD as one number. A discrepancy should block Process or explicitly require review, never be silently rounded away.
- **Shared UI acceptance:** the normal processed workspace uses one canonical operational shape across providers. Full provider-native columns, PDF and extracted evidence appear only through Open source/drill-down. No second per-provider history/search/dashboard. Use `fuel_source_batches.id` as normal processed navigation identity, with provider import id only for traceability.
- **Gold remains unapproved:** prove runtime, migrations, deterministic money gates, regression families, failure/retry/concurrency and authenticated browser acceptance before any Gold declaration. No automatic branch/tag Gold creation.

### B. Live provider acquisition, CSV and future adapters

**Current gap:** A provider selectable in the catalog is not automatically connected. `fuel_provider_connections.run_test_connection` and `run_sync` currently call adapter stubs that return not implemented. BVD/Nationwide PDF success is not proof of live REST/SFTP/API integration.

- Prove each source method independently using real vendor documentation/samples and tenant-specific authorized credentials. Where an approved, usable API exists, prefer it; else use supported user-file import (PDF/CSV) without inventing capabilities. An unsupported method must fail closed and must not fabricate success, statements or transaction amounts.
- Keep provider identity, backend processing rail, card brand, account and document profile distinct. Whitelist provider/profile versions before parsing. Unknown vendors, documents and layouts stop before any Process eligibility.
- A future CSV integration must distinguish generic file parsing from a **verified provider export**: profile selection, exact column/transaction semantics, currency/UOM, full source evidence, row provenance, provider totals, validation/review/Process, and duplicate overlap with earlier PDF/API imports. Reuse the same Fuel canonical pipeline and provider-wall boundary.
- Future vendors (WEX, Comdata/Corpay, EFS and other approved cards) require **verified** provider-native samples/contract and profile-specific tests; do not assume their screens, data columns or totals equal BVD/Nationwide. Reconcile common canonical meaning only **after** provider-native evidence.
- Connection Test/Sync, polling, retry/replay, partial import and API/SFTP credential controls must be tenant-isolated, auditable and non-duplicating. No cross-provider dedupe solely by amount/date; use proven provider/document/transaction scope and source fingerprint as appropriate.

**Acceptance:** wrong vendor/layout and malformed data rejected; valid source proof reproducible; duplicate/overlap idempotent; no accidental canonical posting on parse; no secrets exposed; no new provider-specific processed pipeline.

### C. Historical identity, classification and financial responsibility

**Locked owner rules (2026-11-18). These replace every earlier ownership/agreement rule.**

- **Who a charge belongs to:** the Person who used the card (the Person holding the DRIVER role). Never a truck owner or a fuel agreement. An owner-operator owns and drives his own truck; there is no separate truck-owner case.
- **How a charge is matched:** fuel card number → the Person the card was assigned to on the transaction date → the truck (unit) from the dated card setup. The card number is the key; the unit number confirms the truck; the provider-typed driver name is never used to decide.
- **Fuel card setup mirrors the provider portal:** provider, card number, unit (truck), Person, active/inactive, start date, end date. The provider-portal admin sets unit and name per card, and the pump requires card + unit + PIN; wrong portal setup is the admin's to fix. An unknown card, or a unit that is not a known truck, is flagged for the admin and never guessed.
- **Company driver vs owner-operator is decided at hire** and governs how every charge is treated, everywhere in the app.
- **Charge treatment:**

| Charge type | Company driver | Owner-operator |
|---|---|---|
| Fuel (tractor and trailer) | Company cost | Deducted |
| DEF | Company cost | Deducted |
| Supplies (oil, additive, lubricant, washer fluid, etc.) | Company cost | Deducted |
| Scale | Company cost | Deducted |
| Cash advance | Deducted, principal + provider fee | Deducted, principal + provider fee |
| Lumper | Not deducted; company bills the broker (lumper + fee) and keeps it | Same |

- **Cash advances without a card** (BVD "Express Codes"): every one is a cash advance. The note is free text typed by the cashier and is not reliable. The system may suggest the Person from the typed name and tractor, but a user confirms the Person before any deduction.
- **Lumper:** a lumper-like note only flags a cash advance. It becomes a lumper only when a user links it to the load, which identifies the broker to bill. Unlinked, it stays a cash advance.
- **Provider-neutral terms:** fuel card, cash advance, charge type. BVD is the reference provider; each provider only adds its document reading and its code mapping. BVD mapping: TA, TF → Fuel; DF → DEF; S → Scale; O, AD, L → Supplies; C and Express Codes → Cash advance.

**Code gaps against these rules (work to complete, owner approval needed before coding):** Scale and Lumper currently resolve to REVIEW; BVD codes C, AD, O, L currently resolve to UNMAPPED; there is no lumper-to-load link; there is no API or screen to manage fuel card assignments; `responsible_payee_id` is still filled from the Person id.

**Four approved O/O discount modes:** charge pump/retail price with no passed-through company discount; pass the full provider discount; fixed discount per litre/gallon; or a percentage of provider discount. Use Decimal, correct UOM/currency and point-in-time agreement. The provider's retail price, company discount, billed price, tax and total remain **unchanged** by deriving an O/O charge. No negative quantity/charge, excessive discount, or financially impossible rule may be treated as calculated success.

**Other correctness cases requiring targeted regression evidence:** exact transaction timestamp versus DATE_ONLY; multi-currency reconciliation; invalid/unresolved controls; row-role reclassification changing the effective transaction/control set; cash-advance versus provider fee attribution; credit/refund/reversal sign through final derived amounts. Prior checkpoint lists these as reported blockers, not independently rerun/fixed in this document pass.

### D. Settlement/payroll boundary and handoff

Fuel calculates financial responsibility and the **candidate**, while Settlement/Payroll decides actual period, payee/engagement, line amount, posting, reversal, settlement status and payment. A finalized Fuel batch timestamp is **not** the payroll period or proof the provider was paid.

- **Fuel-owned now:** category, historical ownership/payee context, derivation of responsible party, O/O per-unit pricing, `settlement_deduction_candidate`, any valid `settlement_deduction_basis_amount`, and append-only financial events. Candidate being `TRUE` is **not** an actual deduction or settled flag. A source `driver_id` is operational context and must not substitute for the People/payroll payee.
- **Locked cash-advance basis:** `principal_amount + provider_fee_amount` **on the same cash-advance transaction** when responsibility permits a DRIVER or OWNER_OPERATOR deduction. Do not add an unrelated statement fee. `owner_operator_charge_amount` is the **pre-tax product extension** (quantity × contractual O/O unit price), **not** the cash advance basis, provider paid amount or final tax-inclusive settlement deduction.
- **Unresolved owner decision:** O/O fuel tax treatment when producing the **final settlement** deduction remains **NOT_LOCKED**; do not infer GST/HST handling or set a final O/O Fuel settlement deduction basis just from its pre-tax derived charge.
- **Future downstream contract:** settlement lines should reference the exact canonical `fuel_transactions.id` and preserve period/financial audit boundaries. Idempotently consume eligible candidates without double-deduction; never mutate the source transaction to mark it settled. Historical closed/payrolled periods cannot be silently rewritten by a newer provider charge, review, or correction.
- **Fuel UI future:** show a settlement reference/check only from an **actual** downstream settlement line; the indicator means included in settlement, **not** provider invoice paid or settlement payment completed. No made-up Pending/✓ status and no duplicated settlement calculation in Fuel.

**Acceptance:** separate company-driver cash advance from O/O fuel; correct historical payee under driver reassignment; no double deduction; one source transaction referenced by downstream accounting only according to its approved rules; source fields unchanged after financial consumption.

### E. Fuel Card Adjustments — future workflow, not source review corrections

**Purpose:** A provider may later correct an **already processed** charge or discount (example: original 950.00, provider approves a 30.00 credit, effective cost 920.00). This is a provider-to-company financial adjustment, **not** a driver dispute and **not** changing a mistaken parser field during pre-Process review.

**Required workflow:** Fuel → Fuel Card Adjustments → New / Pending / Completed / History. Start with guided search by provider, statement/invoice number, account, card, transaction, unit, amount or date. Show the **original accepted transaction** and source evidence before allowing any adjustment.

- Capture **provider-authorized** correction reason, reference, signed delta, effective date, proof (statement/email/API credit/CSV/PDF), reviewer, actor, timestamps and full links original → one or more adjustments → effective cost. Enforce tenant/RBAC rights and audit.
- **Immutable originals:** retain the original provider transaction, source PDF/rows and initial canonical financial snapshot. Add a new linked signed adjustment record/event; effective amount = original + accepted adjustments. Never silently overwrite the original charge, source total or already closed payroll/accounting period.
- **Period boundary:** if downstream accounting is open, a separately approved downstream contract may consume the delta; if the period has closed/paid, handle the adjustment in the current permitted period. The original historical settlement stays traceable.
- **Duplicate/reversal safety:** provider adjustment IDs and evidence fingerprint support idempotency. An adjustment correction must produce another audited compensating event, not edit/delete the historical adjustment. Resolve conflicts when later provider imports disagree with a manually submitted correction. Never apply a credit twice from API and PDF.
- **Not yet established in reviewed route/model:** a dedicated Fuel Card Adjustments workflow and persistent adjustment model. Implement only after owner approves exact contract, RBAC, financial posting and tests.

**Acceptance:** wrong invoice refused; several provider credits on one original correctly combined; negative credit sign correct; closed-period correction not backdated into paid settlement; re-import cannot double-adjust; full historical and effective-cost chain visible.

### F. Search, operational view and verification gates

- Processed Fuel list/detail/history and dashboard are canonical-first. Search by transaction, date ranges, unit, provider, card/account, invoice, person/payee and category where supported by shared joins; native source fields appear as drill-down rather than a second search app.
- **Source period versus calendar window:** a BVD/Nationwide provider statement's start/end dates do not replace Fuel Process date or a company's settlement week/month.
- Do not combine amounts in different currencies into an invented aggregate; preserve per-currency totals, tax/discount basis and currency display. Historical unit lookups must use the correct transaction-time assignment, not current unit labels.
- Distinguish statement/invoice number, provider transaction ID, source row identity, Fuel batch ID, and a future settlement number. Each has a different owner and cannot serve as a universal document key.
- Before asserting module Gold/completion, verify the live database migration graph, BVD/Nationwide/manual flows, provider boundary, duplicate/concurrency controls, financial invariants, read models, browser acceptance, rollback and complete relevant tests. Prior archived suite counts are **historical**, not tests executed during this cleanup.

## 4. Change control

**Single active Fuel authority:** this `MASTER.md`. The old design, implementation plans, Gold manifest, BVD/Nationwide checkpoints, provider-wall delta, O/O responsibility, settlement handoff, adjustment proposals and history-search locks were reconciled here and retired as competing active Markdown sources; their exact original content remains in Git history. Do not reintroduce them as independent implementation instructions.

Review the live code, migrations and test results before changing architecture. If an approved rule conflicts with code, report it as a gap and obtain the owner's approval for a bounded change; **never infer permission from this file**. `AGENTS.md` and repository-level owner rules still apply.

**Row 5 module 3 (owner-approved 2026-11-18):** `fuel_transactions`, `fuel_card_account_assignments` and the fuel financial-event history use `person_id` (and `previous_person_id` / `new_person_id`) instead of `driver_id`; the first two reference `people` (tenant-scoped, RESTRICT). Provider-reported `driver_name*` snapshots are unchanged. Open: `responsible_payee_id` is still set from the person id until the Payroll payee design (it was the driver id before).
