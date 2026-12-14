# Consolidated status audit — Phase 2 (verified) — TODO.md and owner-instruction INDEX (2026-12-13)

Owner instructions: [Phase 1](../../owner_instructions/2026-12-13-consolidated-status-audit.md), [Phase 2](../../owner_instructions/2026-12-13-audit-phase-2.md). Documentation only. Nothing was changed in application code, database, containers, deployments, TODO.md or any existing instruction. **Not committed or pushed** (owner instruction).

Repository: main at 75c50b60 (equals origin/main). Working tree changes by this audit: the INDEX row, the two instruction files and this report.

## 0. Corrections to what I told you earlier

1. **Sign in with Google/Microsoft was deferred on your explicit instruction.** In my previous answer (question 6) I said the deferral looked like a missed decision. That was wrong. `docs/owner_instructions/2026-12-13-followup-cleanup.md`, item 6, saved at commit 202df852 (2026-12-13 07:28), reads: *"Google/Microsoft sign-in: do not build it. Add a TODO item: 'OAuth sending for Gmail / Microsoft 365 (needs new send scopes, consent and Google verification); app passwords work meanwhile.'"* The TODO line exists. The page itself (d474c7fa, 07:05) shipped without the button 23 minutes earlier under the final-spec clause 'If OAuth sending needs new scopes or consent, stop and report before building it'. I missed this file because I searched the OAuth wording in the spec and the INDEX, not the follow-up. Section 5 has the full account.
2. **Phase 1 said Owner-Operator invitations are disabled and refused (422).** In code they are enabled for company slug `demo` by default and refused with 403 for other companies (OO-1).
3. Phase 1 over-trusted INDEX in several rows. Changes after independent checking are listed in section 2.

## 1. Method and limits

- Read in full this phase: `TODO.md`, `INDEX.md`, and the owner text of all 97 INDEX rows marked OPEN, PARTIAL, IN PROGRESS, BUILT, DEPLOYED, EXTENDED, RECORDED or CHECKED (opening and closing text of each file plus the scanner sections of `docs/dl/OWNER_INSTRUCTIONS.md`; the 55 KB pasted HTML mockup in 2026-12-05-real-reference-design.md was read only at its owner comments). Where a file is long I read its owner request and its trailing corrections, not every pasted code block.
- Verification means a check made this session against code, migrations, workflow files, the live Demo web bundle (all 14 JS chunks fetched from demo.truckerp.me) or HTTP responses from Demo. Evidence **C** = checked this way. **I** = only a document says so; such rows are never classified Completed.
- Not done (by instruction or rule): no tests were run (they run only against Demo and some write data), no database query, no container or AWS inspection (memory rule: no container reads without instruction). Deployment status is therefore taken from the Demo web bundle where possible, otherwise marked Unknown.
- The Demo API rejects unknown paths with 401, so a probe cannot show whether an endpoint exists; the public OpenAPI schema is not exposed (401).

### Three separate status columns
Every item below carries **Implementation** (is it in the code), **Deployment** (is it on Demo; Demo is the only environment) and **Owner acceptance** (recorded decision). A classification of 'Implemented — awaiting Demo acceptance' means code exists and the owner has not accepted; it does not imply it is deployed (the Deployment field says).

## 2. Corrected totals by module and classification

| Module | Completed — verified | Implemented — awaiting Demo acceptance | Partially implemented | Not started | Blocked by owner decision | Blocked by dependency | Intentionally deferred | Obsolete or duplicate | Total |
|---|---|---|---|---|---|---|---|---|---|
| Email | · | 2 | 2 | · | 5 | · | 1 | 1 | 11 |
| Onboarding / Hiring | · | 3 | 6 | 1 | 2 | 1 | · | · | 13 |
| People / HR | · | 2 | 2 | · | 1 | · | 1 | · | 6 |
| Payroll | · | · | 3 | 1 | 2 | · | · | · | 6 |
| Dispatch / Loads | 1 | 1 | 2 | 2 | 1 | · | · | · | 7 |
| Load parser | · | · | 2 | 2 | · | · | · | 1 | 5 |
| Fleet | · | · | 3 | 1 | · | · | · | · | 4 |
| Fuel | · | · | · | · | 1 | · | 1 | · | 2 |
| Tolls | · | · | · | · | 1 | · | · | · | 1 |
| Owner-operator | · | · | 1 | · | 1 | · | · | 1 | 3 |
| Licence scanner (DL) | 1 | 2 | · | · | · | · | · | · | 3 |
| Security / Auth | 1 | · | 1 | · | 1 | · | 1 | · | 4 |
| RBAC | 1 | · | 1 | · | · | · | · | · | 2 |
| Database / Platform | · | · | · | 2 | 1 | · | 1 | · | 4 |
| Tests / Quality | · | · | · | 5 | · | · | · | · | 5 |
| Website dependencies | · | · | · | · | · | · | 1 | · | 1 |
| Process / Docs / Consolidation | 2 | · | · | · | 2 | · | · | 1 | 5 |
| **All modules** | **6** | **10** | **23** | **14** | **18** | **1** | **6** | **4** | **82** |

Evidence: 57 of 82 items checked against code, files or Demo (C); 25 rest on documents only (I). No item classified Completed rests on documents alone: 0 such items (must be 0).

### Changes from Phase 1 (82 items, same count)

| Item | Phase 1 | Phase 2 | Why |
|---|---|---|---|
| ON-9 | Completed — verified | Implemented — awaiting Demo acceptance | Only the agent's own browser check is recorded; no owner acceptance |
| ON-10 | Partially implemented | Not started | Turnstile is not on the intake form (only after login failures) |
| PE-5 | Not started | Partially implemented | Independent check |
| DI-2 | Blocked by dependency | Not started | No code exists; not a dependency block |
| DI-7 | Blocked by dependency | Not started | No code exists; not a dependency block |
| FL-2 | Not started | Partially implemented | AI registration reader exists |
| FL-3 | Not started | Partially implemented | Independent check |
| DL-2 | Completed — verified | Implemented — awaiting Demo acceptance | Acceptance pending, so not Completed |
| DL-3 | Not started | Completed — verified | Endpoints are gone from the code |

## 3. TODO.md reconciliation: 167 checkboxes mapped to the 82 items

`TODO.md` has 167 unchecked boxes (163 top-level plus 4 indented). All 167 are mapped below; unmapped: 0. The 82 items are not 1:1 with checkboxes: one item can cover many boxes, and 39 items come only from INDEX rows or non-checkbox TODO text.

Boxes per item (items with at least one box):

| Item | Boxes | Item | Boxes | Item | Boxes |
|---|---|---|---|---|---|
| DB-2 | 12 | DB-3 | 7 | DB-4 | 3 |
| DI-1 | 1 | DI-4 | 6 | DL-2 | 1 |
| DL-3 | 1 | EM-2 | 6 | EM-3 | 1 |
| EM-5 | 1 | EM-6 | 1 | EM-7 | 4 |
| FL-1 | 18 | FL-2 | 9 | FL-3 | 1 |
| FL-4 | 2 | FU-1 | 3 | LP-2 | 13 |
| LP-5 | 2 | ON-1 | 2 | ON-2 | 1 |
| ON-3 | 2 | ON-4 | 1 | ON-9 | 1 |
| ON-10 | 2 | ON-11 | 9 | ON-12 | 5 |
| ON-13 | 1 | OO-1 | 3 | PA-2 | 3 |
| PA-3 | 1 | PA-4 | 2 | PE-2 | 2 |
| PE-3 | 2 | PE-5 | 2 | QA-1 | 10 |
| QA-3 | 1 | QA-5 | 2 | RB-1 | 3 |
| RB-2 | 1 | SE-2 | 6 | SE-4 | 6 |
| WB-1 | 7 |  |  |  |  |

Total: 167.

Items with no TODO checkbox (source is INDEX rows or non-checkbox TODO text): EM-1, EM-4, EM-8, EM-9, EM-10, EM-11, ON-5, ON-6, ON-7, ON-8, PE-1, PE-4, PE-6, PA-1, PA-5, PA-6, DI-2, DI-3, DI-5, DI-6, DI-7, LP-1, LP-3, LP-4, FU-2, TO-1, OO-2, OO-3, DL-1, SE-1, SE-3, DB-1, QA-2, QA-4, PR-1, PR-2, PR-3, PR-4, PR-5.

TODO sections that carry content but no checkbox (bulleted or prose) and where they went: '🔴🔴 REVISIT — TOLLS (owner 2026-12-05) 🔴🔴' -> TO-1; '🔴🔴 DESIGN PENDING — FUEL REPORTS + LINE-BY-LINE ' -> FU-1; '🔴🔴 DESIGN PENDING — OWNER-OPERATOR FLEET: HIRED ' -> OO-2; 'Onboarding DL tests leave rows on Demo (owner 20' -> QA-4; 'BVD import staging — hardening (post-rollout)' -> FU-2; 'Fuel Card Adjustments — provider-authorized corr' -> FU-2; 'Load parser — restore and verify principal load ' -> LP-4; 'Load Parser — duplicate load / revised RC modal' -> LP-3; 'F1 — commercial Load insertion dedup (`a15e9ea` ' -> DI-6; 'Load Integrity Gold — operational verification (' -> DI-6; 'Baseline test failures (recorded 2026-12-07, own' -> QA-2; 'Safety requirements outstanding (owner-defined p' -> PE-6; 'Demo cleanup (recorded 2026-12-10, not yet done;' -> PR-3; 'Website dependency upgrades — PARKED (recorded 2' -> WB-1.

### Full box-by-box mapping

| TODO line | Section | Box text (start) | Item |
|---|---|---|---|
| 9 | Website security warnings: 17 left, all need | - [ ] **React Router 6 → 7 (4 warnings; visitors load this library).** Needs every s | WB-1 |
| 10 | Website security warnings: 17 left, all need | - [ ] High: slow path matching. Would only slow the visitor's own browser tab. | WB-1 |
| 11 | Website security warnings: 17 left, all need | - [ ] Medium: open redirect with a backslash. No page found that redirects to an add | WB-1 |
| 12 | Website security warnings: 17 left, all need | - [ ] Medium: open redirect with a tab character. Same. | WB-1 |
| 13 | Website security warnings: 17 left, all need | - [ ] Medium: server-rendering injection. Does not apply: the website does not use s | WB-1 |
| 14 | Website security warnings: 17 left, all need | - [ ] **Vite 5 → 6.4.4 (8 warnings: 1 high, 6 medium, 1 low).** Build tool only; mos | WB-1 |
| 15 | Website security warnings: 17 left, all need | - [ ] **Vitest 3 → 4 (5 warnings: tinypool 2 critical, @vitest/mocker 2 medium, vite | WB-1 |
| 21 | Email: legacy code to remove after the owner | - [ ] Tables (tenant DB; drop in a new migration after the data is checked): `tenant | EM-2 |
| 22 | Email: legacy code to remove after the owner | - [ ] Routes: `app/routers/admin_company_email.py` (prefix `/api/v1/admin/company-em | EM-2 |
| 23 | Email: legacy code to remove after the owner | - [ ] Services and model: `app/services/company_email_settings.py`, `app/services/te | EM-2 |
| 24 | Email: legacy code to remove after the owner | - [ ] Old send entry point: `send_company_email` and `CompanyMailNotConfigured` in ` | EM-2 |
| 25 | Email: legacy code to remove after the owner | - [ ] Frontend API for the old system in `apps/web/src/api.ts`: `getCompanyEmailOver | EM-2 |
| 26 | Email: legacy code to remove after the owner | - [ ] Migrations em01/em02 stay in history (never edit); a new revision drops the th | EM-2 |
| 32 | Older failing tests found 2026-12-13 (they f | - [ ] `tests/test_dl_capture.py::TestApplicantDlCaptureLinkIssue::test_non_draft_can | QA-1 |
| 33 | Older failing tests found 2026-12-13 (they f | - [ ] `tests/test_dl_capture.py::TestApplicantDlCaptureLinkEmail::test_email_rejecte | QA-1 |
| 34 | Older failing tests found 2026-12-13 (they f | - [ ] `tests/test_dl_capture.py::TestApplicantDlCaptureLinkEmail::test_email_rejecte | QA-1 |
| 35 | Older failing tests found 2026-12-13 (they f | - [ ] `tests/test_approve_check.py::test_pre_8b_items_do_not_refuse_and_are_audited` | QA-1 |
| 36 | Older failing tests found 2026-12-13 (they f | - [ ] `tests/test_hiring_edge_cases.py::test_failed_validation_takes_no_employee_id_ | QA-1 |
| 37 | Older failing tests found 2026-12-13 (they f | - [ ] `tests/test_hiring_edge_cases.py::test_failure_after_copying_deletes_the_copie | QA-1 |
| 38 | Older failing tests found 2026-12-13 (they f | - [ ] `tests/test_hiring_edge_cases.py::test_successful_approval_gets_an_employee_id | QA-1 |
| 39 | Older failing tests found 2026-12-13 (they f | - [ ] `tests/test_hiring_edge_cases.py::test_failed_commit_deletes_files_only_when_t | QA-1 |
| 40 | Older failing tests found 2026-12-13 (they f | - [ ] `tests/test_hiring_edge_cases.py::test_submit_requires_an_email_and_a_draft_do | QA-1 |
| 41 | Older failing tests found 2026-12-13 (they f | - [ ] These tests also leave data on Demo (people, applications, `@test.invalid` add | QA-1 |
| 45 | Email: OAuth sending for Gmail / Microsoft 3 | - [ ] OAuth sending for Gmail / Microsoft 365 (needs new send scopes, consent and Go | EM-3 |
| 51 | Email consolidation: build work, blocked unt | - [ ] Each department lists its required emails and registers them (owner N-5): Payr | EM-7 |
| 52 | Email consolidation: build work, blocked unt | - [ ] Separate email worker container from the existing image (owner N-8): compose s | EM-5 |
| 53 | Email consolidation: build work, blocked unt | - [ ] Copy-link action for the five link types (owner O-3); the agreement issuer ret | EM-7 |
| 54 | Email consolidation: build work, blocked unt | - [ ] People `person_email_history` read function over `audit_events` (owner N-7: no | EM-7 |
| 55 | Email consolidation: build work, blocked unt | - [ ] Check backup retention, tenant offboarding and who can read People audit rows  | EM-7 |
| 56 | Email consolidation: build work, blocked unt | - [ ] Email Delivery — Action Required panel, Report Not Delivered action and accept | EM-6 |
| 114 | Delete when payroll is designed — legacy `pa | - [ ] **Delete `pay_profiles`** (table, model, routes, schemas, tests) when the payr | PA-3 |
| 122 | Expense types + person deductions tables (ow | - [ ] **Design proposal only — not authorized to migrate yet:** `expense_types` (per | PA-2 |
| 123 | Expense types + person deductions tables (ow | - [ ] Seed locked system types: insurance, ELD, parking, escrow, tolls, plates, IFTA | PA-2 |
| 124 | Expense types + person deductions tables (ow | - [ ] Create new types in company settings and inline on the compensation screen ("+ | PA-2 |
| 132 | Company pay settings page + employment kinds | - [ ] Company admin/configuration page: **payday weekday for all company employees** | PA-4 |
| 133 | Company pay settings page + employment kinds | - [ ] **Onboarding compensation package (owner correction 2026-11-21):** show **Comp | PA-4 |
| 139 | Agreement PDF storage path: use the shared k | - [ ] `app/services/offer.py` builds the agreement PDF keys by hand: `<tenant>/agree | DB-4 |
| 140 | Agreement PDF storage path: use the shared k | - [ ] Files already stored keep working: each agreement row saves its own key (`unsi | DB-4 |
| 141 | Agreement PDF storage path: use the shared k | - [ ] Verify on Demo: send an offer and sign it, then confirm both new keys follow t | DB-4 |
| 147 | Compensation agreement PDF + digital signatu | - [ ] At **Send offer (stage 5, before final approval)**, generate the agreement PDF | ON-1 |
| 148 | Compensation agreement PDF + digital signatu | - [ ] Implement the documented signature behavior when authorized; no payout, insuff | ON-1 |
| 149 | Compensation agreement PDF + digital signatu | - [ ] **Remove temporary final-approval-without-signature exception (owner instructi | ON-2 |
| 161 | Signup — draft until OTP, commit at OTP (LOC | - [ ] **5. Turnstile (bot check) on the intake form** + existing per-IP / per-email  | ON-10 |
| 162 | Signup — draft until OTP, commit at OTP (LOC | - [ ] **6 follow-up (needs approval)** — Migration to drop `platform_workspace_intak | ON-10 |
| 170 | Identity model — one fact, one place (LOCKED | - [ ] **1 follow-up** — Load audit actor should take the name from `people` (needs s | ON-11 |
| 171 | Identity model — one fact, one place (LOCKED | - [ ] **3a** — Follow-ups from `371fd95`: ~~invite must start from an existing perso | ON-11 |
| 172 | Identity model — one fact, one place (LOCKED | - [ ] **4 follow-ups** — Trim `platform_users` columns to what platform admins need; | ON-11 |
| 173 | Identity model — one fact, one place (LOCKED | - [ ] **5** — Owner one-way sync: owner's `people` record → `platform_owner_profiles | ON-11 |
| 174 | Identity model — one fact, one place (LOCKED | - [ ] **6** — Then Tenant Auth Events (below). | ON-11 |
| 175 | Identity model — one fact, one place (LOCKED | - [ ] **7** — (steps 1-3 built 2026-11-13: tenant `company_profile` table; setup, Co | ON-11 |
| 176 | Identity model — one fact, one place (LOCKED | - [ ] **7a** — Admin → Company profile page (`/admin/company-profile`, `routers/tena | ON-11 |
| 177 | Identity model — one fact, one place (LOCKED | - [ ] **8** — Last legacy driver file (found 2026-12-08; the old drivers model/table | ON-11 |
| 178 | Identity model — one fact, one place (LOCKED | - [ ] **8a** — `people.phone` and `people.zip_code` are still columns (replaced by t | ON-11 |
| 186 | Phone numbers — E.164 everywhere (LOCKED 202 | - [ ] **2b** — Legacy `people.phone`: still read by People list/search (`people_work | ON-12 |
| 187 | Phone numbers — E.164 everywhere (LOCKED 202 | - [ ] **3** — Inventory only (no code): every phone column (People mobile/home/work, | ON-12 |
| 188 | Phone numbers — E.164 everywhere (LOCKED 202 | - [ ] **4** — One shared normaliser: backend (move `to_e164` to a util) + frontend i | ON-12 |
| 189 | Phone numbers — E.164 everywhere (LOCKED 202 | - [ ] **5** — Switch every writer to the normaliser; validation by country (CA/US 10 | ON-12 |
| 190 | Phone numbers — E.164 everywhere (LOCKED 202 | - [ ] **6** — Convert existing rows (needs owner approval; includes the test compani | ON-12 |
| 198 | Platform admin page — company data that stil | - [ ] **Company secrets on the platform:** `tenant_integration_secrets` (platform DB | DB-2 |
| 199 | Platform admin page — company data that stil | - [ ] **Gmail pointer:** `platform_gmail_mailbox_index` (Gmail address -> company id | DB-2 |
| 200 | Platform admin page — company data that stil | - [ ] **Leftover signup tables (all empty):** `platform_workspace_intake_requests`,  | DB-2 |
| 201 | Platform admin page — company data that stil | - [ ] **Platform admins:** `platform_admins` showed 0 rows on 2026-11-13 (approximat | DB-2 |
| 203 | Platform admin page — company data that stil | - [ ] **Platform admin login + tenant directory (IN PROGRESS 2026-11-14):** replace  | DB-2 |
| 204 | Platform admin page — company data that stil | - [ ] **Platform audit log (OWNER-NOTED 2026-11-14, LATER, not now):** build the ten | DB-2 |
| 205 | Platform admin page — company data that stil | - [ ] **Legacy cleanup in platform code (found 2026-11-14, report first, owner appro | DB-2 |
| 218 | Fleet — add truck: ownership first, mandator | - [ ] **Ownership picked FIRST** (both manual and upload mode), dropdown: `company`, | FL-1 |
| 219 | Fleet — add truck: ownership first, mandator | - [ ] **Mandatory fields on Add Truck:** ownership type, unit number, VIN, plate num | FL-1 |
| 220 | Fleet — add truck: ownership first, mandator | - [ ] **Clear field-level errors** instead of raw JSON. Known case: "odometer_last_u | FL-1 |
| 221 | Fleet — add truck: ownership first, mandator | - [ ] **Trailers get the same flow and rules** (ownership first incl. `rental`, same | FL-1 |
| 222 | Fleet — add truck: ownership first, mandator | - [ ] **Fleet build rules (owner 2026-11-14):** tenant side ONLY (platform is parked | FL-1 |
| 223 | Fleet — add truck: ownership first, mandator | - [ ] **Fleet build order:** 1) manual form (ownership first, mandatory fields, clea | FL-1 |
| 224 | Fleet — add truck: ownership first, mandator | - [ ] **Fleet / People / roles (owner 2026-11-14):** an owner-operator IS a driver ( | FL-1 |
| 225 | Fleet — add truck: ownership first, mandator | - [ ] **Fleet ownership history (open design question):** creating a truck sets `own | FL-1 |
| 226 | Fleet — add truck: ownership first, mandator | - [ ] **Fleet step 1 follow-ups (reviewed 2026-11-14, commit 4a53ee0):** (a) owner p | FL-1 |
| 227 | Fleet — add truck: ownership first, mandator | - [ ] **Fleet form layout (owner 2026-11-14, NOT BUILT; owner 2026-11-15: build TOGE | FL-1 |
| 228 | Fleet — add truck: ownership first, mandator | - [ ] **Fleet status + unit number rule (owner 2026-11-14, NOT BUILT):** statuses wa | FL-1 |
| 229 | Fleet — add truck: ownership first, mandator | - [ ] **Unit number: ONE RULE (owner 2026-11-15):** once a truck or trailer number h | FL-1 |
| 230 | Fleet — add truck: ownership first, mandator | - [ ] **VIN messages, trucks and trailers the same (owner 2026-11-15):** a duplicate | FL-1 |
| 231 | Fleet — add truck: ownership first, mandator | - [ ] **Fuel x Fleet notes (owner 2026-11-15, NOT Fleet work, for when we work on Fu | FU-1 |
| 232 | Fleet — add truck: ownership first, mandator | - [ ] **MONEY STUDY (owner + architect, Q&A one question at a time, started 2026-11- | FU-1 |
| 233 | Fleet — add truck: ownership first, mandator | - [ ] **Trailer location status (owner 2026-11-14, NOT BUILT):** show where a traile | FL-4 |
| 234 | Fleet — add truck: ownership first, mandator | - [ ] **Fleet Add Truck entry flow (owner 2026-11-15, supersedes the "Look up VIN" b | FL-1 |
| 235 | Fleet — add truck: ownership first, mandator | - [ ] **DECISION 2026-11-15 night (owner, supersedes "local OCR only" and "AI not ap | FL-2 |
| 236 | Fleet — add truck: ownership first, mandator | - [ ] **Fleet owner names from the registration (owner 2026-11-15, migration APPROVE | FL-2 |
| 237 | Fleet — add truck: ownership first, mandator | - [ ] **Fleet registration read: medium-confidence suggestions (owner 2026-11-15, NE | FL-2 |
| 238 | Fleet — add truck: ownership first, mandator | - [ ] **Trailer rules (owner 2026-11-15):** KEEP the Fleet trailer rules as they are | FL-1 |
| 239 | Fleet — add truck: ownership first, mandator | - [ ] **Fleet rental/lease company details (owner 2026-11-15, NEXT WORK, not in toni | FL-1 |
| 240 | Fleet — add truck: ownership first, mandator | - [ ] **Fleet page search bar (owner 2026-11-15, NEXT WORK, not in tonight's EC2 tas | FL-1 |
| 241 | Fleet — add truck: ownership first, mandator | - [ ] **Fleet asset type (owner 2026-11-15, NEXT WORK, not in tonight's EC2 task):** | FL-1 |
| 242 | Fleet — add truck: ownership first, mandator | - [ ] **Fleet permit reading status (2026-11-15):** local reader finds the VIN in ab | FL-2 |
| 243 | Fleet — add truck: ownership first, mandator | - [ ] **Registration expiry** field on the truck (permit has it; form has none). | FL-2 |
| 244 | Fleet — add truck: ownership first, mandator | - [ ] **Path 2 — upload registration:** pick ownership type, pick the registration f | FL-2 |
| 245 | Fleet — add truck: ownership first, mandator | - [ ] **Reuse the shared Document Parser engine** with a new Ontario vehicle permit  | FL-2 |
| 246 | Fleet — add truck: ownership first, mandator | - [ ] **First step (read-only report):** how a profile attaches to the shared parser | FL-2 |
| 247 | Fleet — add truck: ownership first, mandator | - [ ] Docs: write `docs/assets_fleet/` master doc after the report (README is a scaf | FL-2 |
| 257 | Tenant Auth Events — sign-in & account activ | - [ ] **Phase 0** — Real client IP behind nginx (`client_ip` helper, trusted proxy). | DB-3 |
| 258 | Tenant Auth Events — sign-in & account activ | - [ ] **Phase 1** — `tenant_auth_events` table (company DB, append-only) + `tenant_u | DB-3 |
| 259 | Tenant Auth Events — sign-in & account activ | - [ ] **Phase 2** — People → Sign-in log page, person Account & security history, Pe | DB-3 |
| 260 | Tenant Auth Events — sign-in & account activ | - [ ] **Phase 3** — Location from IP (MaxMind GeoLite2), UA parsing library, CSV exp | DB-3 |
| 261 | Tenant Auth Events — sign-in & account activ | - [ ] **Phase 4** — Move failed-login history from platform into each company's log. | DB-3 |
| 262 | Tenant Auth Events — sign-in & account activ | - [ ] **Phase 5** — New-device / new-country alerts, "was this you?". | DB-3 |
| 263 | Tenant Auth Events — sign-in & account activ | - [ ] **Owner decisions open:** retention period, who can see the log, refresh loggi | DB-3 |
| 273 | Signup / Workspace Intake — existing-owner s | - [ ] **Active owner:** After appropriate ownership verification, show the existing  | DB-2 |
| 274 | Signup / Workspace Intake — existing-owner s | - [ ] **Suspended company:** Show contact-support message; support **email and phone | DB-2 |
| 275 | Signup / Workspace Intake — existing-owner s | - [ ] **Terminated / closed company:** Retain company tenant data **7 years after cl | DB-2 |
| 276 | Signup / Workspace Intake — existing-owner s | - [ ] **Safety:** Intake checks platform ownership only, never employee identities i | DB-2 |
| 277 | Signup / Workspace Intake — existing-owner s | - [ ] **Platform Admin dependency:** Build support contact settings, company status  | DB-2 |
| 295 | Load / Rate Confirmation — dispatcher verifi | - [ ] Require a deliberate acknowledgement of the **exact statement** when a dispatc | DI-4 |
| 296 | Load / Rate Confirmation — dispatcher verifi | - [ ] Bind the approval to the **server-authenticated user** (never a client-supplie | DI-4 |
| 297 | Load / Rate Confirmation — dispatcher verifi | - [ ] Record **field-level previous and approved values** for initial dispatcher cor | DI-4 |
| 298 | Load / Rate Confirmation — dispatcher verifi | - [ ] Write the approval and change audit **atomically with the successful Save**; n | DI-4 |
| 299 | Load / Rate Confirmation — dispatcher verifi | - [ ] Keep Re-parse proposal and field-level **Change** actions non-persistent until | DI-4 |
| 300 | Load / Rate Confirmation — dispatcher verifi | - [ ] Verify RBAC, tenant isolation, concurrency, form/verified-JSON alignment, fail | DI-4 |
| 314 | AGY architecture audit + API runtime safety  | - [ ] **P0-A — Environment security gate:** Explicit environment-name allowlists; un | SE-4 |
| 315 | AGY architecture audit + API runtime safety  | - [ ] **P0-B — Read-only tenant schema/revision inventory:** Check all ACTIVE/READY  | SE-4 |
| 316 | AGY architecture audit + API runtime safety  | - [ ] **P0-C — Silent-green tenant safety CI:** Replace dead-path scanning with live | SE-4 |
| 317 | AGY architecture audit + API runtime safety  | - [ ] **P0-D — Schema/data propagation impact audit:** Map field ownership, relation | SE-4 |
| 318 | AGY architecture audit + API runtime safety  | - [ ] **P1 — Provisioning READY validation, migration dry-run/backup/stop policy, Al | SE-4 |
| 319 | AGY architecture audit + API runtime safety  | - [ ] **P2 / HOLD — Fuel cross-DB transaction consistency, multi-worker outbox/SSE,  | SE-4 |
| 329 | Load parser — code notes from the docs clean | - [ ] **Remove Load Lab (owner decision 2026-11-16).** It is an older test pipeline, | LP-5 |
| 337 | Load parser — code notes from the docs clean | - [ ] Stale docstrings: `load_parser_mechanical_validation.py` ("not wired into prod | LP-5 |
| 351 | Load parser — side-by-side PDF evidence veri | - [ ] Temporary two-pane review UI | LP-2 |
| 352 | Load parser — side-by-side PDF evidence veri | - [ ] Left pane displays exact original uploaded PDF | LP-2 |
| 353 | Load parser — side-by-side PDF evidence veri | - [ ] Right pane displays editable parsed TruckERP fields | LP-2 |
| 354 | Load parser — side-by-side PDF evidence veri | - [ ] Preserve AI-original value when operator changes a parsed field | LP-2 |
| 355 | Load parser — side-by-side PDF evidence veri | - [ ] Record operator correction / accepted value | LP-2 |
| 356 | Load parser — side-by-side PDF evidence veri | - [ ] Support Save Draft from verified result | LP-2 |
| 357 | Load parser — side-by-side PDF evidence veri | - [ ] Support Create Load from verified result | LP-2 |
| 358 | Load parser — side-by-side PDF evidence veri | - [ ] Preserve/attach original PDF to resulting Load | LP-2 |
| 359 | Load parser — side-by-side PDF evidence veri | - [ ] Close/remove temporary verification workspace after Save/Create | LP-2 |
| 360 | Load parser — side-by-side PDF evidence veri | - [ ] Subsequent edits occur through normal Load page | LP-2 |
| 361 | Load parser — side-by-side PDF evidence veri | - [ ] Original PDF remains accessible as Load evidence | LP-2 |
| 362 | Load parser — side-by-side PDF evidence veri | - [ ] Define correction audit persistence/schema in implementation slice | LP-2 |
| 363 | Load parser — side-by-side PDF evidence veri | - [ ] Regression test that parser output cannot silently overwrite an operator corre | LP-2 |
| 381 | Fleet lease/rental company payments (owner-l | - [ ] In Fleet, `company`, `leased` and `rental` units have company-paid Fuel/Tolls/ | FL-4 |
| 387 | Owner-operator truck expense and driver-pay  | - [ ] Design and verify effective-dated O/O truck operating cost allocation (Fuel, p | OO-1 |
| 393 | Owner-operator fuel discount selection — Onb | - [ ] Add all four O/O fuel discount options to Onboarding hiring and HR/People revi | OO-1 |
| 394 | Owner-operator fuel discount selection — Onb | - [ ] **Fuel-card assignment administration and Person mismatch (owner-locked 2026-1 | OO-1 |
| 400 | Fuel processed-row verified links and inline | - [ ] In processed Fuel list, show card's **last four digits** beside Unit (verified | FU-1 |
| 551 | Dispatch vs Dashboard — owner decision 2026- | - [ ] **Code conflicts with the rule (report-first, no code until approved):** the l | DI-1 |
| 557 | CI config guard | - [ ] **CI:** `.github/workflows/config_guard.yml` accepts an update to `docs/CONFIG | QA-5 |
| 563 | Tech debt — pytest warnings on the login smo | - [ ] The two canonical login smoke tests print many deprecation warnings (Pydantic  | QA-5 |
| 571 | DL parser — code notes from the docs cleanup | - [ ] **Canadian AAMVA dates:** `app/services/dl_pdf417.py` `_parse_date` tries `%Y% | DL-2 |
| 572 | DL parser — code notes from the docs cleanup | - [ ] **Legacy endpoints:** `app/routers/onboarding.py` — `POST /api/v1/onboarding/d | DL-3 |
| 578 | Onboarding — code vs owner rules (2026-11-16 | - [ ] **Left over from the hard rule (owner 2026-11-20, `docs/owner_instructions/202 | ON-4 |
| 580 | Onboarding — code vs owner rules (2026-11-16 | - [ ] **Role-specific tweaks to the HR, Mechanic, Payroll, Safety, Office Admin and  | ON-9 |
| 581 | Onboarding — code vs owner rules (2026-11-16 | - [ ] **People page RBAC:** every section (compensation etc.) is shown to anyone who | RB-1 |
| 585 | People — code notes from the docs cleanup (2 | - [ ] **FROZEN (owner 2026-11-16) — "+ Add person" temporary-access invite (owner 20 | PE-2 |
| 586 | People — code notes from the docs cleanup (2 | - [ ] **Dead company-profile fallback flags:** `company_phone_is_fallback`, `company | PE-5 |
| 587 | People — code notes from the docs cleanup (2 | - [ ] **Employment relationship code alignment:** `app/schemas/driver_person_extensi | PE-5 |
| 593 | RBAC — Casbin (`app/authz/`) | - [ ] **Design** — merge the owner's RBAC logic onto Casbin (MASTER §3–§6): areas/fi | RB-1 |
| 594 | RBAC — Casbin (`app/authz/`) | - [ ] **Legacy (non-Casbin stored RBAC) — remove, report-first, no code until approv | RB-2 |
| 595 | RBAC — Casbin (`app/authz/`) | - [ ] Casbin pilots (Loads, Dispatch) are built and **off**; live pilot-on proof sti | RB-1 |
| 612 | AUTH SECURITY HARDENING — PARKED | - [ ] **HSTS** — The site does not send the HSTS header (hard to undo once browsers  | SE-2 |
| 613 | AUTH SECURITY HARDENING — PARKED | - [ ] **A3 (P1)** — Credential sync / authority (tenant vs platform mirror) per iden | SE-2 |
| 614 | AUTH SECURITY HARDENING — PARKED | - [ ] **A4 (P2)** — Workspace reset routing / `tenant_id=null` on public allowlist p | SE-2 |
| 615 | AUTH SECURITY HARDENING — PARKED | - [ ] **A5 (P2)** — Logout vs JWT/refresh revocation policy | SE-2 |
| 616 | AUTH SECURITY HARDENING — PARKED | - [ ] **A6 (P2)** — bcrypt 72-byte truncation; compatibility-preserving fix | SE-2 |
| 617 | AUTH SECURITY HARDENING — PARKED | - [ ] **A7 (P3)** — JWT decode required claims (`exp`, `sub`, type, `sv`, tenant bin | SE-2 |
| 618 | AUTH SECURITY HARDENING — PARKED | - [ ] **A8** — Invite acceptance may reactivate suspended users. **Do this with the  | PE-2 |
| 658 | Owner decisions 2026-12-07 (onboarding, cred | - [ ] **Fleet audit (approved scope, separate Fleet task, not built):** audit truck/ | FL-3 |
| 659 | Owner decisions 2026-12-07 (onboarding, cred | - [ ] **Licence renewal from People: screen** — backend built 2026-12-07 (Onboarding | PE-3 |
| 660 | Owner decisions 2026-12-07 (onboarding, cred | - [ ] **Temporary driving authorization: Safety consumer and People screen** — backe | PE-3 |
| 661 | Owner decisions 2026-12-07 (onboarding, cred | - [ ] **Agreement tables (approved: `compensation_agreements`, `agreement_signatures | ON-3 |
| 662 | Owner decisions 2026-12-07 (onboarding, cred | - [ ] **Agreement workflow (rules approved, schema awaiting owner review):** Onboard | ON-3 |
| 663 | Owner decisions 2026-12-07 (onboarding, cred | - [ ] Applications 128 and 129 (persons 130, 131): licence numbers `TEST-A1234-56789 | ON-13 |
| 667 | Driver assignment eligibility tests are outd | - [ ] All 10 tests in `tests/test_driver_assignment_eligibility.py` fail: they send  | QA-3 |

## 4. Email design discrepancy (full investigation)

**Approved or proposed visual design.** `docs/email/company_email_settings.html` (commit 6b71eaa) is the owner-approved page. It contains an OAuth button: when the chosen provider is Google or Microsoft, 'Sign in with Google / Microsoft' replaces the password box and a 'Use a password instead' link appears (lines 85-87, 296, 322-336). The button is a simulation: clicking it only sets a flag and shows a toast. Its implementation notes (line 228) say: *'Existing OAuth connections are read-only today. If sending through OAuth needs new scopes or consent, stop and report before building it.'* A second, earlier design file (COMPANY_EMAIL_SETTINGS_UI_INSTRUCTIONS.md, deleted in d474c7fa) also said 'For OAuth providers use their appropriate authorization flow' and 'password or OAuth'.

**Actual implementation.** `apps/web/src/pages/CompanyEmailSettingsPage.tsx` (d474c7fa) is password-only: no OAuth text, no button. The deployed Demo bundle has no 'Sign in with Google' string. The routing, department accounts, Test/Edit/Disable/Delete, skippable setup step and disabled-to-master / failed-on-hold rules are built.

**Existing OAuth infrastructure** (all inbound/read-only, all still present): `app/services/gmail_oauth.py` (scopes gmail.readonly, userinfo.email), `microsoft_oauth.py` (offline_access, Mail.Read, User.Read, openid, profile), `gmail_watch.py`, `microsoft_graph_sync.py`, `email_providers/microsoft365_adapter.py`, the 1,696-line `app/routers/admin_email_config.py` with authorize/callback/sync routes, the older UI at `/admin/settings/email` (`AdminEmailConfigPage.tsx` and `components/email-config/`), settings `GOOGLE_CLIENT_ID/SECRET`, `MICROSOFT_CLIENT_ID/SECRET` and callback URLs, `scripts/ssm_add_google_oauth.sh`, and the em03 schema (`auth IN ('oauth2','password')`, credential kind `oauth_refresh_token`). No send scope, no XOAUTH2 or Gmail/Graph send call, and no OAuth path in `app/services/email_send/` exist.

**Decisions to defer, and who authorized them.**
| Time (2026-12-13, UTC) | Source | What it says |
|---|---|---|
| 07:05 | final-spec instruction, line 13 | Owner: 'If OAuth sending (Google/Microsoft) needs new scopes or consent, stop and report before building it.' |
| 07:05 | commit d474c7fa | Page built without OAuth; INDEX row: 'OAuth sign-in NOT built: needs new scopes, reported' |
| 07:28 | followup-cleanup item 6 (202df852) | Owner: 'Google/Microsoft sign-in: do not build it. Add a TODO item…' |
| 07:28 | TODO.md | Item added as instructed |
**Was it owner-authorized?** The *omission* was permitted in advance by the stop-and-report clause only if the agent stopped and reported before shipping; the record shows it shipped and reported afterwards in the INDEX row and, per the follow-up, in a terminal report I cannot see. The *deferral* was then explicitly ordered by the owner at 07:28. So the deferral is owner-authorized; the 23-minute window in which the page was deployed without the button and without a recorded owner decision is the only gap.

**Residual discrepancy to resolve.** The approved page file still shows the OAuth button, while the owner now says not to build it. The 'one design only' rule means the HTML spec and the build differ. Decision D3 in section 7 covers it (update the spec to drop or grey the button, or keep it as the future design).

## 5. dev_lab router, HSTS and the CI configuration guard: actual exposure

### 5.1 Temporary dev_lab router — severity: Low to Medium (Demo only)
- **What it is:** `app/routers/dev_lab.py`, included at `app/main.py:171-172`, public routes registered in `app/authz/routes.py:454-458` and a tenant-middleware bypass at `app/middleware/tenant_context.py:83`. Marked TEMPORARY, created 2026-12-08 for the licence-detection experiments; the file says remove it when the owner says the experiments are over.
- **Live check (Demo, 2026-12-13):** `GET https://demo.truckerp.me/api/v1/dev-lab/` answers 200 (the access-code form); `GET /api/v1/dev-lab/file/results/x` answers 404 without the cookie. So the entry form is reachable by anyone on the internet.
- **Controls:** host check (`tenant_slug == 'demo'`, else 404); constant-time code comparison; 8 wrong codes per client address per 15 minutes (counter in process memory, client from X-Real-IP, so it resets on restart and is bypassable by changing address); HttpOnly, Secure, SameSite=Strict cookie scoped to the path; no listing or file access without the cookie (404); uploads accept only images/PDF by content sniff, 9 MB max; path traversal guarded (INDEX says tested). The code itself lives on the server (not read, correctly).
- **What is exposed if the code leaks or is guessed:** the results folders hold experiment output including real driving-licence images (the repo copies are redacted; the Demo copies are unredacted per INDEX), and an authenticated visitor can write files to Demo storage (images/PDF only). It grants no application access.
- **Not exposed:** production companies (host check), the database, application sessions.
- **Recommendation:** treat removal as owner decision D16: remove router, include, route rows, middleware line and test row together when the licence experiments end; until then change the code if it was ever shared in chat, and keep the results free of personal data.

### 5.2 Missing HSTS — severity: Low (Demo), Medium before production
- **Live check:** `curl -I https://demo.truckerp.me/` returns no Strict-Transport-Security header, and none of X-Frame-Options, Content-Security-Policy, X-Content-Type-Options or Referrer-Policy either. `http://` answers 301 to https. No HSTS in `infra/nginx/default.conf`, `nginx.conf` or application code.
- **Actual exposure:** a first-time visitor on a hostile network can be downgraded to HTTP before the 301 (SSL-stripping). Cookies are Secure (SECURE_COOKIES true) and HttpOnly, which limits cookie theft. Missing clickjacking and content-type headers are a separate gap.
- **Why it was not added:** TODO 'AUTH SECURITY HARDENING — PARKED' records that HSTS is hard to undo once browsers have seen it; it needs owner approval (D17).
- **Recommendation:** start with a short max-age on Demo, no includeSubDomains, raise after a week; add the four basic headers in the same CONFIG-CHANGE commit.

### 5.3 CI configuration guard — severity: Low
- **What it does:** `.github/workflows/config_guard.yml` runs on every push to main and every PR; if a protected file changes (docker-compose files, .env*, infra/nginx/*, ssm scripts, secrets) it requires 'CONFIG-CHANGE:' in the PR title or a commit message, or a changed file named `docs/CONFIG_CHANGE_APPROVAL.md`.
- **What is wrong:** (1) that approval file does not exist and was deleted on purpose, but the workflow still accepts any commit that adds a file by that name (lines 3 and 91); (2) it runs after the push because the project pushes straight to main, so it can report but never block; (3) it does not protect the root `nginx.conf`, `.github/workflows/*` itself or `tools/run_tests.sh`.
- **Is it broken?** It functions: all of the last 100 runs succeeded, and the only protected change in the last week (db91d90a, 2026-12-10) carried the 'CONFIG-CHANGE:' prefix. 'Broken' is therefore the dangling approval path and the lack of enforcement, not a failing job.
- **Recommendation:** remove the file-name approval option (a one-line edit that itself is a protected change), add the missing paths; consider branch protection later.

## 6. Implementation that contradicts an explicit owner instruction

| # | Instruction | What the code or record shows | Severity |
|---|---|---|---|
| C1 | final-spec (2026-12-13): 'Build it exactly… If something can't be built as shown, stop and report.' | Page deployed without the OAuth button before any recorded owner decision; the owner then ordered 'do not build it' at 07:28. Spec file still shows the button. | Low (resolved by the later instruction) |
| C2 | CLAUDE.md demo rule (2026-12-05): 'Data on Demo must look real; never TEST- names' and tests must clean up | TODO lists tests that still leave `@test.invalid` people and applications on Demo (QA-1, QA-4); applications 128/129 carry `TEST-A1234-…` licence numbers (ON-13). | Medium |
| C3 | followup-cleanup (2026-12-13) items 4 and 5: give click steps; remove listed leftovers from Demo and list exactly what was removed | Commit 202df852 contains only TODO, docs and the deleted page file; no record of the Demo removal (mailbox id 5, `@test.invalid` rows, applications 645-647) or of the click steps in the repo. Cannot confirm either way without a database query. | Medium (unverified) |
| C4 | 2026-12-13-redeploy-ui-demo: 'Do not proceed with HR, Payroll or Dispatch integration until I approve the new page' | Department wiring was committed in the same release (d474c7fa, HR remapping). The later 'you wire them' instruction (wire-departments) may authorize it; order of the two is not timestamped in INDEX. | Low, unclear |
| C5 | 2026-12-06 owner-operator application invite: add Owner-Operator in the invite options | Implemented, but gated by an environment flag with Demo default; INDEX and TODO describe it as disabled. No contradiction with the owner, but the record is false. | Low |
| C6 | 2026-12-10-build-upcoming-pay etc.: INDEX says 'BUILT, NOT DEPLOYED' | The deployed Demo bundle already contains 'Pay is behind by'. Deployment happened without the INDEX being updated (owner rule: update INDEX status in the same commit as the work). | Low |
| C7 | 2026-12-07 final-decision/correction: no identity matching, no tick box | Verified compliant: no identity-matching code remains. | None |
| C8 | 2026-12-02 work order rule: update the status column in the same commit | Items 8b, 11, 14 and 15 are OPEN and consistent; but several INDEX rows are stale (see section 8). | Process |
No implementation was found that overrides an owner instruction on money, security or data, other than C2 and the unverified C3.

## 7. Owner decisions (18, numbered)

Each of the 18 consolidates one or more items classified 'Blocked by owner decision' (or the decision that unblocks a deferred item). Two blocked items are not a question I can frame as a choice and are listed after the decisions: PE-6 (owner-defined safety policy S-1..S-4) and DB-1 (database step 6, reset of real databases). Other approvals not counted: Tenant Auth Events retention and platform-table drops.

### D1. Do you accept the new Company Email Settings page (/admin/settings/company-email) as built?
- **Exact question:** Do you accept the new Company Email Settings page (/admin/settings/company-email) as built?
- **Background:** Deployed to Demo 2026-12-13 (d474c7fa); you said you would test it yourself and that no departmental integration goes further until you approve.
- **Options:** A) Accept as built. B) Accept with changes (list them). C) Reject.
- **Consequences:** A unlocks removal of the legacy email system (D2) and the Action Required wiring. B/C delay both and leave two live systems.
- **My recommendation:** A after your click-through; I can give the exact steps again.
- **Dependencies affected:** EM-1, EM-2, EM-4, EM-6
- **Previously answered elsewhere?** Partly: followup-cleanup item 4 says you will do the steps yourself; no acceptance recorded.

### D2. May the legacy email backend be removed, and the dead SSM COMPANY_SMTP_* parameters deleted?
- **Exact question:** May the legacy email backend be removed, and the dead SSM COMPANY_SMTP_* parameters deleted?
- **Background:** TODO lists three tables, two routers, services, models, tests and API calls; you said not now, only after acceptance (followup-cleanup item 2).
- **Options:** A) Remove all after D1. B) Remove code first, drop tables later. C) Keep until production.
- **Consequences:** A removes the old mailbox-access routes (smaller attack surface) but is not reversible; C keeps duplicate code and two senders.
- **My recommendation:** B: code first, tables in a separate approved migration.
- **Dependencies affected:** EM-2
- **Previously answered elsewhere?** Answered in part: 'after the owner accepts the new page'.

### D3. Build OAuth sending for Gmail and Microsoft 365, and what happens to the button in the approved page file?
- **Exact question:** Build OAuth sending for Gmail and Microsoft 365, and what happens to the button in the approved page file?
- **Background:** You ordered 'do not build it' on 2026-12-13 (followup-cleanup item 6). Existing OAuth is read-only; sending needs new scopes, re-consent and, for Google, verification. The approved HTML still shows the button.
- **Options:** A) Keep deferred, edit the HTML spec to remove the button. B) Keep deferred, keep the HTML as the future design with a note. C) Start now: choose Gmail/Graph API or SMTP XOAUTH2 and begin Google verification.
- **Consequences:** A/B change nothing in the build. C needs new scopes, every connected company must re-consent, Google review can take weeks, Microsoft needs per-tenant admin consent in some companies.
- **My recommendation:** B now; revisit C when a real customer cannot use app passwords.
- **Dependencies affected:** EM-3
- **Previously answered elsewhere?** Yes for deferral (item 6). Not answered: what to do with the HTML spec or when to build.

### D4. Do you confirm the email physical design was approved, and will you re-send the original investigation instruction?
- **Exact question:** Do you confirm the email physical design was approved, and will you re-send the original investigation instruction?
- **Background:** INDEX rows still say physical design approval NOT DONE although the schema (em03) and page are live; the original 2026-12-12 investigation instruction was never received.
- **Options:** A) Confirm approval and close the stale rows. B) Re-open the design. C) Re-send the original instruction, or declare it unnecessary.
- **Consequences:** A cleans the record. B stops work already on Demo.
- **My recommendation:** A, and declare C unnecessary since the reports and build exist.
- **Dependencies affected:** EM-8, EM-9, EM-10
- **Previously answered elsewhere?** Partly: email-implementation-authorization says 'The database foundation is approved to proceed'.

### D5. Approve the AWS IAM policy for the email credential store and the separate email worker container?
- **Exact question:** Approve the AWS IAM policy for the email credential store and the separate email worker container?
- **Background:** Policy file prepared (not applied); worker compose file exists with limits and health check; SSM store tested only against stubs.
- **Options:** A) Approve both now (Demo). B) Approve the policy only. C) Defer.
- **Consequences:** Without them department mailboxes cannot keep passwords the approved way and sends depend on the API process.
- **My recommendation:** A for Demo, a read-through of the policy first.
- **Dependencies affected:** EM-5, EM-11
- **Previously answered elsewhere?** No.

### D6. Authorise the email consolidation build list (required-email registry, copy-link, person email history, seven-year retention check)?
- **Exact question:** Authorise the email consolidation build list (required-email registry, copy-link, person email history, seven-year retention check)?
- **Background:** TODO marks all four as blocked until you approve the physical design; decisions N-5, N-7, O-3 are recorded.
- **Options:** A) Authorise in order. B) Authorise retention check only. C) Hold.
- **Consequences:** Retention is a compliance question; the others are convenience.
- **My recommendation:** B first.
- **Dependencies affected:** EM-7
- **Previously answered elsewhere?** Decisions recorded; build authorisation not given.

### D7. Accept the offer and signing flow, and when may Driver Inc, Owner-Operator and non-driver hires be required to sign too?
- **Exact question:** Accept the offer and signing flow, and when may Driver Inc, Owner-Operator and non-driver hires be required to sign too?
- **Background:** Company Driver offers are gated: approval refuses until signed. Driver Inc, Owner-Operator and other roles are exempt because no agreement text exists. Not built: drawn signature, TD1, direct deposit, Driver Inc/OO wording.
- **Options:** A) Accept Company Driver flow; commission wording for the other types next. B) Require signatures for all types once text exists. C) Keep the exemption.
- **Consequences:** A/B close the 'temporary exception' TODO; C leaves hires without a signed agreement.
- **My recommendation:** A now; B when the wording is approved.
- **Dependencies affected:** ON-1, ON-2, ON-3
- **Previously answered elsewhere?** Partly: final-approval instruction defines the order; acceptance of the built flow not recorded.

### D8. Authorise rules 2-5 of the post-hire compensation lock and the raise corrections?
- **Exact question:** Authorise rules 2-5 of the post-hire compensation lock and the raise corrections?
- **Background:** Investigation reported; compensation changes through People are limited; RBAC explicitly out of scope.
- **Options:** A) Go on the proposed scope. B) Narrow it. C) Hold.
- **Consequences:** Without them a hired person's terms can be edited without the intended trail.
- **My recommendation:** A.
- **Dependencies affected:** ON-6, ON-7
- **Previously answered elsewhere?** Partly: clarification 2026-12-12 answers scope but 'waits for the owner's go'.

### D9. Answer the approve-check questions (work order Item 8a: 9 questions) so 8b can be built?
- **Exact question:** Answer the approve-check questions (work order Item 8a: 9 questions) so 8b can be built?
- **Background:** 8a is live; 8b (Fix / Ignore / Request list and the Request email) needs those answers: missing hire/start-date checks, what counts as optional details and required documents.
- **Options:** A) Answer now. B) Take the proposed defaults.
- **Consequences:** Unanswered questions keep 8b and the Request email unbuilt.
- **My recommendation:** B, you review the screen.
- **Dependencies affected:** ON-5
- **Previously answered elsewhere?** Partly in the work order.

### D10. Approve the Dispatch screen design and authorise the 2026-12-04 Dispatch business rules (planning ahead, legs as Trips, empty miles, Friday city/highway rule)?
- **Exact question:** Approve the Dispatch screen design and authorise the 2026-12-04 Dispatch business rules (planning ahead, legs as Trips, empty miles, Friday city/highway rule)?
- **Background:** V28 layout is on Demo; you have not approved it. The rules are in the Load/Trip MASTER; code still allows one planned Trip; the Friday scenario awaits approval.
- **Options:** A) Approve design, authorise rules in the order of the MASTER. B) Approve design only. C) Hold.
- **Consequences:** Core operations screen; each unbuilt rule means manual workarounds.
- **My recommendation:** B now, then one rule at a time.
- **Dependencies affected:** DI-1, DI-3, DI-2
- **Previously answered elsewhere?** No.

### D11. Decide company payday setting, statement open questions and Driver Inc settlement eligibility?
- **Exact question:** Decide company payday setting, statement open questions and Driver Inc settlement eligibility?
- **Background:** Payday setting is not built (pay dates computed from each person's start date). Open questions: trip number format, conversion line, vacation line, employee tax, HST; Driver Inc eligibility has no rule.
- **Options:** A) Specify now. B) Approve defaults from Payroll MASTER 3D.
- **Consequences:** Without it payrolls cannot be locked or approved.
- **My recommendation:** B for payday; A for eligibility.
- **Dependencies affected:** PA-4, PA-5, PA-6
- **Previously answered elsewhere?** Partly (3D is Mon-Sun).

### D12. Which expense/deduction design stands: the TODO 'expense_types' design or the built pc02 charges tables? Drop pay_profiles?
- **Exact question:** Which expense/deduction design stands: the TODO 'expense_types' design or the built pc02 charges tables? Drop pay_profiles?
- **Background:** pc02 (pay_charge_types, pay_charges) is on Demo; the TODO says nothing is authorised. pay_profiles model/routes are already gone; the table remains.
- **Options:** A) pc02 is the design; delete the TODO section. B) Rebuild to the TODO design. C) Extend pc02.
- **Consequences:** B discards deployed work; A is the least change.
- **My recommendation:** A or C.
- **Dependencies affected:** PA-2, PA-3
- **Previously answered elsewhere?** No.

### D13. Owner-Operator: enable invitations beyond Demo, and decide toll payer, settlement, fuel discount, and the hired-driver (CRA) question?
- **Exact question:** Owner-Operator: enable invitations beyond Demo, and decide toll payer, settlement, fuel discount, and the hired-driver (CRA) question?
- **Background:** Invites are enabled only for slug demo by environment flag. Open: who pays tolls, admin surcharge, how OO drivers are employed.
- **Options:** A) Keep Demo-only. B) Enable broadly. C) Decide the business rules first.
- **Consequences:** B before settlement rules risks onboarding OOs who cannot be paid correctly.
- **My recommendation:** A until the accountant answers the CRA question.
- **Dependencies affected:** OO-1, OO-2, TO-1
- **Previously answered elsewhere?** Partly.

### D14. Fuel reports, line-by-line reassignment and Fleet rules still open (ownership history on create, registration expiry, unit-number rule)?
- **Exact question:** Fuel reports, line-by-line reassignment and Fleet rules still open (ownership history on create, registration expiry, unit-number rule)?
- **Background:** Design pending since 2026-12-03; Fleet rules owner-approved 2026-11-14/15 but unbuilt in part.
- **Options:** A) Design first. B) Build the Fleet items now.
- **Consequences:** Wrong fuel attribution and fleet data gaps.
- **My recommendation:** B for Fleet, A for fuel.
- **Dependencies affected:** FU-1, FL-1, FL-3
- **Previously answered elsewhere?** Fleet rules yes; fuel design no.

### D15. RBAC: when to switch Casbin enforcement on, and when to unfreeze the 'Add person' invite?
- **Exact question:** RBAC: when to switch Casbin enforcement on, and when to unfreeze the 'Add person' invite?
- **Background:** casbin_enforcement defaults off; Add person frozen until RBAC; People page shows all sections to anyone who can open it.
- **Options:** A) Schedule RBAC now. B) Keep parked.
- **Consequences:** Until RBAC is on, section-level access is not enforced.
- **My recommendation:** A before production.
- **Dependencies affected:** RB-1, PE-2
- **Previously answered elsewhere?** Yes: frozen until RBAC.

### D16. Remove the temporary dev_lab router now?
- **Exact question:** Remove the temporary dev_lab router now?
- **Background:** Live on Demo at /api/v1/dev-lab/ behind an access code; created for the DL experiments.
- **Options:** A) Remove. B) Keep until the scanner work ends. C) Keep, change the code.
- **Consequences:** A removes the only public unauthenticated form.
- **My recommendation:** B with a changed code, then A.
- **Dependencies affected:** SE-3
- **Previously answered elsewhere?** Yes: 'remove when the owner says'.

### D17. Approve HSTS and the basic security headers, and the parked auth hardening A3-A7?
- **Exact question:** Approve HSTS and the basic security headers, and the parked auth hardening A3-A7?
- **Background:** No HSTS or other headers on Demo; A3-A7 parked, issue-by-issue approval required.
- **Options:** A) Approve HSTS (short max-age) now. B) Wait until production. C) Approve one by one.
- **Consequences:** Downgrade risk on first visit; HSTS is hard to undo.
- **My recommendation:** A with a short max-age, C for A3-A7.
- **Dependencies affected:** SE-2
- **Previously answered elsewhere?** Yes: parked.

### D18. Close the stale INDEX rows, approve Demo cleanup, and set the smoke-test records policy?
- **Exact question:** Close the stale INDEX rows, approve Demo cleanup, and set the smoke-test records policy?
- **Background:** About 20 rows are OPEN though their work is done or superseded; Demo has junk rows (applications 449-460, tokens 253-275) and TEST- licence numbers; smoke tests deferred with options A/B/C.
- **Options:** A) I mark the rows SUPERSEDED/DONE as listed in section 8. B) You review first. C) Leave.
- **Consequences:** Stale rows mislead the next session.
- **My recommendation:** A after your read of section 8; cleanup only with your go-ahead.
- **Dependencies affected:** PR-1, PR-3, PR-4, ON-13, OD items
- **Previously answered elsewhere?** Partly (cleanup lists need a go).

Items classified Blocked by owner decision and their decision: EM-2 -> D1,D2; EM-7 -> D6; EM-8 -> D4; EM-9 -> D4; EM-11 -> D5; ON-6 -> D8; ON-13 -> D18; PA-5 -> D11; PA-6 -> D11; DI-3 -> D10; FU-1 -> D14; TO-1 -> D13; OO-2 -> D13; SE-3 -> D16; PR-3 -> D18; PR-4 -> D18. Not covered by D1-D18: PE-6, DB-1.

## 8. Duplicates, outdated and completed-but-open (verified)

| Where | Says | Verified fact |
|---|---|---|
| TODO 'Compensation agreement PDF NOT BUILT' | not built | Built: offer, resend, withdraw routes; approval gate for Company Drivers (ON-1) |
| TODO 'Agreement tables: No migration yet' | no migration | ag01 and pf02 exist (ON-3) |
| TODO 'Licence renewal from People: no screen' | no screen | Bundle contains Replace/Temporary licence screens (PE-3) |
| TODO 'Legacy RBAC files — remove' | files exist | No app/authz/rbac_*.py (RB-2) |
| TODO 'Delete pay_profiles model and CRUD' | model, routes | Gone; only the table remains (PA-3) |
| TODO DL 'legacy endpoints /driver-license/ocr, /confirm' | present | Not in app/ (DL-3) |
| TODO DL 'Canadian dates %d%m%Y' | present | Pattern absent (DL-2) |
| TODO People 'EMPLOYMENT_RELATIONSHIP_TYPES company_driver/owner_operator' | old set | Now employee/driver_inc/owner_operator in person_work_details.py (PE-5) |
| TODO Fleet 'rental is NEW' | not allowed | In OWNERSHIP_TYPES (FL-1) |
| TODO Fuel adjustments / BVD hardening | docs exist | Referenced files do not exist (FU-2) |
| INDEX/TODO Owner-Operator invite 'disabled, 422' | disabled | Enabled for slug demo, 403 elsewhere (OO-1) |
| INDEX 2026-12-10 build-upcoming-pay 'NOT DEPLOYED' | not deployed | Bundle already has 'Pay is behind by' (PE-4) |
| INDEX 2026-12-07-final-approval... 'steps 2-7 NOT started' | not started | agreement tables and offer flow built (ON-3) |
| INDEX Email OPEN rows, 2026-12-07-deploy-09727269 'IN PROGRESS', foundation scenario x7, consolidation-approved, functional-preservation-report, owner-operator plan/approved/trace, load-parser-currency-first, pay-shows/upcoming/pay-behind | OPEN | Superseded by later rows or merged work (OD items) |
| Phase 1 report items FL-2, DI-2, DI-7, OO-1, ON-10, EM-6 | as in Phase 1 | Corrected in section 2 |

## 9. Dependencies between modules

- ON-1 (offer accepted) -> ON-2 (remove the exemption) -> DI-2 (dedicated equipment after hire) and ON-3 (TD1, bank).
- EM-1 accepted (D1) -> EM-2 removal -> EM-7 consolidation list; EM-4 department sends -> Onboarding offers/invites, Payroll rate notice, People raise (ON-7).
- PA-4 payday setting -> PE-4 upcoming pay -> ON-5 approve check (payday required) -> hiring.
- OO-1 -> FL-1 owner picker, FU-1 ownership history, TO-1 toll payer, PA-5 currency eligibility.
- RB-1 (Casbin) -> PE-2 Add person, DB-3 auth events visibility, DI-6 Integrity Gold, ON-4 People page sections.
- LP-* -> DI-4 acknowledgement -> DI-1 Dispatch.
- PII key presence (memory: present 2026-12-11, encryption not verified) -> ON-3 TD1 and bank data.

## 10. Failing-test reconciliation (unchanged from Phase 1)

11 failing cases = 3 (`test_dl_capture.py`) + 1 (`test_approve_check.py`) + 7 (`test_hiring_edge_cases.py`: 3 single cases + `committed` True/False + `route` application/intake). The earlier '5' is the number of functions in the hiring file; the missing two are the second case of each of its two `@pytest.mark.parametrize` functions (the file has exactly 2 parametrize markers). Counted from source; not run. Separate older lists called '11' (INDEX 2026-12-05 driver-inc report), the ~20 baseline failures of 2026-12-07 (QA-2) and the 10 eligibility tests (QA-3) are different sets.

## 11. Item register (82)

Fields per item: classification, implementation status, deployment status, owner acceptance, verification evidence, then the eight requested fields.

### Email

#### EM-1 — Implemented — awaiting Demo acceptance (priority P1, evidence C)
- **Implementation / Deployment / Owner acceptance:** Built / Demo: web bundle (index.html Last-Modified 2026-12-13 07:06, 1 min after d474c7fa) contains 'Create another one'; API side not independently probed / Pending (owner browser test)
- **Verification (Phase 2):** CompanyEmailSettingsPage.tsx and route present; live Demo bundle string present; d474c7fa on origin/main
- **Reference and source document:** INDEX 2026-12-13-company-email-settings-final-spec; docs/email/company_email_settings.html; commit d474c7fa
- **Original requirement:** Company Email Settings page exactly as the approved page: optional master, multi-select department accounts, Test/Edit/Disable/Delete, skippable at signup, disabled dept -> master, failed -> hold.
- **Current implementation:** Built and deployed to Demo as d474c7fa; browser and invite checks run (per INDEX). Route /admin/settings/company-email; em03 tables + send queue. Files and migrations em01-em03 present.
- **What remains outstanding:** Owner browser acceptance; Demo cleanup of my test leftovers and owner click steps (followup-cleanup items 4-5, status not recorded).
- **Dependencies:** EM-2 (removal waits on this)
- **Owner decision required:** Yes: accept the page
- **Risk if left unfinished:** Old and new email systems both live; two send paths can diverge.
- **TODO.md lines mapped:** none (source is INDEX or prose)

#### EM-2 — Blocked by owner decision (priority P2, evidence C)
- **Implementation / Deployment / Owner acceptance:** Not removed (by instruction) / Legacy routes still included in app/main.py (admin_email_config and admin_company_email routers) and live / Owner: remove only after accepting new page
- **Verification (Phase 2):** All five legacy backend files exist; main.py:211-212 includes both routers
- **Reference and source document:** TODO.md 'Email: legacy code to remove'; INDEX 2026-12-13-followup-cleanup
- **Original requirement:** After acceptance, remove old tables (tenant_company_mailboxes, tenant_company_email_mappings, tenant_company_mailbox_access), routes, services, send_company_email, old tests and old api.ts calls; new drop migration.
- **Current implementation:** Nothing removed. Verified still present: app/routers/admin_company_email.py, services/company_email_settings.py, services/tenant_email.py, utils/tenant_smtp.py, models/tenant_company_email.py (INDEX: legacy page file and mailbox-access files already deleted in 202df852).
- **What remains outstanding:** Whole removal list plus dead SSM COMPANY_SMTP_* parameters (needs owner approval to delete).
- **Dependencies:** EM-1 accepted
- **Owner decision required:** Yes: acceptance, then SSM deletion approval
- **Risk if left unfinished:** Dead code with live routes: an old route can still send mail or expose mailbox data.
- **TODO.md lines mapped:** 21, 22, 23, 24, 25, 26

#### EM-3 — Intentionally deferred (priority P3, evidence C)
- **Implementation / Deployment / Owner acceptance:** Not built — owner instruction / N/A / Owner-authorized deferral: 2026-12-13-followup-cleanup item 6 'Google/Microsoft sign-in: do not build it'
- **Verification (Phase 2):** Instruction text read in full. The approved design file docs/email/company_email_settings.html still shows the button
- **Reference and source document:** TODO.md 'OAuth sending for Gmail / Microsoft 365'; INDEX final-spec row
- **Original requirement:** OAuth sending for Gmail and Microsoft 365.
- **Current implementation:** Not built. Owner instruction 2026-12-13-followup-cleanup item 6 (saved 202df852, 07:28) says: 'Google/Microsoft sign-in: do not build it' and add the TODO line; the TODO line exists. The earlier final-spec instruction (07:05) said to stop and report if OAuth needed new scopes.
- **What remains outstanding:** New send scopes, consent flow, Google verification.
- **Dependencies:** EM-1
- **Owner decision required:** Yes: go-ahead and Google verification route
- **Risk if left unfinished:** Customers whose providers disable app passwords cannot send.
- **TODO.md lines mapped:** 45

#### EM-4 — Implemented — awaiting Demo acceptance (priority P2, evidence I)
- **Implementation / Deployment / Owner acceptance:** Built / INDEX: deployed with d474c7fa; not independently confirmed / Pending
- **Verification (Phase 2):** department.py exists; INDEX says 19/0 on disposable DB; call sites not re-read
- **Reference and source document:** INDEX 2026-12-13-wire-departments, department-boundaries, department-ownership-corrections
- **Original requirement:** Five business sends (offer, rate notice, onboarding invite, licence-photo link, document requests) route through department.py: module route, else master, else blocked and shown.
- **Current implementation:** Built, committed; deployed with d474c7fa per final-spec row. Strict sender rules, no hardcoded info@.
- **What remains outstanding:** Action Required panel inside each module page; dispatch / payroll / accounting have no email sends in code yet; old send path kept until EM-2.
- **Dependencies:** EM-1, EM-2
- **Owner decision required:** No
- **Risk if left unfinished:** Blocked sends are visible only on the shared panel.
- **TODO.md lines mapped:** none (source is INDEX or prose)

#### EM-5 — Partially implemented (priority P2, evidence C)
- **Implementation / Deployment / Owner acceptance:** Prepared, not confirmed running / Unknown (containers not inspected — memory rule: no container reads without instruction) / N/A
- **Verification (Phase 2):** docker-compose.email-worker.yml exists with mem_limit 192m and a healthcheck
- **Reference and source document:** TODO.md 'Email consolidation' (N-8); INDEX application-integration-zayan item 3
- **Original requirement:** Separate email worker container from the existing image (compose service, health check, limits, replicas).
- **Current implementation:** Worker, overlay and start script prepared, NOT built or started (per INDEX). docker-compose.email-worker.yml exists.
- **What remains outstanding:** Build, start, health check, resource limits; approval to touch containers.
- **Dependencies:** EM-1
- **Owner decision required:** Yes: container change approval
- **Risk if left unfinished:** Sends depend on a worker that is not running as its own service.
- **TODO.md lines mapped:** 52

#### EM-6 — Partially implemented (priority P2, evidence C)
- **Implementation / Deployment / Owner acceptance:** Component built but not mounted / Not in Demo bundle (string absent; component imported by no page) / N/A
- **Verification (Phase 2):** apps/web/src/components/EmailActionRequired.tsx is imported by nothing except itself; 'Action Required' text absent from all fetched Demo JS
- **Reference and source document:** TODO.md consolidation list (O-8, N-6); plan A-F E.11/E.12
- **Original requirement:** Email Delivery — Action Required panel, Report Not Delivered action, acceptance tests E.11/E.12.
- **Current implementation:** Shared component exists but no page imports it, so users cannot reach it. Phase 1 said 'built (vitest)' — that overstated reach.
- **What remains outstanding:** Report Not Delivered action; module-page panels; the two acceptance tests.
- **Dependencies:** EM-4
- **Owner decision required:** No (owner O-8 already decided)
- **Risk if left unfinished:** Undelivered payroll mail goes unnoticed.
- **TODO.md lines mapped:** 56

#### EM-7 — Blocked by owner decision (priority P3, evidence C)
- **Implementation / Deployment / Owner acceptance:** Not built / N/A / Owner approval of physical design/plan
- **Verification (Phase 2):** email_delivery_reports exists in em03; no person_email_history, no copy-link action found in code
- **Reference and source document:** TODO.md consolidation list (N-5, O-3, N-7)
- **Original requirement:** Departments register required emails (N-5); copy-link action for five link types (O-3); person_email_history over audit_events (N-7); retention check vs seven-year rule (N-7).
- **Current implementation:** None built.
- **What remains outstanding:** All four.
- **Dependencies:** EM-4; People audit (PE); Backups
- **Owner decision required:** Yes: TODO says blocked until physical design approved
- **Risk if left unfinished:** Retention gap is a compliance risk; the others are convenience.
- **TODO.md lines mapped:** 51, 53, 54, 55

#### EM-8 — Blocked by owner decision (priority P2, evidence I)
- **Implementation / Deployment / Owner acceptance:** N/A (documentation state) / N/A / Owner to confirm approval
- **Verification (Phase 2):** em03 migration and page on Demo while rows say physical design NOT approved
- **Reference and source document:** INDEX 2026-12-12-email-final-architecture-review..., email-independent-review-revision-o8, email-revision-3-technical-validation
- **Original requirement:** Independent review and owner approval of the final physical design before any build.
- **Current implementation:** Docs and disposable validation done (251/0/0). Build already happened (em03 on Demo) — the approval gate recorded as NOT DONE was effectively passed by later rows.
- **What remains outstanding:** Owner to confirm the physical design approval in writing and close these rows.
- **Dependencies:** —
- **Owner decision required:** Yes: confirm
- **Risk if left unfinished:** Rows stay OPEN and mislead the next agent.
- **TODO.md lines mapped:** none (source is INDEX or prose)

#### EM-9 — Blocked by owner decision (priority P3, evidence I)
- **Implementation / Deployment / Owner acceptance:** N/A / N/A / Owner to re-send
- **Verification (Phase 2):** INDEX row text only
- **Reference and source document:** INDEX 2026-12-12-email-architecture-investigation-clarification
- **Original requirement:** Original investigation instruction.
- **Current implementation:** Never received; supplementary clarification saved only. Reports A-D delivered.
- **What remains outstanding:** Owner to re-send the original, or close the row.
- **Dependencies:** —
- **Owner decision required:** Yes: re-send or close
- **Risk if left unfinished:** A missing instruction is quoted in later rows.
- **TODO.md lines mapped:** none (source is INDEX or prose)

#### EM-10 — Obsolete or duplicate (priority P3, evidence I)
- **Implementation / Deployment / Owner acceptance:** N/A / N/A / Owner to confirm closure
- **Verification (Phase 2):** Superseded by built system (EM-1/EM-4)
- **Reference and source document:** INDEX rows: email-architecture-decisions-q1-q4-and-q5, email-q5-additional-decisions..., email-q5-final-clarification...; redeploy-ui-demo; email-implementation-authorization; implementation-on-disposable-db...; application-integration-zayan; company-email-configuration; tenant-email-settings; raise-corrections items 5-6
- **Original requirement:** Various 2026-12-12/13 email design and build steps marked OPEN or EXTENDED.
- **Current implementation:** All overtaken by the built and deployed system (EM-1, EM-4); the single-mailbox and shared COMPANY_SMTP design were replaced.
- **What remains outstanding:** Close or mark SUPERSEDED in INDEX (not done here: instructions must not be edited by this report).
- **Dependencies:** —
- **Owner decision required:** Yes: confirm closure
- **Risk if left unfinished:** Eight stale OPEN rows hide the real open work.
- **TODO.md lines mapped:** none (source is INDEX or prose)

#### EM-11 — Blocked by owner decision (priority P2, evidence C)
- **Implementation / Deployment / Owner acceptance:** Policy prepared, not applied / Not applied / Owner AWS approval
- **Verification (Phase 2):** docs/email/IAM_DEMO_EMAIL_CREDENTIALS.json is an IAM policy document (Version/Statement keys), not a secret
- **Reference and source document:** INDEX 2026-12-13-demo-preparation-email
- **Original requirement:** IAM policy for the email credential store.
- **Current implementation:** Policy prepared (docs/email/IAM_DEMO_EMAIL_CREDENTIALS.json is a policy document, not a secret), NOT applied. SSM store coded and tested against stubbed AWS only.
- **What remains outstanding:** Apply policy; run SSM store against real AWS; enter real mailbox passwords through the UI.
- **Dependencies:** Owner AWS approval
- **Owner decision required:** Yes: AWS change approval
- **Risk if left unfinished:** Without it department mailboxes cannot store credentials in production-like form.
- **TODO.md lines mapped:** none (source is INDEX or prose)

### Onboarding / Hiring

#### ON-1 — Implemented — awaiting Demo acceptance (priority P1, evidence C)
- **Implementation / Deployment / Owner acceptance:** Built (typed signature) / Demo: bundle contains 'Send offer' and 'Withdraw'; offer/resend/withdraw routes in app/routers/offers.py / Pending
- **Verification (Phase 2):** approval_block() in app/services/offer.py refuses approval until a signed offer exists
- **Reference and source document:** TODO 'Compensation agreement PDF + digital signature'; INDEX 2026-12-11-company-driver-agreement-wording, 2026-12-12-offer-review-fixes, finding6
- **Original requirement:** At Send offer, generate the agreement PDF from frozen terms, email a signing link, store the signed PDF.
- **Current implementation:** TODO says NOT BUILT; code shows it is built: routes offer, offer/resend, offer/withdraw; ag01 tables; signing evidence check; approval gate for Company Drivers.
- **What remains outstanding:** Owner acceptance; drawn signature; TD1; direct deposit; Driver Inc. and Owner-Operator body text; sign/withdraw flow run end to end (findings 1-8 not deployed).
- **Dependencies:** ON-2, ON-3
- **Owner decision required:** Yes: acceptance
- **Risk if left unfinished:** TODO misleads agents into rebuilding it.
- **TODO.md lines mapped:** 147, 148

#### ON-2 — Blocked by dependency (priority P2, evidence C)
- **Implementation / Deployment / Owner acceptance:** Partly enforced / Same code as ON-1 / N/A
- **Verification (Phase 2):** approval_block() returns None (no signature needed) for Driver Inc, Owner-Operator pay types and non-driver roles; only Company Driver is gated, so the exception persists for the rest
- **Reference and source document:** TODO 'Remove temporary final-approval-without-signature exception' (owner 2026-12-06)
- **Original requirement:** Remove the exception once the full offer/signature flow is tested end to end on Demo.
- **Current implementation:** Exception still in place.
- **What remains outstanding:** Everything in ON-1 first, then removal and an end-to-end Demo test.
- **Dependencies:** ON-1
- **Owner decision required:** Yes: sign-off that ON-1 is complete
- **Risk if left unfinished:** Hires can be finalised without a signed agreement.
- **TODO.md lines mapped:** 149

#### ON-3 — Partially implemented (priority P1, evidence C)
- **Implementation / Deployment / Owner acceptance:** Schema built; no TD1/bank workflow found / ag01 and pf02 applied on Demo per INDEX; not re-queried (no DB access in this audit) / Pending
- **Verification (Phase 2):** person_tax_claims, payee_bank_accounts, agreement_signatures in ag01; platform tax templates in pf02; person_tax_claims referenced only by model/migration/table list — no service or screen
- **Reference and source document:** INDEX 2026-12-07-final-approval-agreement-td1-credentials-implementation; TODO 'Agreement tables / workflow'
- **Original requirement:** Seven-step agreement + TD1 + credentials order; agreement tables; token extension; TD1 claim storage.
- **Current implementation:** Tables exist (ag01, pf02); INDEX 'steps 2-7 NOT started' and TODO 'No migration yet' are both out of date, but TD1 claims and bank accounts have no service or UI in code.
- **What remains outstanding:** TD1 claim storage and official TD1 files; PII key and rotation design (memory: PII key present in API secrets 2026-12-11, encryption not verified); direct deposit (payee_bank_accounts).
- **Dependencies:** ON-1; PII key
- **Owner decision required:** Yes: TD1 files, key rotation
- **Risk if left unfinished:** PII (SIN, bank) handling unverified before TD1 is built.
- **TODO.md lines mapped:** 661, 662

#### ON-4 — Partially implemented (priority P3, evidence I)
- **Implementation / Deployment / Owner acceptance:** Mostly built / INDEX: deployed / Pending
- **Verification (Phase 2):** not re-verified
- **Reference and source document:** INDEX 2026-11-20-onboarding-people-hard-rule; TODO 'Onboarding — code vs owner rules'
- **Original requirement:** No early Person, Combined one-click, Segmented screening, HR approve.
- **Current implementation:** Code items (a),(b),(c) built and deployed. Open: compensation display bug (later built in 2026-12-10 rows), Demo Person 5 correction, deduction term items.
- **What remains outstanding:** Re-check the leftover list; correct Demo Person 5 (needs approval).
- **Dependencies:** —
- **Owner decision required:** Yes: Demo data edit
- **Risk if left unfinished:** Minor.
- **TODO.md lines mapped:** 578

#### ON-5 — Partially implemented (priority P2, evidence C)
- **Implementation / Deployment / Owner acceptance:** 8a built; 8b open / Demo per INDEX / Pending; owner questions open
- **Verification (Phase 2):** app/services/approve_check.py exists with open_items(items, ignored_codes); 8b screen not verified (bundle has 'Request document' and 'Ignore' strings, may be from other screens)
- **Reference and source document:** INDEX 2026-12-02-good-base-work-order items 8a, 8b; item8a rows
- **Original requirement:** Approve check built; item 8b Fix / Ignore / Request list and the Request email.
- **Current implementation:** 8a built and live (015ac5a3, b9c8f6e7). 8b OPEN. Approve check now also demands pay profile, currency, hire date and payday.
- **What remains outstanding:** 8b; the owner questions listed in the work order (Item 8a).
- **Dependencies:** EM-4 for the Request email
- **Owner decision required:** Yes: 8a questions
- **Risk if left unfinished:** Approvers cannot act on failed checks from the screen.
- **TODO.md lines mapped:** none (source is INDEX or prose)

#### ON-6 — Blocked by owner decision (priority P2, evidence I)
- **Implementation / Deployment / Owner acceptance:** Not built / N/A / Owner go-ahead
- **Verification (Phase 2):** INDEX/terminal reports only
- **Reference and source document:** INDEX 2026-12-12-onboarding-lock-and-post-hire-compensation; 2026-12-12-compensation-management-clarification
- **Original requirement:** Rules 2-5 (lock after approval, post-hire changes); corrections items 3-7.
- **Current implementation:** Investigations reported only; no code changed for rules 2-5.
- **What remains outstanding:** Owner go on the proposed scope.
- **Dependencies:** —
- **Owner decision required:** Yes: go-ahead
- **Risk if left unfinished:** Post-hire compensation can be edited without the intended lock.
- **TODO.md lines mapped:** none (source is INDEX or prose)

#### ON-7 — Implemented — awaiting Demo acceptance (priority P2, evidence I)
- **Implementation / Deployment / Owner acceptance:** Built / Unknown (INDEX says not deployed) / Pending
- **Verification (Phase 2):** not re-verified in code
- **Reference and source document:** INDEX 2026-12-12-post-hire-raise-simple; raise-corrections-and-email-delivery items 1-4; detention-stop-pay-per-mile-only
- **Original requirement:** Simple post-hire raise; corrections; detention fields only for per-mile.
- **Current implementation:** Built, tests pass, NOT deployed.
- **What remains outstanding:** Deploy and Demo acceptance.
- **Dependencies:** EM-4 (raise notice by HR)
- **Owner decision required:** Yes: deploy approval
- **Risk if left unfinished:** Built work sits undeployed and drifts.
- **TODO.md lines mapped:** none (source is INDEX or prose)

#### ON-8 — Partially implemented (priority P3, evidence I)
- **Implementation / Deployment / Owner acceptance:** Partly built / Demo per INDEX / Pending
- **Verification (Phase 2):** not re-verified
- **Reference and source document:** INDEX 2026-12-05-hiring-stages-and-compensation-screen; real-reference-design
- **Original requirement:** Hiring stages and Compensation step matching the reference design.
- **Current implementation:** Items 1,2,3,5 done; 4 ignored by owner; 6 done except signed PDF. Not matched: NEW badge, '+ Add expense line', top nav. Mechanic application form not built.
- **What remains outstanding:** Owner browser check; Mechanic run; signed PDF (ON-1).
- **Dependencies:** ON-1
- **Owner decision required:** Yes: browser check
- **Risk if left unfinished:** Visual drift from the approved design.
- **TODO.md lines mapped:** none (source is INDEX or prose)

#### ON-9 — Implemented — awaiting Demo acceptance (priority P3, evidence C)
- **Implementation / Deployment / Owner acceptance:** Built / Demo per INDEX; role keys HR, MECHANIC, PAYROLL, SAFETY, OFFICE_ADMIN, OTHER present in app/constants/application_role_fields.py / No owner acceptance recorded
- **Verification (Phase 2):** Config keys found in code (lines 136-141); Phase 1 called this 'Completed' — downgraded because only the agent's own browser check is recorded
- **Reference and source document:** INDEX 2026-12-12-all-roles-invitable-role-configs, dispatcher-application-*; TODO 'Role-specific tweaks'
- **Original requirement:** Role configs for DISPATCHER, HR, MECHANIC, PAYROLL, SAFETY, OFFICE_ADMIN, OTHER; legacy role logic removed.
- **Current implementation:** Built and browser-checked on Demo (82b81004). Row 'all-roles-invitable' still says OPEN while text says DONE.
- **What remains outstanding:** Role-specific tweaks wait on the owner.
- **Dependencies:** —
- **Owner decision required:** Yes: tweaks
- **Risk if left unfinished:** Cosmetic; INDEX status inconsistent.
- **TODO.md lines mapped:** 580

#### ON-10 — Not started (priority P3, evidence C)
- **Implementation / Deployment / Owner acceptance:** Not built on the intake form / N/A / N/A
- **Verification (Phase 2):** Turnstile is used only in sign_in_lock_state.py after login password failures (app/services/turnstile.py); not on workspace intake; leftover signup tables not dropped
- **Reference and source document:** TODO 'Signup — draft until OTP'
- **Original requirement:** Turnstile on the intake form (item 5); drop leftover signup tables and onboarding payload readers (item 6 follow-up).
- **Current implementation:** Turnstile exists but only after repeated login failures. TODO item 5 (Turnstile on the intake form) is not done; Phase 1 said 'partly'.
- **What remains outstanding:** Verify Turnstile is enforced; migration to drop tables (needs approval).
- **Dependencies:** DB-3
- **Owner decision required:** Yes: drop approval
- **Risk if left unfinished:** Bot signups cost email sends.
- **TODO.md lines mapped:** 161, 162

#### ON-11 — Partially implemented (priority P3, evidence C)
- **Implementation / Deployment / Owner acceptance:** Partly built / N/A / N/A
- **Verification (Phase 2):** app/schemas/driver.py still defines DriverBase and DriverOut (step 8 open)
- **Reference and source document:** TODO 'Identity model — one fact, one place'
- **Original requirement:** Steps 1-8a: actor names from people, backfill raise, platform_users trim, owner profile sync, legacy driver file, drop people.phone/zip_code.
- **Current implementation:** app/schemas/driver.py still defines DriverBase and DriverOut (step 8 not done). Others not traced individually.
- **What remains outstanding:** Steps 1 follow-up, 3a, 4, 5, 7a, 8, 8a.
- **Dependencies:** DB-3; GR-6
- **Owner decision required:** Some need approval
- **Risk if left unfinished:** Two sources of truth for identity data.
- **TODO.md lines mapped:** 170, 171, 172, 173, 174, 175, 176, 177, 178

#### ON-12 — Partially implemented (priority P3, evidence C)
- **Implementation / Deployment / Owner acceptance:** Partly built / N/A / N/A
- **Verification (Phase 2):** people.phone column still defined (app/models/person.py:91) beside mobile_phone
- **Reference and source document:** TODO 'Phone numbers — E.164'
- **Original requirement:** One normaliser, validation by country, convert existing rows.
- **Current implementation:** Partly built; items 2b-6 listed as open (legacy people.phone still read).
- **What remains outstanding:** Inventory, shared normaliser, switch writers, convert rows (needs approval).
- **Dependencies:** ON-11
- **Owner decision required:** Yes: row conversion
- **Risk if left unfinished:** Inconsistent phone formats break SMS and matching.
- **TODO.md lines mapped:** 186, 187, 188, 189, 190

#### ON-13 — Blocked by owner decision (priority P3, evidence I)
- **Implementation / Deployment / Owner acceptance:** Not corrected / N/A / Owner correction
- **Verification (Phase 2):** not re-verified; Demo data not queried
- **Reference and source document:** TODO 'Owner decisions 2026-12-07'
- **Original requirement:** Applications 128/129 carry TEST- licence numbers flagged for manual correction.
- **Current implementation:** Flagged, not corrected; also breaks the Demo realistic-data rule.
- **What remains outstanding:** Owner correction or approved edit.
- **Dependencies:** —
- **Owner decision required:** Yes: Demo data edit
- **Risk if left unfinished:** Demo data looks fake.
- **TODO.md lines mapped:** 663

### People / HR

#### PE-1 — Partially implemented (priority P2, evidence C)
- **Implementation / Deployment / Owner acceptance:** Partly built / N/A / N/A
- **Verification (Phase 2):** RENAME_SHEET statuses counted (19 DONE, 16 KEEP, 4 OPEN, 3 PARTIAL); schemas/driver.py still present
- **Reference and source document:** INDEX 2026-12-01/02 GR-6 rows; work order item 11; docs/reports/ec2/RENAME_SHEET.md
- **Original requirement:** Driver is a role, not a person: rename and cleanup (split schemas/driver.py, labels on screens/emails/RBAC matrix).
- **Current implementation:** Rename sheet: 19 DONE, 16 KEEP, 4 OPEN, 3 PARTIAL (42 rows). Work order item 11 OPEN. schemas/driver.py still present.
- **What remains outstanding:** Item 11; the 4 OPEN and 3 PARTIAL sheet rows.
- **Dependencies:** ON-11
- **Owner decision required:** No
- **Risk if left unfinished:** Owner is sensitive to this wording (feedback memory).
- **TODO.md lines mapped:** none (source is INDEX or prose)

#### PE-2 — Intentionally deferred (priority P3, evidence I)
- **Implementation / Deployment / Owner acceptance:** Frozen by owner / N/A / N/A
- **Verification (Phase 2):** Bundle contains 'Add person' (1 string); button state not tested
- **Reference and source document:** TODO 'FROZEN: + Add person invite'; memory project_add_person_invite_frozen; A8
- **Original requirement:** Temporary-access invite for non-hire people.
- **Current implementation:** Button disabled. A8 (invite acceptance reactivating suspended users) deferred into this work.
- **What remains outstanding:** Everything, after RBAC.
- **Dependencies:** RB-1
- **Owner decision required:** Yes: unfreeze
- **Risk if left unfinished:** —
- **TODO.md lines mapped:** 585, 618

#### PE-3 — Implemented — awaiting Demo acceptance (priority P2, evidence C)
- **Implementation / Deployment / Owner acceptance:** Built / Demo: bundle contains 'Replace licence' (4) and 'Temporary licence' (9) / Pending
- **Verification (Phase 2):** TODO 'no People screen yet' is wrong: the screens are in the deployed bundle; no identity-matching code remains (matches the final decision)
- **Reference and source document:** INDEX 2026-12-07 slice1-review..., licence-acceptance-feedback..., owner-decisions...; TODO 'Licence renewal from People: screen'
- **Original requirement:** People licence screen; licence replacement; temporary driving authorization.
- **Current implementation:** TODO says 'no People screen yet' — outdated: screen built and deployed to Demo 2026-12-07. Temporary authorization backend and Dispatch gate built.
- **What remains outstanding:** Owner visual acceptance; Safety consumer and People screen for temporary authorization.
- **Dependencies:** —
- **Owner decision required:** Yes: acceptance
- **Risk if left unfinished:** Licence workflow cannot be marked DONE.
- **TODO.md lines mapped:** 659, 660

#### PE-4 — Implemented — awaiting Demo acceptance (priority P2, evidence C)
- **Implementation / Deployment / Owner acceptance:** Built / Demo: bundle contains 'Pay is behind by'; GET /people/{id}/pay-periods exists in app/routers/pay.py — INDEX says 'NOT DEPLOYED', so INDEX is stale on this / Pending
- **Verification (Phase 2):** pay_weeks_behind in person_compensation_setup.py
- **Reference and source document:** INDEX 2026-12-10 build-upcoming-pay, no-payroll-on-people-page, pay-shows-from-first-week-hold, upcoming-pay-not-hold, pay-behind-not-held
- **Original requirement:** Show future pay terms / 'pay is behind by', never 'hold'; no payroll on People page.
- **Current implementation:** Built, NOT deployed. Three earlier rows still say OPEN (duplicates of the build row).
- **What remains outstanding:** Deploy; driver portal not built; company payday setting missing.
- **Dependencies:** PA-4
- **Owner decision required:** Yes: deploy
- **Risk if left unfinished:** Employees see wrong or no pay info.
- **TODO.md lines mapped:** none (source is INDEX or prose)

#### PE-5 — Partially implemented (priority P3, evidence C)
- **Implementation / Deployment / Owner acceptance:** Partly done / N/A / N/A
- **Verification (Phase 2):** EMPLOYMENT_RELATIONSHIP_TYPES now lives in app/schemas/person_work_details.py as employee/driver_inc/owner_operator (that TODO sub-item is done); dead company_*_is_fallback flags still present in tenant_admin.py, api.ts and AdminCompanyProfilePage.tsx
- **Reference and source document:** TODO 'People — code notes' (dead flags, Employment relationship alignment, company profile page 7a)
- **Original requirement:** Remove dead company_phone/email/address_is_fallback flags; align EMPLOYMENT_RELATIONSHIP_TYPES with Company/Owner-Operator design; Company Profile page edit.
- **Current implementation:** Not traced individually.
- **What remains outstanding:** All three.
- **Dependencies:** PA-5
- **Owner decision required:** Some
- **Risk if left unfinished:** Tech debt.
- **TODO.md lines mapped:** 586, 587

#### PE-6 — Blocked by owner decision (priority P3, evidence I)
- **Implementation / Deployment / Owner acceptance:** Not enforced (by design) / N/A / Owner policy needed
- **Verification (Phase 2):** INDEX/TODO
- **Reference and source document:** TODO 'Safety requirements outstanding' S-1..S-4
- **Original requirement:** Owner-defined safety policy: other jurisdictions, class vs equipment, restrictions, cross-border.
- **Current implementation:** Not enforced; not invented.
- **What remains outstanding:** Owner policy.
- **Dependencies:** —
- **Owner decision required:** Yes
- **Risk if left unfinished:** Compliance exposure on dispatch.
- **TODO.md lines mapped:** none (source is INDEX or prose)

### Payroll

#### PA-1 — Partially implemented (priority P1, evidence C)
- **Implementation / Deployment / Owner acceptance:** Built; statement gaps / Demo per INDEX / Pending (statement questions)
- **Verification (Phase 2):** pay_runs.py computes hourly, per-mile and commission paths; no PDF/Approve statement code found
- **Reference and source document:** INDEX 2026-12-06 payroll-module-three-methods, implement-payroll-master-as-specified, currency rules, statement design
- **Original requirement:** Hourly, per mile, Company Commission; paydays; recurring charges; escrow; insurance; conversion; statements.
- **Current implementation:** Built; Demo pay runs checked (10/10, 14/14 checks). Statement page uses approved design.
- **What remains outstanding:** Not built: insurance/escrow edge lines per MASTER, employee tax, split-load commission rule, statement approval/lock, PDF and Approve buttons, Payday field, link from app screen. Owner questions on statement layout undecided.
- **Dependencies:** PA-4
- **Owner decision required:** Yes: statement questions
- **Risk if left unfinished:** Payroll cannot be finalised or locked.
- **TODO.md lines mapped:** none (source is INDEX or prose)

#### PA-2 — Partially implemented (priority P2, evidence C)
- **Implementation / Deployment / Owner acceptance:** Built under another name / Demo: bundle has 'Add charge', 'Cash advance' / Pending (not clicked through)
- **Verification (Phase 2):** pc02 creates pay_charge_types and pay_charges — the TODO design calls them expense_types / deduction lines (duplicate design)
- **Reference and source document:** INDEX 2026-12-10-payroll-expenses-and-cash-advance; TODO 'Expense types + person deductions tables'
- **Original requirement:** Expense types and per-person deduction lines; charges and cash advance.
- **Current implementation:** pc02_pay_charges built and deployed. TODO says 'NOT BUILT, not authorised to migrate' — outdated or overlapping with pc02.
- **What remains outstanding:** Compare pc02 with the TODO design; Charges screen not clicked through; pay-back of wrongly taken money; seed locked system types; '+ New type'.
- **Dependencies:** —
- **Owner decision required:** Yes: is TODO design still wanted
- **Risk if left unfinished:** Two designs for the same table.
- **TODO.md lines mapped:** 122, 123, 124

#### PA-3 — Partially implemented (priority P3, evidence C)
- **Implementation / Deployment / Owner acceptance:** Model and routes already removed; table remains / N/A / N/A
- **Verification (Phase 2):** No PayProfile class or /pay-profiles route under app/ (only a table_ownership entry); the table is still in alembic_tenant/versions/tenant_baseline.py
- **Reference and source document:** TODO 'Delete when payroll is designed — legacy pay_profiles'
- **Original requirement:** Remove second compensation model.
- **Current implementation:** No PayProfile model or /payroll/pay-profiles route found under app/. The table still appears in tenant_baseline.py. TODO text (model, CRUD, schemas) is outdated.
- **What remains outstanding:** Drop the table (owner approval); remove tests.
- **Dependencies:** —
- **Owner decision required:** Yes: drop approval
- **Risk if left unfinished:** Orphan table.
- **TODO.md lines mapped:** 114

#### PA-4 — Not started (priority P1, evidence C)
- **Implementation / Deployment / Owner acceptance:** Not built / N/A / N/A
- **Verification (Phase 2):** No payday_weekday or company_pay_settings anywhere in app/ or alembic_tenant/
- **Reference and source document:** TODO 'Company pay settings page + employment kinds'; INDEX build-upcoming-pay
- **Original requirement:** Company admin page: payday weekday, biweekly cycle; Onboarding shows Company and Owner-Operator only.
- **Current implementation:** Not built; INDEX: 'company payday setting missing'. Biweekly cycle starts from each person's start date.
- **What remains outstanding:** Page, API, payday rule; owner confirmation of the Company/Owner-Operator-only package.
- **Dependencies:** —
- **Owner decision required:** Yes
- **Risk if left unfinished:** Pay dates are computed from start dates, not company policy.
- **TODO.md lines mapped:** 132, 133

#### PA-5 — Blocked by owner decision (priority P2, evidence I)
- **Implementation / Deployment / Owner acceptance:** Partly built / Demo per INDEX / Pending
- **Verification (Phase 2):** INDEX only
- **Reference and source document:** INDEX 2026-12-06-currency-rules-by-worker-type; owner-operator-pay-currency
- **Original requirement:** Currency by worker type; Driver Inc. settlement eligibility.
- **Current implementation:** Verified on Demo for company driver, Driver Inc, OO commission. OO per mile with USD fuel unit-tested only; Driver Inc settlement eligibility blocked (no rule).
- **What remains outstanding:** Eligibility rule; Demo check of OO per mile USD fuel.
- **Dependencies:** OO-1
- **Owner decision required:** Yes: eligibility rule
- **Risk if left unfinished:** Wrong currency on OO statements.
- **TODO.md lines mapped:** none (source is INDEX or prose)

#### PA-6 — Blocked by owner decision (priority P3, evidence I)
- **Implementation / Deployment / Owner acceptance:** Built; questions open / Demo per INDEX / Pending
- **Verification (Phase 2):** INDEX only
- **Reference and source document:** INDEX 2026-12-06-payroll-statement-design-fidelity, pay-statement-mockups-v1
- **Original requirement:** Statement visual fidelity.
- **Current implementation:** Done with questions asked, not decided (trip number format, conversion line, vacation line, employee tax, HST).
- **What remains outstanding:** Owner answers.
- **Dependencies:** PA-1
- **Owner decision required:** Yes
- **Risk if left unfinished:** Layout rework later.
- **TODO.md lines mapped:** none (source is INDEX or prose)

### Dispatch / Loads

#### DI-1 — Implemented — awaiting Demo acceptance (priority P1, evidence C)
- **Implementation / Deployment / Owner acceptance:** Built / Demo: bundle contains 'HOS Drive' and 'Available After' (restored V28 card boxes) / Pending (owner has not approved design)
- **Verification (Phase 2):** Bundle strings found; visual fidelity not compared
- **Reference and source document:** INDEX 2026-12-07-return-to-dispatch-v28-baseline, dispatch-visual-vs-functional, dispatch-v28-fidelity-corrections; TODO 'Dispatch vs Dashboard'
- **Original requirement:** Dispatch from V28 with live data; Create Load goes to Dispatch; Dashboard view only; unwired actions disabled.
- **Current implementation:** Items 1-4 built on Demo. TODO conflict (assign row on /dashboard) likely resolved by this work but not re-verified. Design NOT approved.
- **What remains outstanding:** Owner design review; remaining fidelity gaps; wire disabled actions.
- **Dependencies:** —
- **Owner decision required:** Yes: design approval
- **Risk if left unfinished:** Dispatch is the core screen.
- **TODO.md lines mapped:** 551

#### DI-2 — Not started (priority P2, evidence C)
- **Implementation / Deployment / Owner acceptance:** Not built / N/A / N/A
- **Verification (Phase 2):** No dedicated_truck / dedicated_equipment code under app/
- **Reference and source document:** INDEX 2026-12-06-dispatch-dedicated-equipment-after-hire
- **Original requirement:** Dispatch-only dedicated equipment allocation after signed agreement and final hire.
- **Current implementation:** Docs reconciled only; no implementation exists. Phase 1 said 'blocked by dependency'; it is simply not started.
- **What remains outstanding:** Build and Demo acceptance.
- **Dependencies:** ON-1, FL
- **Owner decision required:** Yes: acceptance
- **Risk if left unfinished:** Trucks assigned outside Dispatch.
- **TODO.md lines mapped:** none (source is INDEX or prose)

#### DI-3 — Blocked by owner decision (priority P2, evidence I)
- **Implementation / Deployment / Owner acceptance:** Docs only / N/A / Owner approval
- **Verification (Phase 2):** INDEX rows
- **Reference and source document:** INDEX 2026-12-04 business-rule rows (planning ahead, each leg is a trip, empty miles, ELD, arrived/departed, freight after pickup, POD, basic chain, Friday city pickup, trailer later)
- **Original requirement:** Business rules recorded in Load/Trip MASTER.
- **Current implementation:** Docs only. Code still allows one planned Trip; 'owner: no code changes yet' on arrived/departed; Friday rule awaits owner approval.
- **What remains outstanding:** Owner approval to implement.
- **Dependencies:** DI-1
- **Owner decision required:** Yes
- **Risk if left unfinished:** Rules exist only on paper.
- **TODO.md lines mapped:** none (source is INDEX or prose)

#### DI-4 — Partially implemented (priority P2, evidence C)
- **Implementation / Deployment / Owner acceptance:** Partly built / Unknown / N/A
- **Verification (Phase 2):** app/routers/loads.py has acknowledgement_required / acknowledgement_reason / reparse_acknowledgement; the 'exact statement' version, user binding and field-level audit were not traced
- **Reference and source document:** TODO 'Load / Rate Confirmation — dispatcher verification acknowledgement' (2026-10-28)
- **Original requirement:** Exact-statement acknowledgement bound to the authenticated user, field-level audit, atomic with Save.
- **Current implementation:** Some acknowledgement code exists in loads.py and the parse orchestrator; the full approval/audit contract not verified.
- **What remains outstanding:** Verify against the six requirements; fill gaps.
- **Dependencies:** LP
- **Owner decision required:** No (owner-locked)
- **Risk if left unfinished:** Unaudited approvals of parsed RCs.
- **TODO.md lines mapped:** 295, 296, 297, 298, 299, 300

#### DI-5 — Completed — verified (priority P3, evidence C)
- **Implementation / Deployment / Owner acceptance:** Built / Unknown / N/A
- **Verification (Phase 2):** _customer_rate_error present in app/services/loads.py; tests not run
- **Reference and source document:** INDEX 2026-12-03-item12-customer-rate-required; work order item 12
- **Original requirement:** Customer rate required (empty on first parse).
- **Current implementation:** Built (ce735e57, 985919fd); Load Inbox path excluded by owner.
- **What remains outstanding:** —
- **Dependencies:** —
- **Owner decision required:** No
- **Risk if left unfinished:** —
- **TODO.md lines mapped:** none (source is INDEX or prose)

#### DI-6 — Partially implemented (priority P3, evidence I)
- **Implementation / Deployment / Owner acceptance:** F1 in dev only / Not deployed per TODO / N/A
- **Verification (Phase 2):** TODO/INDEX only
- **Reference and source document:** TODO 'F1' and 'Load Integrity Gold'
- **Original requirement:** F1 dedup accepted in dev; Gold certification.
- **Current implementation:** F1 criteria met on a disposable clone, not deployed. Gold OPEN: real JWT/Casbin NOT RUN, live operator acceptance, deploy.
- **What remains outstanding:** Live certification.
- **Dependencies:** RB-1
- **Owner decision required:** Yes
- **Risk if left unfinished:** Integrity unproven in production.
- **TODO.md lines mapped:** none (source is INDEX or prose)

#### DI-7 — Not started (priority P3, evidence C)
- **Implementation / Deployment / Owner acceptance:** Not built / N/A / N/A
- **Verification (Phase 2):** No pending-registration / new-assets code in app/ or apps/web/src
- **Reference and source document:** INDEX 2026-12-06-fleet-new-assets-pending-registration
- **Original requirement:** New Assets box and pending registration workflow.
- **Current implementation:** Design saved only.
- **What remains outstanding:** Linkage investigation, approval, build.
- **Dependencies:** FL-1
- **Owner decision required:** Yes
- **Risk if left unfinished:** —
- **TODO.md lines mapped:** none (source is INDEX or prose)

### Load parser

#### LP-1 — Obsolete or duplicate (priority P3, evidence C)
- **Implementation / Deployment / Owner acceptance:** Done elsewhere / Demo per INDEX / N/A
- **Verification (Phase 2):** tl09_load_currency.py exists
- **Reference and source document:** INDEX 2026-12-06-load-parser-currency-first, load-currency-implementation
- **Original requirement:** Currency-first parser plan.
- **Current implementation:** Plan row OPEN, but tl09_load_currency implemented and verified on Demo 2026-12-06.
- **What remains outstanding:** Close the OPEN row.
- **Dependencies:** —
- **Owner decision required:** Yes: close
- **Risk if left unfinished:** Stale row.
- **TODO.md lines mapped:** none (source is INDEX or prose)

#### LP-2 — Not started (priority P3, evidence C)
- **Implementation / Deployment / Owner acceptance:** Not built for loads / N/A / N/A
- **Verification (Phase 2):** Only the fuel BVD review has a side-by-side style page
- **Reference and source document:** TODO 'side-by-side PDF evidence verification'
- **Original requirement:** Two-pane review with audit of operator corrections.
- **Current implementation:** Not started (12 unchecked items).
- **What remains outstanding:** Whole slice.
- **Dependencies:** DI-4
- **Owner decision required:** Yes: design
- **Risk if left unfinished:** Corrections not provable.
- **TODO.md lines mapped:** 351, 352, 353, 354, 355, 356, 357, 358, 359, 360, 361, 362, 363

#### LP-3 — Partially implemented (priority P2, evidence C)
- **Implementation / Deployment / Owner acceptance:** Backend only / N/A / N/A
- **Verification (Phase 2):** load_rate_confirmation_duplicate.py exists; no 'Possible Duplicate' modal string in apps/web/src
- **Reference and source document:** TODO 'Load Parser — duplicate load / revised RC modal'
- **Original requirement:** Possible Duplicate Load modal.
- **Current implementation:** Design only per TODO; duplicate precheck exists in services.
- **What remains outstanding:** UI and flow.
- **Dependencies:** DI-4
- **Owner decision required:** No
- **Risk if left unfinished:** Duplicate loads.
- **TODO.md lines mapped:** none (source is INDEX or prose)

#### LP-4 — Partially implemented (priority P3, evidence C)
- **Implementation / Deployment / Owner acceptance:** Function exists, unverified / N/A / N/A
- **Verification (Phase 2):** _strip_load_reference_field_label at load_parser_mechanical_validation.py:515; backup diff file exists on disk
- **Reference and source document:** TODO 'restore label fallback'
- **Original requirement:** Verify _strip_load_reference_field_label vs backed-up diff.
- **Current implementation:** Function exists. Backup diff exists on disk. No verification recorded.
- **What remains outstanding:** Compare diff to main, add tests.
- **Dependencies:** —
- **Owner decision required:** No
- **Risk if left unfinished:** Parser regressions on label variants.
- **TODO.md lines mapped:** none (source is INDEX or prose)

#### LP-5 — Not started (priority P3, evidence C)
- **Implementation / Deployment / Owner acceptance:** Not removed / N/A / Owner approval
- **Verification (Phase 2):** 'load_lab' strings remain in table_ownership.py and extraction_field_learning model/schema
- **Reference and source document:** TODO 'Remove Load Lab'; stale docstrings
- **Original requirement:** Remove Load Lab after a dependency report.
- **Current implementation:** Names still present in app/db/table_ownership.py, extraction_field_learning, TripWorkspacePage, LoadInboxPage.
- **What remains outstanding:** Dependency report, removal.
- **Dependencies:** —
- **Owner decision required:** Yes: approval
- **Risk if left unfinished:** Dead code.
- **TODO.md lines mapped:** 329, 337

### Fleet

#### FL-1 — Partially implemented (priority P2, evidence C)
- **Implementation / Deployment / Owner acceptance:** Partly built / N/A / N/A
- **Verification (Phase 2):** OWNERSHIP_TYPES has rental; asset_type and lessor_* fields exist; no registration-expiry field; ownership history not written on create
- **Reference and source document:** TODO 'Fleet — add truck' (13 items), 2026-11-14/15
- **Original requirement:** Ownership first, mandatory fields, field errors, VIN check digit, expiry, trailers same, rental/lease details, search, asset type, status list, unit number never reused.
- **Current implementation:** OWNERSHIP_TYPES already includes rental, which the TODO calls NEW. Check digit not found in schemas/truck.py. Remaining items not traced.
- **What remains outstanding:** Most of the list.
- **Dependencies:** —
- **Owner decision required:** Yes: several
- **Risk if left unfinished:** Bad truck data, FMCSA unit-number rule.
- **TODO.md lines mapped:** 218, 219, 220, 221, 222, 223, 224, 225, 226, 227, 228, 229, 230, 234, 238, 239, 240, 241

#### FL-2 — Partially implemented (priority P3, evidence C)
- **Implementation / Deployment / Owner acceptance:** Partly built / Unknown / N/A
- **Verification (Phase 2):** app/services/fleet_registration_read.py, fleet_permit_reader.py (VIN check digit) and an 'Asset AI reader' route in application_onboarding.py exist
- **Reference and source document:** TODO 'Fleet registration upload / AI read'
- **Original requirement:** Registration upload read by Claude API; Ontario permit profile on shared parser.
- **Current implementation:** An AI registration reader exists (used for the Owner-Operator application). Phase 1 said not started; that was wrong.
- **What remains outstanding:** Report, build.
- **Dependencies:** FL-1
- **Owner decision required:** Yes
- **Risk if left unfinished:** Manual entry only.
- **TODO.md lines mapped:** 235, 236, 237, 242, 243, 244, 245, 246, 247

#### FL-3 — Partially implemented (priority P2, evidence C)
- **Implementation / Deployment / Owner acceptance:** Partly built / N/A / N/A
- **Verification (Phase 2):** trucks.py has strict audit steps for at least one action; trailers.py has no audit calls
- **Reference and source document:** TODO 'Owner decisions 2026-12-07: Fleet audit'
- **Original requirement:** Audit truck/trailer changes.
- **Current implementation:** Not built.
- **What remains outstanding:** Whole item.
- **Dependencies:** —
- **Owner decision required:** No (scope approved)
- **Risk if left unfinished:** No trail for asset changes.
- **TODO.md lines mapped:** 658

#### FL-4 — Not started (priority P3, evidence C)
- **Implementation / Deployment / Owner acceptance:** Not built / N/A / N/A
- **Verification (Phase 2):** No trailer location code; lessor fields exist only on truck schema
- **Reference and source document:** TODO 'Fleet lease/rental company payments', 'Trailer location status'
- **Original requirement:** Provider/arrangement; trailer location from Dispatch.
- **Current implementation:** Not built.
- **What remains outstanding:** Both.
- **Dependencies:** DI
- **Owner decision required:** Yes
- **Risk if left unfinished:** —
- **TODO.md lines mapped:** 233, 381

### Fuel

#### FU-1 — Blocked by owner decision (priority P2, evidence C)
- **Implementation / Deployment / Owner acceptance:** Not built / N/A / Owner design
- **Verification (Phase 2):** No fuel reports or reassignment routes in app/routers/fuel.py
- **Reference and source document:** TODO 'DESIGN PENDING — FUEL REPORTS + LINE REASSIGNMENT'; 'Fuel processed-row verified links'
- **Original requirement:** Fuel reports; line-by-line reassignment; card last 4 on list and detail.
- **Current implementation:** Not built (no fuel-card last-4 display found in the fuel pages I checked).
- **What remains outstanding:** Design then build.
- **Dependencies:** FL, OO
- **Owner decision required:** Yes: design
- **Risk if left unfinished:** Wrong charges attributed to wrong person.
- **TODO.md lines mapped:** 231, 232, 400

#### FU-2 — Intentionally deferred (priority P3, evidence C)
- **Implementation / Deployment / Owner acceptance:** Not built; documents missing / N/A / N/A
- **Verification (Phase 2):** docs/fuel has 4 files; FUEL_CARD_ADJUSTMENTS*.md and FUEL_BVD_STAGING_HARDENING_TODO.md referenced by TODO do not exist
- **Reference and source document:** TODO 'Fuel Card Adjustments'; 'BVD staging hardening'
- **Original requirement:** Provider-authorized adjustments; staging hardening.
- **Current implementation:** Checklist docs exist in docs/fuel? file names not found under docs/fuel by my grep (TODO paths may be stale).
- **What remains outstanding:** Locate or recreate checklists; build.
- **Dependencies:** FU-1
- **Owner decision required:** No
- **Risk if left unfinished:** —
- **TODO.md lines mapped:** none (source is INDEX or prose)

### Tolls

#### TO-1 — Blocked by owner decision (priority P2, evidence C)
- **Implementation / Deployment / Owner acceptance:** Mostly not built / N/A / Owner decisions
- **Verification (Phase 2):** toll_provider_catalog.py, toll_wvpa_pdf.py exist; no Bestpass code
- **Reference and source document:** TODO 'REVISIT — TOLLS'
- **Original requirement:** Real toll readers (Bestpass, 407 ETR, NY Tolls by Mail); dropdown shows working sources only.
- **Current implementation:** Only WVPA E-ZPass PDF works. ~15 agencies are names only.
- **What remains outstanding:** Bestpass CSV reader first; dropdown fix.
- **Dependencies:** OO-1
- **Owner decision required:** Yes: who pays tolls, surcharges
- **Risk if left unfinished:** Toll costs missing from settlements.
- **TODO.md lines mapped:** none (source is INDEX or prose)

### Owner-operator

#### OO-1 — Partially implemented (priority P1, evidence C)
- **Implementation / Deployment / Owner acceptance:** Partly built / Demo only: Owner-Operator invites are on for slug 'demo' by default and off elsewhere (OWNER_OPERATOR_INVITE_TENANT_SLUGS) / Pending
- **Verification (Phase 2):** application_onboarding_admin.py:248-253 and :376 (403 if not enabled); application-equipment route and asset reader exist
- **Reference and source document:** INDEX 2026-12-07-owner-operator-implementation-approved, remaining-acceptance, application-invite, oo-application-company-equipment-fields; TODO fleet/payroll sections
- **Original requirement:** Owner-operator invitation track, company and equipment fields, settlement, fuel discount, truck expense allocation.
- **Current implementation:** Invite is NOT disabled: it is enabled for Demo by a release flag and refused (403) for other companies. INDEX/TODO say 'disabled, API-refused 422', which is out of date. Settlement, fuel discount and toll payer are not built.
- **What remains outstanding:** Enable the track; acceptance; settlement; discount options.
- **Dependencies:** PA-5, TO-1, FU-1
- **Owner decision required:** Yes
- **Risk if left unfinished:** OO cannot be onboarded or paid.
- **TODO.md lines mapped:** 387, 393, 394

#### OO-2 — Blocked by owner decision (priority P3, evidence I)
- **Implementation / Deployment / Owner acceptance:** Not designed / N/A / Accountant and owner
- **Verification (Phase 2):** TODO
- **Reference and source document:** TODO 'DESIGN PENDING — OWNER-OPERATOR FLEET: HIRED DRIVERS + O/O PORTAL'
- **Original requirement:** O/O with own drivers and portal.
- **Current implementation:** Not decided.
- **What remains outstanding:** Accountant answer on CRA employer risk, then design.
- **Dependencies:** —
- **Owner decision required:** Yes
- **Risk if left unfinished:** CRA treats company as employer.
- **TODO.md lines mapped:** none (source is INDEX or prose)

#### OO-3 — Obsolete or duplicate (priority P3, evidence I)
- **Implementation / Deployment / Owner acceptance:** N/A / N/A / N/A
- **Verification (Phase 2):** Superseded rows
- **Reference and source document:** INDEX 2026-12-07-owner-operator-integration-plan, -approved, licence-and-hire-date-trace
- **Original requirement:** Plan / investigation rows marked OPEN.
- **Current implementation:** Superseded by the implementation-approved row and later licence rows.
- **What remains outstanding:** Close.
- **Dependencies:** —
- **Owner decision required:** Yes: close
- **Risk if left unfinished:** Stale rows.
- **TODO.md lines mapped:** none (source is INDEX or prose)

### Licence scanner (DL)

#### DL-1 — Implemented — awaiting Demo acceptance (priority P2, evidence C)
- **Implementation / Deployment / Owner acceptance:** Built / INDEX: scanner 25383526 on Demo 2026-12-11 / Pending; 2 s target not met
- **Verification (Phase 2):** Scanner service files present; no upload timer found by my search of web components (INDEX says timer deployed)
- **Reference and source document:** docs/dl/OWNER_INSTRUCTIONS.md; INDEX scanner rows 2026-12-10/11
- **Original requirement:** Scanner speed (target under 2 s), universal two-profile scanner.
- **Current implementation:** Optimised scanner deployed to Demo 2026-12-11; combined median 4.4 s to 3.6 s; 2 s target not met. Three speed rows still OPEN.
- **What remains outstanding:** Owner testing; review; corner-adjust screen and upload wiring for the universal scanner (engine not connected).
- **Dependencies:** —
- **Owner decision required:** Yes: next step
- **Risk if left unfinished:** Slow capture on mobile.
- **TODO.md lines mapped:** none (source is INDEX or prose)

#### DL-2 — Implemented — awaiting Demo acceptance (priority P3, evidence C)
- **Implementation / Deployment / Owner acceptance:** Built / Demo per INDEX / Pending
- **Verification (Phase 2):** IIN and structured parsing present in app/services/dl_pdf417.py; no %d%m%Y
- **Reference and source document:** INDEX 2026-12-07/09 V3 detector, AAMVA parser, orientation rows
- **Original requirement:** V3 engine, structured AAMVA parser, orientation.
- **Current implementation:** Deployed and (mostly) owner-passed.
- **What remains outstanding:** AAMVA parser awaiting acceptance; Canadian date rule in TODO appears fixed (no %d%m%Y in dl_pdf417.py).
- **Dependencies:** —
- **Owner decision required:** No
- **Risk if left unfinished:** —
- **TODO.md lines mapped:** 571

#### DL-3 — Completed — verified (priority P3, evidence C)
- **Implementation / Deployment / Owner acceptance:** Removed / N/A / N/A
- **Verification (Phase 2):** No driver-license/ocr or /confirm route anywhere under app/ — TODO item is outdated
- **Reference and source document:** TODO 'DL parser — legacy endpoints'
- **Original requirement:** Remove legacy driver-license/ocr and /confirm endpoints.
- **Current implementation:** Not traced.
- **What remains outstanding:** Report, remove.
- **Dependencies:** —
- **Owner decision required:** Yes
- **Risk if left unfinished:** Legacy driver row path.
- **TODO.md lines mapped:** 572

### Security / Auth

#### SE-1 — Completed — verified (priority P3, evidence C)
- **Implementation / Deployment / Owner acceptance:** Built / Demo (the live site shows the redaction effect only through logs; not probed) / N/A
- **Verification (Phase 2):** reset_password uses with_for_update (auth.py:370); upload_gate.py exists; nginx map redacts token/code in logs; SECURE_COOKIES true in docker-compose.yml:47
- **Reference and source document:** INDEX 2026-12-09/10 security rows (A1, A2, DB inspector, upload gate)
- **Original requirement:** Cookie, token redaction, reset lock, inspector removal, strict uploads.
- **Current implementation:** Deployed to Demo.
- **What remains outstanding:** —
- **Dependencies:** —
- **Owner decision required:** No
- **Risk if left unfinished:** —
- **TODO.md lines mapped:** none (source is INDEX or prose)

#### SE-2 — Intentionally deferred (priority P2, evidence C)
- **Implementation / Deployment / Owner acceptance:** Not built / Live Demo: HTTPS response has no Strict-Transport-Security header (curl -I, 2026-12-13); also no X-Frame-Options, CSP or X-Content-Type-Options / N/A
- **Verification (Phase 2):** No HSTS in app/, infra/nginx/default.conf or nginx.conf; HTTP redirects to HTTPS with 301
- **Reference and source document:** TODO 'AUTH SECURITY HARDENING — PARKED' (HSTS, A3-A7)
- **Original requirement:** Issue-by-issue hardening.
- **Current implementation:** No Strict-Transport-Security header found in nginx.conf. Parked.
- **What remains outstanding:** Owner approval per issue.
- **Dependencies:** —
- **Owner decision required:** Yes
- **Risk if left unfinished:** Token replay, downgrade.
- **TODO.md lines mapped:** 612, 613, 614, 615, 616, 617

#### SE-3 — Blocked by owner decision (priority P2, evidence C)
- **Implementation / Deployment / Owner acceptance:** Built, live / Live: GET /api/v1/dev-lab/ answers 200 (access-code form) on demo.truckerp.me; files route answers 404 without the cookie / Owner said remove when experiments end
- **Verification (Phase 2):** dev_lab.py read in full; included in main.py:171-172
- **Reference and source document:** INDEX 2026-12-08-use-demo-page-and-docs-lab
- **Original requirement:** Temporary dev-lab page on Demo.
- **Current implementation:** app/routers/dev_lab.py still mounted in app/main.py (marked TEMPORARY).
- **What remains outstanding:** Remove when owner says.
- **Dependencies:** —
- **Owner decision required:** Yes
- **Risk if left unfinished:** Public route with access-code login left on.
- **TODO.md lines mapped:** none (source is INDEX or prose)

#### SE-4 — Partially implemented (priority P2, evidence I)
- **Implementation / Deployment / Owner acceptance:** Partly / N/A / N/A
- **Verification (Phase 2):** not re-verified
- **Reference and source document:** TODO 'AGY architecture audit' P0-A..P2 (2026-10-17)
- **Original requirement:** Environment gate, tenant inventory, CI coverage, impact audit.
- **Current implementation:** Several P1 items done through the work order; P0 items not traced.
- **What remains outstanding:** Re-baseline against current code.
- **Dependencies:** —
- **Owner decision required:** Yes
- **Risk if left unfinished:** Unknown.
- **TODO.md lines mapped:** 314, 315, 316, 317, 318, 319

### RBAC

#### RB-1 — Partially implemented (priority P1, evidence C)
- **Implementation / Deployment / Owner acceptance:** Built, default off / Unknown on Demo / N/A
- **Verification (Phase 2):** casbin_enforcement defaults False in app/core/config.py:163; policy files present
- **Reference and source document:** TODO 'RBAC — Casbin'; INDEX 2026-11-18-rows19-20, 2026-11-20-rbac-wiring
- **Original requirement:** Casbin design, per-person overrides, fail-closed gate.
- **Current implementation:** Pilots built and off; gate switch OFF; item 7 NOT DONE; live pilot-on proof open.
- **What remains outstanding:** Design merge, turn on, People access screen, sections follow RBAC.
- **Dependencies:** —
- **Owner decision required:** Yes
- **Risk if left unfinished:** Everything is currently open to anyone who can open the page.
- **TODO.md lines mapped:** 581, 593, 595

#### RB-2 — Completed — verified (priority P3, evidence C)
- **Implementation / Deployment / Owner acceptance:** Removed / N/A / N/A
- **Verification (Phase 2):** No app/authz/rbac_*.py files exist
- **Reference and source document:** TODO 'Legacy (non-Casbin stored RBAC) — remove'
- **Original requirement:** Remove rbac_effective/enforce/load/schema/seed.
- **Current implementation:** app/authz has no rbac_*.py files any more.
- **What remains outstanding:** Close the TODO item.
- **Dependencies:** —
- **Owner decision required:** No
- **Risk if left unfinished:** —
- **TODO.md lines mapped:** 594

### Database / Platform

#### DB-1 — Blocked by owner decision (priority P3, evidence I)
- **Implementation / Deployment / Owner acceptance:** Done except step 6 / N/A / Owner
- **Verification (Phase 2):** INDEX
- **Reference and source document:** INDEX 2026-11-21 db-architecture rows
- **Original requirement:** Baseline, provisioning, models=migrations.
- **Current implementation:** Merged 2026-11-21. Step 6 (reset real DBs, API rebuild) never approved or done.
- **What remains outstanding:** Owner decision.
- **Dependencies:** —
- **Owner decision required:** Yes
- **Risk if left unfinished:** —
- **TODO.md lines mapped:** none (source is INDEX or prose)

#### DB-2 — Intentionally deferred (priority P3, evidence I)
- **Implementation / Deployment / Owner acceptance:** Not built / N/A / N/A
- **Verification (Phase 2):** TODO
- **Reference and source document:** TODO 'Platform admin page'; 'Signup / Workspace Intake outcomes'
- **Original requirement:** Platform secrets, admin login, audit log, existing-owner outcomes.
- **Current implementation:** Marked LATER / future.
- **What remains outstanding:** —
- **Dependencies:** —
- **Owner decision required:** Yes
- **Risk if left unfinished:** —
- **TODO.md lines mapped:** 198, 199, 200, 201, 203, 204, 205, 273, 274, 275, 276, 277

#### DB-3 — Not started (priority P2, evidence C)
- **Implementation / Deployment / Owner acceptance:** Not built / N/A / N/A
- **Verification (Phase 2):** No tenant_auth_events in app/ or alembic_tenant; the People 'Sign-in log' page is a stub saying the history is not exposed
- **Reference and source document:** TODO 'Tenant Auth Events'
- **Original requirement:** tenant_auth_events table and log pages.
- **Current implementation:** Design approved; no table in app or tenant migrations.
- **What remains outstanding:** Phases 0-5.
- **Dependencies:** RB-1
- **Owner decision required:** Yes: retention, visibility
- **Risk if left unfinished:** No sign-in audit trail.
- **TODO.md lines mapped:** 257, 258, 259, 260, 261, 262, 263

#### DB-4 — Not started (priority P3, evidence C)
- **Implementation / Deployment / Owner acceptance:** Not changed / N/A / N/A
- **Verification (Phase 2):** offer.py:311 still builds the key by hand
- **Reference and source document:** TODO 'Agreement PDF storage path'
- **Original requirement:** Use shared key helper.
- **Current implementation:** offer.py:311 builds key by hand without record-type level.
- **What remains outstanding:** Change helper use; verify on Demo.
- **Dependencies:** ON-1
- **Owner decision required:** No
- **Risk if left unfinished:** Inconsistent S3 layout.
- **TODO.md lines mapped:** 139, 140, 141

### Tests / Quality

#### QA-1 — Not started (priority P2, evidence C)
- **Implementation / Deployment / Owner acceptance:** Not fixed / N/A / N/A
- **Verification (Phase 2):** Test count reconciled statically (2 parametrized functions)
- **Reference and source document:** TODO 'Older failing tests found 2026-12-13'
- **Original requirement:** Repair 11 failing tests, make them clean up.
- **Current implementation:** Still failing; reconciled below.
- **What remains outstanding:** Fix tests; cleanup.
- **Dependencies:** —
- **Owner decision required:** No
- **Risk if left unfinished:** Noisy baseline.
- **TODO.md lines mapped:** 32, 33, 34, 35, 36, 37, 38, 39, 40, 41

#### QA-2 — Not started (priority P2, evidence I)
- **Implementation / Deployment / Owner acceptance:** Not fixed / N/A / N/A
- **Verification (Phase 2):** TODO list
- **Reference and source document:** TODO 'Baseline test failures 2026-12-07'
- **Original requirement:** Fix ~20 failing tests in 6 files.
- **Current implementation:** Not fixed.
- **What remains outstanding:** Triage.
- **Dependencies:** —
- **Owner decision required:** No
- **Risk if left unfinished:** Baseline unreliable.
- **TODO.md lines mapped:** none (source is INDEX or prose)

#### QA-3 — Not started (priority P2, evidence C)
- **Implementation / Deployment / Owner acceptance:** Not fixed / N/A / N/A
- **Verification (Phase 2):** tests/test_driver_assignment_eligibility.py still uses driver_id (5 occurrences)
- **Reference and source document:** TODO 'Driver assignment eligibility tests outdated'
- **Original requirement:** 10 tests send driver_id.
- **Current implementation:** Cleanup fixed; tests fail.
- **What remains outstanding:** Rewrite (work order item 15).
- **Dependencies:** —
- **Owner decision required:** No
- **Risk if left unfinished:** —
- **TODO.md lines mapped:** 667

#### QA-4 — Not started (priority P3, evidence I)
- **Implementation / Deployment / Owner acceptance:** Not fixed / N/A / N/A
- **Verification (Phase 2):** TODO
- **Reference and source document:** TODO 'Onboarding DL tests leave rows on Demo'
- **Original requirement:** Teardown.
- **Current implementation:** Some cleaned 2026-12-07; recurrence in QA-1 tests.
- **What remains outstanding:** Teardowns.
- **Dependencies:** —
- **Owner decision required:** No
- **Risk if left unfinished:** Violates Demo-realistic rule.
- **TODO.md lines mapped:** none (source is INDEX or prose)

#### QA-5 — Not started (priority P3, evidence C)
- **Implementation / Deployment / Owner acceptance:** Not fixed / Workflow runs on every push (last 100 runs all success) / N/A
- **Verification (Phase 2):** config_guard.yml lines 3 and 91 name docs/CONFIG_CHANGE_APPROVAL.md, which does not exist; any commit adding a file with that name approves a protected change
- **Reference and source document:** TODO 'CI config guard'; 'pytest warnings'
- **Original requirement:** Remove reference to deleted approval file; fix warnings.
- **Current implementation:** config_guard.yml lines 3 and 91 still reference docs/CONFIG_CHANGE_APPROVAL.md (file absent).
- **What remains outstanding:** Edit workflow.
- **Dependencies:** —
- **Owner decision required:** No
- **Risk if left unfinished:** Guard bypass by a file that does not exist.
- **TODO.md lines mapped:** 557, 563

### Website dependencies

#### WB-1 — Intentionally deferred (priority P3, evidence C)
- **Implementation / Deployment / Owner acceptance:** Not done / N/A / N/A
- **Verification (Phase 2):** apps/web/package.json still react-router-dom ^6.30.6
- **Reference and source document:** TODO 'Website security warnings: 17 left'
- **Original requirement:** React Router 6->7, Vite 5->6, Vitest 3->4.
- **Current implementation:** 21 small updates done; 17 alerts open.
- **What remains outstanding:** Major upgrades.
- **Dependencies:** —
- **Owner decision required:** Yes: owner said later
- **Risk if left unfinished:** Dependabot alerts.
- **TODO.md lines mapped:** 9, 10, 11, 12, 13, 14, 15

### Process / Docs / Consolidation

#### PR-1 — Obsolete or duplicate (priority P3, evidence I)
- **Implementation / Deployment / Owner acceptance:** N/A / N/A / Owner to close rows
- **Verification (Phase 2):** Merge recorded; INDEX rows still OPEN
- **Reference and source document:** INDEX consolidation rows (foundation scenario x7, consolidation-approved, functional-preservation-report, deploy rows, scenario reset, etc.)
- **Original requirement:** Foundation scenario and repo consolidation.
- **Current implementation:** Merged into main 2026-12-06. Seven foundation rows plus two consolidation rows still say OPEN or 'waiting for demo admin login'. Smoke tests item 1 deferred.
- **What remains outstanding:** Close rows; decide Demo smoke test record policy (options A/B/C).
- **Dependencies:** —
- **Owner decision required:** Yes
- **Risk if left unfinished:** Stale OPEN rows hide real work.
- **TODO.md lines mapped:** none (source is INDEX or prose)

#### PR-2 — Completed — verified (priority P3, evidence C)
- **Implementation / Deployment / Owner acceptance:** Written / N/A / N/A
- **Verification (Phase 2):** AGENTS.md documentation rule and CLAUDE.md rules present
- **Reference and source document:** INDEX documentation and standing rules rows (2026-12-11-documentation-rules, demo data looks real, test-safety rows)
- **Original requirement:** Permanent rules.
- **Current implementation:** Rules in AGENTS.md / CLAUDE.md.
- **What remains outstanding:** —
- **Dependencies:** —
- **Owner decision required:** No
- **Risk if left unfinished:** —
- **TODO.md lines mapped:** none (source is INDEX or prose)

#### PR-3 — Blocked by owner decision (priority P3, evidence I)
- **Implementation / Deployment / Owner acceptance:** Not done / N/A / Owner go-ahead
- **Verification (Phase 2):** TODO
- **Reference and source document:** TODO 'Demo cleanup'
- **Original requirement:** Delete applications 449-460 and tokens 253-275.
- **Current implementation:** Not done; needs go-ahead.
- **What remains outstanding:** Delete after approval.
- **Dependencies:** —
- **Owner decision required:** Yes
- **Risk if left unfinished:** Demo data looks fake.
- **TODO.md lines mapped:** none (source is INDEX or prose)

#### PR-4 — Blocked by owner decision (priority P3, evidence I)
- **Implementation / Deployment / Owner acceptance:** Draft only / N/A / Owner review
- **Verification (Phase 2):** INDEX
- **Reference and source document:** INDEX 2026-12-09-todo-three-piles-draft
- **Original requirement:** TODO three piles draft.
- **Current implementation:** Draft only; TODO unchanged.
- **What remains outstanding:** Owner review.
- **Dependencies:** —
- **Owner decision required:** Yes
- **Risk if left unfinished:** —
- **TODO.md lines mapped:** none (source is INDEX or prose)

#### PR-5 — Completed — verified (priority P3, evidence C)
- **Implementation / Deployment / Owner acceptance:** Written / N/A / N/A
- **Verification (Phase 2):** docs/payroll_settlements/MASTER.md has 10 section headings in 3A-3J range and docs/load_trip/MASTER.md has section 0.5
- **Reference and source document:** INDEX business-rule docs-only rows 2026-12-02 to 2026-12-06 (compensation modes, pay rules, pod and pay, etc.)
- **Original requirement:** Rules written into module MASTER docs.
- **Current implementation:** Documented; some were later overtaken by built payroll.
- **What remains outstanding:** —
- **Dependencies:** —
- **Owner decision required:** No
- **Risk if left unfinished:** —
- **TODO.md lines mapped:** none (source is INDEX or prose)

## 12. Recommended order

1. Decisions that unlock the most: D1, D7, D10, D16/D17 (quick, security), D18 (record hygiene).
2. Work that needs no decision: failing tests (QA-1..QA-3), CI guard path (QA-5), agreement PDF key helper (DB-4), mount or drop the unused Action Required component (EM-6), company payday setting once D11 is answered.
3. Everything tagged evidence I still needs a code check before it is trusted.
