# TruckERP Payroll Research — Permanent Reference and Development Approach

**Decision date:** 2026-12-16  
**Scope:** Native payroll, statutory tax engine, general ledger, accounting (2027 development), and optional external integrations.  
**Status:** Research checkpoint, not an implementation or certification.  
**Purpose:** Preserve the December payroll research so future agents resume from the next investigation step instead of repeatedly discovering the same systems.

## 1. Owner-approved direction

- TruckERP will own and run its own payroll, general ledger and accounting. No dependency on ADP, QuickBooks, TimeTrex, Frappe or another commercial payroll engine.
- Design our own statutory tax engine and implement the official CRA payroll deduction formulas directly. We own the code; CRA supplies the mathematics.
- Research the leading commercial payroll SDKs, OpenAPI specifications and technical documentation for architecture, contracts, data models, workflow, controls, exceptions and edge cases. Use accessible open-source projects as engineering/code references where licensing permits. Do not copy proprietary implementation or assume that API access means source access.
- Frappe has already been considered repeatedly; do not restart a generic Frappe review. Its international payroll architecture is not our preferred North American statutory tax reference. TimeTrex is a candidate, not a proven engine.
- Canada and USA are the target markets; research Canadian statutory taxes first. Each jurisdiction is its own versioned ruleset.
- External payroll/accounting adapters remain optional for tenants who already use those systems. Never reshape TruckERP's core database to match a provider.

## 2. Reference register (preserve these URLs)

| Priority | Reference | URL | What to extract / current evidence |
| --- | --- | --- | --- |
| Mandatory | CRA T4127 Payroll Deductions Formulas | https://www.canada.ca/en/revenue-agency/services/forms-publications/payroll/payroll-deductions-t4127-payroll-deductions-formulas.html | Official formulas, sequences, credits, thresholds, rounding, special payments and annual limits. CRA notes the published formulas generally give more precise results than PDOC. Obtain edition applicable to pay date. |
| Critical | Symmetry Tax Engine for Canada | https://symmetry.readme.io/docs/ste-can-calculate-payroll-taxes | Specialist tax engine API contract and architecture: stateless calculation, YTD inputs, independently classified wage bases, exemptions, jurisdiction and calculation options. Public technical documentation identified; engine not tested. |
| Critical | Nmbr | https://nmbr.co/ | Canadian embedded payroll, employee tax profiles, Canadian earning/deduction classifications, payroll inputs/outputs, accounting codes. |
| Critical | Nmbr indexed API specification | https://skmtc.dev/nmbr/apis/nmbr-api | Third-party index identified; verify against official source before adopting any detail. Accounting example: https://skmtc.dev/nmbr/apis/nmbr-api/docs/accounting_codes/get |
| High | Gusto Embedded Payroll | https://docs.gusto.com/embedded-payroll/ | Preparation, calculation, blockers, approval, submission, cancellation, off-cycle, gross-up, reversals and pay statements. Primarily US reference. |
| High | Gusto Python SDK | https://github.com/Gusto/gusto-python-client | Python SDK models and operation contracts; not the backend tax implementation. Calculation API: https://docs.gusto.com/embedded-payroll/reference/put-v1-companies-company_id-payrolls-payroll_id-calculate |
| High | Check | https://docs.checkhq.com/docs/overview | Payroll preview, correction/void/replacement workflows, employee/contractor payment, partial failures, tax liabilities and payroll journals. |
| High | TimeTrex historical community source | https://github.com/aydancoskun/timetrex-community-edition | Actual historical source mirror. Identify release, license, Canadian and US calculation classes, schemas, tests, YTD, reversals, effective dates. Source not yet downloaded/tested. Historical AGPL licensing requires review; independently implement from government specifications. Historical official project: https://sourceforge.net/projects/timetrex/; official GitHub: https://github.com/timetrex/TimeTrex |
| High | ADP | https://developers.adp.com/ | Enterprise payroll inputs, earning/deduction codes, worker identity, pay statements, tax outputs and batch validation. Check product/country/partner permissions. |
| High | Paychex | https://developer.paychex.com/ | Earnings/deductions/checks, worker mapping, payroll and job costing contracts. |
| High | QuickBooks Online / Intuit | https://developer.intuit.com/app/developer/qbo/docs/ | Accounting API, Chart of Accounts, journal entries, customer/vendor/bill/invoice models, OAuth, external ID mapping. Accounting API is different from statutory payroll processing. |
| High | Salsa | https://www.salsa.dev/ | Combined Canadian/US embedded payroll architecture; investigate public technical docs. |
| Medium | PaymentEvolution | https://www.paymentevolution.com/ | Canadian payroll calculations and services; verify technical/API access. |
| Previous reference only | Frappe HR / ERPNext | https://github.com/frappe/hrms ; https://github.com/frappe/erpnext | Generic payroll lifecycle and accounting architecture already considered. Not the selected Canadian tax authority; revisit only for a specific engineering question. |

Other previous candidates: Wagepoint (https://wagepoint.com/), Payworks (https://www.payworks.ca/), Odoo, Tryton, GnuCash, LedgerSMB. Their availability as suitable payroll source/API references is not established. Avoid repeating broad discovery unless a documented gap requires it.

### Government validation references

- CRA payroll deductions online calculator (PDOC): https://www.canada.ca/en/revenue-agency/services/e-services/digital-services-businesses/payroll-deductions-online-calculator.html
- CRA T4032 payroll deduction tables, T4001 employer guide, RC4120 T4 reporting, federal and provincial TD1 forms.
- Revenu Québec: https://www.revenuquebec.ca/en/businesses/source-deductions-and-employer-contributions/ — separate Quebec income tax, QPP, QPIP and other applicable provisions; use relevant official formulas.
- IRS Publication 15-T: https://www.irs.gov/publications/p15t — US federal withholding; also IRS employer tax guidance and official state/local authorities. Do not assume one federal document covers all US taxes.

## 3. Three-source research strategy

1. **Commercial SDKs/APIs**: understand professional application boundaries; extract public documented input/output schemas, validations, lifecycle states, correction methods and operational controls. SDKs generally describe API contracts, not internal mathematics.
2. **Open-source code**: review TimeTrex (or another suitable licensed reference) for decomposition, financial calculation sequencing, test structures and persistence. Pin source version/commit and record file paths and line references. Review licenses before any reuse; use independent implementation.
3. **Primary statutory authorities**: determine the actual math and current obligations from CRA, Revenu Québec, IRS and relevant state/local sources. No vendor marketing or historic code overrides official applicable rules.

## 4. Proposed native architecture (to review before implementation)

People/HR approved compensation + Dispatch approved earnings + Fuel/Tolls approved deductions
→ earnings and deduction classification
→ statutory tax calculation
→ review, validation and approval
→ immutable finalized pay statement / settlement
→ balanced ledger posting
→ disbursement, remittance, reporting, reconciliation
→ controlled adjustment/reversal when needed.

- Respect domain ownership: People identity; HR employment/compensation; Dispatch work/custody; Fuel and Tolls own source expenses; Payroll owns settlements and payroll calculation history; Accounting owns ledger and financial postings.
- Separate employees and owner-operators; classify statutory obligations per actual worker status and jurisdiction rather than assuming all drivers are employees. Support negative settlements and outstanding balance carry-forward according to approved business rules.
- Design a stateless tax calculator where feasible. Payroll persists historical balances, supplies current inputs, receives an explainable result and records the exact inputs, outputs and version. This is a design proposal inspired by Symmetry, not a claim about our existing code.
- Classify taxable, pensionable and insurable wages independently. Inputs may include pay date, jurisdiction, pay frequency, tax elections/TD1, regular/special earnings, taxable benefits, pre/post-tax deductions, YTD wages and YTD contribution/withholding by component, employer contributions and applicable exemptions.
- Use precise decimal arithmetic and formula-specific rounding; do not use binary floating point for financial calculations.
- Version formulas, rate tables and credits by effective date; record government publication edition and ruleset version. Preserve historical payroll reproducibility. Treat retroactive payments and corrections according to applicable rules.
- Separate calculation, validation, approval, posting and payment. Corrections should retain original records and explicitly reference reversal/replacement entries where appropriate. No silent overwriting.
- Ledger must be double entry, balanced, auditable, tenant-scoped, currency-aware, idempotent and reconciled. Proposed requirements, not a verified implementation.

## 5. Optional integration architecture

Keep canonical internal payroll/financial data models independent of QuickBooks, ADP and other providers. One universal integration layer with individual provider adapters. Static schema translation belongs in versioned adapter code; tenant-specific Chart of Accounts IDs, worker/vendor IDs, earnings/deduction codes, authorization and mapping belong in tenant configuration.

For QuickBooks accounting, export approved invoices, vendor bills, expenses or payroll journal entries with proper account mappings. For ADP or another payroll processor, only export approved payroll inputs if tenant chooses that processing arrangement and permissions support it. Explicitly assign processing/payment/ledger ownership to avoid duplicate payroll or double posting. Record external IDs, sync status, mapping version, retries, correction and reconciliation history. Never assume that standard accounting API provides statutory payroll or payment initiation.

## 6. Next investigation — do not repeat discovery

- [ ] Save applicable official T4127 edition(s), TD1 references and supporting statutory guides, including effective dates, and track superseded versions.
- [ ] Read Symmetry Canadian tax engine documentation deeply: capture required inputs, wage classifications, YTD fields, calculation methods, exemptions, outputs and error semantics; verify exact field names from original docs.
- [ ] Locate and verify Nmbr official OpenAPI source; catalog relevant Canadian data models, lifecycle endpoints, earning/deduction types, validation and accounting codes.
- [ ] Pin Gusto Python SDK and inspect payroll-related models, methods, lifecycle and error responses. Study Check correction and reversal flow.
- [ ] Download TimeTrex publicly available source in isolated sandbox. Record release/commit and license. Find actual statutory calculation classes and tests; determine whether CPP2, CPP/EI limits, federal/provincial tax and YTD logic exist in available code. Later commercial release capability does not prove mirror capability.
- [ ] Review ADP, Paychex, Intuit, Salsa and PaymentEvolution docs for specific remaining questions, not new general searches.
- [ ] Create comparison matrix of field semantics, data ownership, pay states, tax bases, rounding, exceptions, revisions, payments and ledger contracts.
- [ ] Design a minimal independent Canada calculator and official formula test fixtures before coding the full payroll stack.
- [ ] Run real isolated sandbox tests; compare against applicable CRA published formulas and PDOC where appropriate. Investigate every discrepancy, including authorized rounding/method differences. Do not report a match without measured evidence.
- [ ] Add Canadian rules jurisdiction by jurisdiction; research US after Canadian foundation is proven. Obtain payroll/accounting specialist review before production.
- [ ] Document every finding (source URL, access date, source version, file/line or heading, evidence strength, test input/expected/actual, limitations, next action). Preserve this register; update rather than duplicate.

### Required validation scenarios

Regular weekly/biweekly pay; variable mileage and team pay; hourly and overtime; federal/provincial tax with TD1 claims; CPP and EI annual maximum crossing; CPP to CPP2 transition inside one pay; midyear hiring and employer-specific history; bonus, retroactive and vacation pay; taxable benefits; province change; year boundary and effective-date updates; zero/negative amounts; rounding; correction and reversal; employer contributions; ledger balance and remittance/T4 reconciliation. Add Quebec-specific and US-specific test matrices when scoped.

## 7. Evidence status and safety boundaries

This checkpoint records the research and decisions from the December 16 discussion. Prior public documentation searches identified the above references and reported historical TimeTrex community edition discontinuation; the source mirror's exact version and calculation accuracy remain unverified. No SDKs or source archives have been downloaded in this documentation task, no commercial engines have been run, no statutory calculations have been validated, and no production system has been designed or modified. Links are preserved for future targeted investigation; product/API availability, permissions and licensing must be rechecked before implementation. No secrets or customer data in research fixtures. All experiments in the assistant's isolated sandbox, not the user's laptop or production. Actual repository code changes require separate scope/authorization.

**Resume here next time: Symmetry + Nmbr technical contracts, TimeTrex source inspection, applicable CRA T4127 mathematics. Do not start with another Frappe search.**


## 8. December 16 scope checkpoint — research retained for later native payroll

The operational first phase is now explicitly separated in [Payroll / Settlements MASTER §0](payroll_settlements/MASTER.md#0-implementation-boundary--basic-payroll-first-owner-direction-2026-12-16). It calculates approved mileage/hourly earnings and owner-operator settlements and accommodates external employee statutory payroll processing. The full native Canadian/US engine, government reporting and general-ledger research above is preserved for later separately scoped implementation. This is a sequencing decision, not abandonment of native payroll.

Additional Symmetry investigation questions to retain: request documentation or authorized evaluation access for the on-premise SDK for both countries, supported runtime/platforms, licensing and sandbox terms, country-specific interfaces, jurisdiction mapping (including Payroll Point for US addresses), tax data update mechanism, versioning, YTD inputs, calculation outputs and reproducibility. Public SDK/API contracts may reveal relevant field semantics, but they do not establish the vendor's internal database schema or grant access to proprietary source. The on-premise package size, filenames, offline licensing behavior and precise native method signatures discussed are unverified and must not become design assumptions. Walmart's use of Symmetry should not be treated as evidence of its internal payroll architecture or on-premise configuration. No purchase or SDK integration is needed for the basic phase.

Future reference candidates mentioned during the discussion: T4127-focused open-source implementations and PayrollEngine (inspect actual repositories, supported jurisdictions, license, formula editions and tests before relying on either); do not presume any project is a verified complete Canada-and-USA payroll engine. Retain the existing TimeTrex investigation and the official CRA/US authority approach. The next investigation should resume from the saved register rather than repeat discovery.

External processing is an interim, optional tenant workflow; adapter contracts/mappings are separate from TruckERP's canonical tables. No actual tax calculation, SDK download, vendor license, adapter implementation, payroll certification or deployment is claimed by this checkpoint.
