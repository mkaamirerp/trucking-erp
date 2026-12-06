# Tolls — MASTER

> **GR-6 — DRIVER IS A ROLE, NOT A PERSON.** Everyone is a Person (`people`); driver is only one role in `person_roles`. Hiring, applications, employment, compensation, deductions, payees, payroll, documents and access belong to the Person, never to "the driver". Use "driver" only for driver-only things (licence, hours of service, medical, trip assignment). Full rule: [GOLDEN_RULES.md GR-6](../architecture/GOLDEN_RULES.md).

> **TruckERP constitutional compliance (owner decision 2026-11-21):** The [Six Golden Rules](../architecture/GOLDEN_RULES.md) govern this MASTER. No module-specific text may override Single Source of Truth, Domain Ownership, Centralized Authorization, Workflow Eligibility or Immutable History. The [DB integrity register](../reports/db-integrity/MASTER.md) contains investigation evidence, not authorization to fix.
>
> **Module-specific compliance:** Tolls owns incoming/review/validated toll data and final eligible charges, correction and audit. Determine which table is authoritative versus staging (e.g., toll_pdf_review_rows) before exposing Payroll consumption. Verify responsible payee, duplicates/imports, eligibility and permission; Payroll refers to original source transaction rather than copying all toll data. Corrections follow source validation and immutable financial history.



**Authority:** Single active Tolls architecture and work-status reference. **Reconciled with repository code:** 2026-11-15, `people-slice-1`. Built means implemented in source, **not necessarily deployed or production-tested**. This is a documentation-only reconciliation; nothing here authorizes code, migrations, or deployments.

## Purpose and boundaries

One tenant-isolated Tolls module for provider-agnostic intake, source evidence, review, processing, history and future unit-linked consumption. **Tolls owns toll facts, not payroll or financial responsibility.** A toll agency, account provider, transponder network, vehicle and driver are different entities. Never merge them based on names or guesses. Retain original documents and raw provider evidence, including corrections and provenance.

**Source types:** `API`, `FILE` (`PDF` or `CSV`), `MANUAL`. `FILE` is the source type; file format and provider/profile are distinct properties. A company need not have a provider API account or a transponder to enter a toll.

## 1. Done — current code (brief definitions)

| Capability | Code-backed definition |
|---|---|
| Provider catalog | `GET /api/v1/tolls/providers`; E-ZPass and PrePass plus named networks. A catalog entry or claimed capability **does not** mean its intake adapter is wired |
| Provider-first upload | `POST /files/upload` requires provider, inspects file bytes/type; current wired upload is the WVPA/E-ZPass **PDF** profile. Unwired providers, CSV through this route, and image uploads fail closed |
| Raw CSV FILE imports | `POST /files/csv` generically parses bounded CSV and stores original evidence, source batches and unmapped raw rows; **no canonical transactions**; not proof it is a Toll-provider export |
| FILE history | `GET /files`, `GET /files/{batch_id}`: tenant-scoped import search, bounded row detail and original-source provenance |
| WVPA PDF review | `POST /files/pdf` with WVPA profile, PDF validation, saved original, statement controls, parsed review rows and corrections; review list/detail APIs |
| PDF Process | `POST /pdf-reviews/{batch_id}/process`: recomputes effective rows and source-total reconciliation; creates canonical `TollTransaction` rows only when checks pass; repeated Process returns existing result |
| Manual intake | `/manual-entry/stages`: create/edit/validate/discard/process an evidence-backed manual toll entry; one Process creates one canonical transaction, with repeat protection |
| Canonical storage | `TollSourceBatch`, raw FILE rows, PDF review and correction tables, manual stages, and `TollTransaction`; source, provider and row identity stay distinct |
| UI | FILE history, PDF reviews/corrections and manual entry pages exist in the web app |

**Crucial implemented limit:** Both PDF and manual `toll_process.py` currently write `truck_id=None` and `unit_number_snapshot=None`. Canonical posting **exists**, but **unit attachment has not been built**. Do not call the module complete or unit-linked.

**Other not-yet-built parts:** No verified PrePass API toll ingestion, no verified E-ZPass CSV dialect-to-canonical processing, no automatic unit assignment, no shown downstream unit/date consumption API, no generic image OCR workflow and no verified multi-provider PDF adapters. `supports_api`/`supports_csv` catalog metadata alone is not a working integration.

**Code anchors:** `app/routers/tolls.py`; `app/models/toll.py`; `app/services/toll_file_upload.py`, `toll_csv_intake.py`, `toll_file_history.py`, `toll_wvpa_pdf.py`, `toll_pdf_review.py`, `toll_pdf_corrections.py`, `toll_pdf_effective.py`, `toll_manual_entry.py`, `toll_process.py`, `toll_provider_catalog.py`; `apps/web/src/pages/Tolls*Page.tsx`. Five tenant migrations implement the existing source/review/process schema. Tests in `tests/test_toll_*.py` are evidence to rerun for future code work, not tests executed by this doc pass.

## 2. Locked enduring rules

1. **Evidence before Process.** The original file, provider/account if known, detected format, parser/profile version, unmodified raw rows and accepted human corrections remain traceable. Never invent rows to force totals to balance. PDF parsing alone never posts transactions.
2. **Review and reconciliation.** Persisted effective review rows must match source statement trip count and charges when supplied before Process. Bad or unsupported data fails clearly; Process cannot bypass outstanding blocking errors. Manual records retain their evidence and validation lifecycle.
3. **Vehicle boundary.** Toll is ultimately linked to the **correct vehicle/unit**, not to the person driving it. Vehicle assignment must use evidence such as effective-dated transponder-to-unit or plate/VIN-to-unit mapping; **never guess**. Driver assignment, owner-operator responsibility, payroll deductions and settlement treatment are **downstream** decisions, not Toll processing rules.

**Owner decision (2026-12-02):** the toll company bills the company (trucks run under our authority). Match by **tag or plate**, both attached to a truck number → truck → dated owner → if that owner-operator's agreement says he pays tolls, deduct from his payee; otherwise company cost (`docs/people/MASTER.md` §1A item 8).

**Owner correction (2026-11-21) — approved toll payer at hiring controls the deduction:** Tolls preserves actual charges, effective transaction date and verified truck/unit. In the current **Company / Owner-Operator** compensation agreement, the administrator explicitly chooses **who pays tolls**, with no amount entered at hiring. **Owner-Operator pays:** the actual Toll-module charge is handed to Payroll for that named owner-operator's settlement on the agreed pay cycle, even when another hired driver operated the owner-operator truck. **Company pays:** the charge is a company expense and there is no owner-operator deduction or extra Onboarding action. This explicit choice **supersedes the older rule that every toll on an owner-operator truck is automatically owner-paid**. For company, leased and rental Fleet units, operating tolls remain company expenses. **Tolls does not itself calculate pay, generate a payslip or execute a deduction**; Payroll owns that. A verified Tolls-to-Payroll handoff is the future integration target and is not implemented by this documentation change. See [Payroll MASTER §3B row 3](../payroll_settlements/MASTER.md) and [Onboarding MASTER §1.12](../application_onboarding/MASTER.md).
**Toll currency (owner 2026-12-05, [record](../owner_instructions/2026-12-06-owner-operator-pay-currency-answers.md); not built):** the default is **USD** (Bestpass and every US agency, including the Lewiston–Queenston bridge into Canada). **Only 407 ETR is CAD.** The currency is set **once per toll source in its import profile**: no guessing per transaction and no holding a toll for currency. Conversion happens only in Payroll ([Payroll MASTER §3H](../payroll_settlements/MASTER.md)).

4. **Multiple events are legitimate.** One truck may incur multiple tolls minutes apart. Do not deduplicate by date, unit, transponder, or hour. Distinguish provider transaction ID, source-row ID, and TruckERP canonical transaction ID.
5. **Financial provenance.** Preserve tolls versus violations/fees/adjustments if source fields support the distinction; do not invent unprovided provider fields. Keep processed history immutable except through a separately approved audited adjustment/correction design.
6. **Tolls → Payroll source handoff (target, not built).** Eligible owner-paid, verified Toll transactions must reach Payroll without manual recreation, retaining the exact source transaction, effective unit/date and agreed payer. The interface can be a verified query/consumption contract; **Payroll alone applies and records the deduction**, never the Tolls import/Process step. Company-paid tolls have no O/O deduction. Do not infer an operational push job or payment calculation from this target.
7. **Isolation.** Every transaction, source, review, query, and storage object belongs to one tenant's own database/storage boundary. Do not mix tenant toll details into platform billing/admin identity.

## 3. To do — detailed work and acceptance boundaries

### A. Vehicle/unit resolution and unmatched handling — required for intended Toll architecture

**Current gap:** Process writes canonical PDF/manual transactions with NULL truck and unit snapshot; therefore storing a toll is **not** the same as identifying which asset incurred it.

- Decide and implement the authoritative lookup of device/transponder assignment and plate/VIN/unit evidence from the **Fleet** module. Support effective dates: a device or plate may be moved, reassigned, replaced or reused, so today's assignment cannot automatically prove an older toll's unit.
- Respect source read type: `DEVICE` uses provider transponder/device number; `PLATE` uses plate plus jurisdiction when available. Retain the raw identifier and whether mapping is matched, ambiguous or unresolved.
- When several units fit, identifiers are absent, or the period does not fit an assignment, **never silently choose**. Preserve the source and route the unresolved event for a clear human resolution workflow. The current ability to post NULL-unit transactions needs an explicit owner decision on the future Process gate versus staged-unmapped representation; **do not silently harden that gate without approval**.
- On confirmed resolution, persist the proper asset reference and historical unit snapshot; provide traceability to mapping evidence and amendments. Preserve independent toll event identity.
- Once linked, provide a straightforward tenant-scoped unit/date query and history view (Date/Time, Unit, Agency, Amount, Type, Read By, Identifier; full evidence on expansion). No row-by-row downstream bookkeeping pipeline.

**Acceptance:** tests for device reassignment over time, plate jurisdiction, multiple vehicles with similar identifiers, no matching unit, repeated tolls in one hour, historical identity stability, and cross-tenant isolation. This step must not auto-allocate tolls to drivers/owner-operators.

### B. CSV profile validation and canonical normalization — planned, not generic CSV parsing

**Current gap:** Generic `/files/csv` accepts syntactically valid CSV as raw evidence. The unified provider-first upload path explicitly refuses CSV. A file that parses is **not** thereby a recognized toll statement.

- Separate `source_type=FILE`, `file_format=CSV`, `provider_code` (commercial/source identity), and `file_profile_code` (verified dialect). Do not overload provider code to mean CSV headers. Add explicit profile selection/validation only through a separately approved implementation.
- Intended small in-code profile catalog: `UNMAPPED` for existing raw evidence, and prospective `EZPASS_CSV`, `PREPASS_EXPORT`, `BESTPASS_CSV` **only after obtaining verified provider samples/contracts**. Unsupported profiles fail closed, not auto-detected from filenames.
- Keep generic parsed batch state (`PARSED`) separate from profile validation (`UNMAPPED` / future `VALIDATED` / rejected). Existing raw CSV batches stay **unmapped**, never back-labeled as verified imports.
- For a verified profile: check format and required toll-specific evidence, map provider fields while retaining full original source, flag invalid or incomplete rows, present reconciliation and human review, then Process without duplicates. A BVD Fuel CSV must not masquerade as Toll CSV just because it parses.
- Preserve ordered headers, collision-safe keys, original physical line numbers, parser metadata, bounded uploads/row counts and SQL-side paginated file history already supported by the generic foundation. **Avoid creating another parallel file-intake table or a second canonical transaction model.**

**Acceptance:** provider-mismatched file rejected, valid sample accepted, source evidence lossless, reupload/duplicate handling explicit, CSV not silently posted without review, and no regression to existing unmapped CSV history.

### C. Provider-specific PDF and other source adapters

**Current gap:** The only working PDF parsing profile found is WVPA/E-ZPass monthly statement. Selecting another network in the catalog does not make its PDF valid for that parser. Unified upload recognizes images but rejects them; there is no verified toll image OCR.

- The user should select the **provider/profile first**, then the file. Detect actual PDF/CSV/image from bytes and validate against the selected adapter. Do not ask the user to trust an extension, and do not assume that every E-ZPass agency uses identical statements.
- Add each new provider PDF profile **only** from a representative verified statement: confirm issuer markers, transaction table, agency, account/period, transponder or plate, amount, dates and, where present, statement control totals. A single weak keyword never proves a document is a toll statement.
- Persist parser provenance, original bytes, raw rows/page context, warnings and review corrections. A mismatched/unsupported/illegible document fails with a controlled error, **without** processable review records or invented charges.
- Image input should remain unsupported until an approved extractor/OCR and the same evidence gate exist. Do not treat `recognized image` as `parsed toll`.
- Keep PDF/no-account and manual paths first-class, including plate-billed invoices, a toll received by email or a missing API toll. They must never require a PrePass login or a transponder.

**Acceptance:** wrong-provider document, unrelated PDF, image without extraction, missing statement controls, incomplete rows, and duplicate uploads are safe and explainable. WVPA existing behaviour must remain intact.

### D. Provider/API integrations — research remains future work

**PrePass/PrePass Plus** was researched and its Account API v1, Token API v1, Toll Transaction API v1, Fleet Management API v2 and GPS Data API v2 contracts were copied into the old master. **Those are historical provider references, not evidence that integration code is shipped.** The full 2026-10-04/05 reference material remains recoverable in Git history for `docs/tolls/MASTER.md`; use **current vendor contracts and verified test credentials** before writing an adapter.

- First implementation should favor **read-only transaction ingestion**: explicit provider-account configuration, secure token flow, bounded pagination/windowing, stable provider transaction IDs, polling/retry/checkpoint behaviour, tenant-scoped credential storage and support for revoked/expired credentials. Do not infer generic OAuth request-body behaviour from unsupported assumptions.
- Provider vehicles, transponders, cost centers, toll authorities and TruckERP Fleet assets are **not interchangeable identifiers**. Map them explicitly, preserving provider assignments and effective dates where available; never overwrite the Fleet master from an external provider.
- Keep account, statement, authority, normal toll, violation, administrative fee, discount, reversal, adjustment and dispute facts distinct **when the provider actually exposes them**. Do not add promised API fields that the provider response does not confirm.
- API and FILE intake will overlap. Define provider-scoped transaction idempotency when exact uniqueness semantics are known; compare to source-file rows conservatively and present overlap rather than dropping whole statements. Duplicate prevention must never collapse distinct tolls on the same date/unit.
- Outbound Fleet/transponder changes, disputes, GPS submissions, dispute statuses and invoice-level reconciliation are **not** part of initial API read-only integration; each requires verified capabilities, privacy/retention review where location is involved, and separate owner approval.
- PrePass is not the only source: E-ZPass issuers, SunPass and regional networks need independent adapter validation. Catalog coverage/interoperability is not proof of a supported TruckERP connector. Confirm Canada toll behaviour and provider rate limits before commitment (currency: §2).

**Acceptance:** provider contract/current API proof, explicit source identity, page/retry/resume correctness, source-file overlap tests, consistent tenant isolation, missing/ambiguous vehicle mapping handling and no payroll/settlement side effects.

### E. Downstream pull/query and policy decisions

- After reliable unit mapping, expose efficient tenant + unit + date-range queries for consumers and an ordinary searchable Toll History. Return enough provenance for later review without forcing users into a Process workflow for every already accepted transaction.
- Payroll and Settlement resolve each verified toll against the **approved Company/Owner-Operator payer agreement** in §2, with effective-dated unit/owner evidence. Tolls preserves facts; only owner-paid tolls become O/O deduction candidates; it must not itself auto-create deductions.
- Owner decisions still needed: unresolved-unit Process policy, duplicate collision/reversal treatment, corrections to processed transactions, provider adapter priorities, unsupported format handling and integration credential/security setup. Do not classify these as implemented until code/tests exist.

## 4. Navigation and change control

- Current backend authority: `app/models/toll.py` plus the services/router above; deployed DB/runtime state requires separate verification.
- **Current source code is proof of shipped-in-repo behaviour; this MASTER records the business target and approved-but-unfinished work.** When they differ, report the gap, not an invented completion and not an unauthorized rewrite.
- Obsolete segment logs, PrePass raw contract dumps and dated research were intentionally removed from this active file. They remain in Git history; do not recreate them as competing Markdown authority.
- No modification to Fleet, authentication, schema, provider settings, code or deployment is authorized by this documentation edit. Follow `AGENTS.md` and owner approval gates.
