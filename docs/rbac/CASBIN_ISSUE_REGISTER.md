# TruckERP — Authorization, Wiring & Security Issue Register

> **Living issue backlog; not a route inventory, implementation authorization, or claim that a vulnerability was exploited.**
>
> **Scope of this checkpoint:** All findings from the owner's Claude **People / Loads / Trips service-level report** (P1–P8, L1–L5, T1–T3), plus relevant earlier cross-module RBAC scan findings not yet resolved. **Payroll is excluded from active investigation** because development has not started. Retain its historical scan in the earlier inventory; do not turn it into active issues here.
>
> **Branch:** `people-slice-1`. This is a snapshot of the code and reports reviewed through November 17, 2026; the latest runtime environment and live access have **not** been tested.
>
> **Linked sources:** [MASTER.md](MASTER.md) (approved requirements), [casbin.md](casbin.md) (architectural findings), [CASBIN_PEOPLE_LOADS_TRIPS_FINDINGS.md](CASBIN_PEOPLE_LOADS_TRIPS_FINDINGS.md) (P/L/T source details), [CASBIN_ROUTE_ENFORCEMENT_INVENTORY.md](CASBIN_ROUTE_ENFORCEMENT_INVENTORY.md) (earlier router/helper scan), [CASBIN_PROSPECTIVE_PERMISSION_INVENTORY.md](CASBIN_PROSPECTIVE_PERMISSION_INVENTORY.md) (proposed Casbin permissions), and [CASBIN_ROUTE_CHECKLIST.md](CASBIN_ROUTE_CHECKLIST.md) (eventual one-checkbox-per-route audit). The **issue register is the source of truth for unresolved problems**, while the route checklist tracks whether each route has been investigated.

## How to use the issue list

- **Category:** `SECURITY` = authentication/data-exposure concern; `PERMISSION` = absent/mismatched person or action authorization; `WIRING` = intended gate/policy not connected correctly; `AUDIT` = actor/traceability gap; `BEHAVIOR` = unintended side effect/business behavior; `DESIGN` = documented requirement not implemented; `VERIFY` = unresolved fact requiring inspection/testing.
- **Evidence:** `CODE` = supported by inspected source / the linked detailed source report; `REPORT` = Claude-reported static scan, not yet individually reproduced; `UNKNOWN` = a question, **not** a confirmed defect. The specific consequence or business severity may remain unverified even when missing code is confirmed.
- **State:** `OPEN` = unresolved; `VERIFY` = awaiting bounded validation; `DESIGN` = needs owner decision/approved contract; `DEFERRED` = an inactive feature or condition, not an active exploit; `CLOSED` only after evidence of resolution, including required tests. **A route checkbox `[x]` never automatically closes an issue.**
- **Priority** is an **investigation ordering**, not a CVSS score or determination of exploitability. `Urgent` means inspect/contain before activating more permissions or exposing the behavior; it does **not** authorize editing the service.
- **No implementation yet.** Changes to authorization, tokens, storage, role rules, flags, data, migrations or deployments require the owner's permission.

## A. Authentication / private information / security issues

| Issue | Priority | Source | Finding and impacted paths | Evidence / state | Exact remaining question or next action |
|---|---|---|---|---|---|
| **SEC-01** | **Urgent** | **P5** | Three People Documents read endpoints — `GET /api/v1/people-documents/{person_id}`, `GET /api/v1/people-documents/{document_id}/files`, and `GET /api/v1/people-documents/{document_id}/files/{file_id}/download` — do **not** depend on `get_current_user`, nor check the caller's role/ownership. They still run behind tenant middleware and `driver_documents` entitlement. | **CODE / OPEN** — `app/routers/people_documents.py:178,408,430`, `app/deps/auth.py:152+`, `app/middleware/tenant_context.py`. **Not anonymous-public.** | Determine the intended viewer(s), check whether the weaker token-only path permits access that the normal session dependency would reject, and verify exact response/file scope. |
| **SEC-02** | Urgent | P5 | An **unexpired token from a suspended, revoked or session-version-changed user** may still work on the three document-read endpoints because the normal active-user/session-version check is not invoked. | **UNKNOWN / VERIFY** — a hypothesized consequence of SEC-01, **not** a verified successful request. | Inspect token/session controls and lifetime; plan a safe, authorized restricted-user test. |
| **SEC-03** | Urgent | P5 | A token from **tenant A on tenant B's host** may bypass the `get_current_user` cross-tenant-token comparison on People Documents reads. Tenant-local SQL filters still exist. | **UNKNOWN / VERIFY** — do **not** assert a cross-tenant document leak. | Trace whether other middleware/dependencies reject tenant-mismatched tokens; then safe test with isolated tenants only if authorized. |
| **SEC-04** | High | P5 | `PeopleDocumentFileOut` includes internal `storage_key`, returned by People document file-list operations. | **CODE / OPEN** — `app/schemas/people_documents.py` and `people_documents.py:408`. Whether this yields storage access is **not established**. | Review storage identifier exposure and any downstream operation that accepts the key; determine whether clients actually require it. |
| **SEC-05** | High | P1 | A signed-in member can request another person's account details in `GET /api/v1/people/{person_id}/account`: normal login + tenant filter, **no admin/self rule** in handler. Reported fields include email, phone, access level and status. | **CODE / OPEN** — `people_account.py:119`. | Define expected admin-versus-self read access; inspect exact response data; non-admin test pending. |
| **SEC-06** | High | P2 | `GET /api/v1/people/{person_id}/account/sign-in-security` accepts signed-in tenant members without admin/self restriction in handler; security-panel details could be viewed across people. | **CODE / OPEN** (handler), **UNKNOWN** (full data sensitivity) — `people_account.py:130`. | Read `build_sign_in_security_panel` and its response model; confirm intended access and controlled member outcome. |
| **SEC-07** | Review | P3 | `GET /api/v1/people/resolve-login-user/{platform_user_id}` resolves another person's local ID for any authenticated tenant member. | **CODE / DESIGN** — `people_account.py:105`. It may be deliberate; do **not** assume a vulnerability. | Decide whether discoverability must be scoped to self, admin, or a business need. |
| **SEC-08** | High | P8 | Driver list/detail/summary/assignment hints (`drivers.py:104,185,203,340`) have no specific admin/self gate in examined read handlers; report identifies personal/contact and licensing fields. | **CODE (route checks) / OPEN**; exact field exposure based on Claude's report. | Confirm response schemas/tenant scopes and which roles are allowed to see licensing details. |
| **SEC-09** | Review | P8 | `GET /api/v1/driver-phones` lists driver phone data to signed-in tenant members without a specific admin/self gate in examined route. | **CODE / DESIGN** — `driver_phones.py:21`. | Confirm privacy expectations and the minimum roles/fields necessary for dispatch. |
| **SEC-10** | Review | P5 | Sequential numeric person/document/file IDs make enumeration of within-tenant records a consideration when paired with insufficient per-person read checks. | **REPORT / VERIFY** — IDs are numeric; **enumeration abuse not tested**. | Consider under SEC-01/SEC-05 authorization review; do not treat numeric IDs alone as a vulnerability. |

## B. Business permissions missing or incorrectly attached

| Issue | Priority | Source | Finding and impacted paths | Evidence / state | Exact remaining question or next action |
|---|---|---|---|---|---|
| **PERM-01** | High | L1 | `GET /api/v1/loads` and `GET /api/v1/loads/{load_id}` may reveal `rate` and `customer_rate` to any tenant member; no field-level rate policy in examined path, and prospective view pilot is disabled by default. | **CODE/REPORT / OPEN** — `loads.py:96,322`, `schemas/load.py`. | Confirm exact response fields and desired per-person rate visibility. |
| **PERM-02** | High | L1 | Rate Confirmation PDF read `GET /api/v1/loads/{load_id}/rate-confirmation-pdf` has standard login/tenant filtering but no special role/field authorization. | **CODE / OPEN** — `loads.py:566`; file hash and tenant checks reported. | Decide who may read this PDF and align downloads with record/field visibility. |
| **PERM-03** | High | L2 | Revised Rate Confirmation attach, reparse/save and Load update use `loads.records:update` via a **disabled-by-default pilot**. No separate rate-edit authority is currently enforced in the inspected path. | **CODE / OPEN** — `loads.py:201,233,272,346`, `app/authz/enforce.py`. Actual deployment flag **unverified**. | Separate load-general editing from sensitive rate/document editing in the business permission design; verify deployed flag values. |
| **PERM-04** | High | L2 | `POST /api/v1/loads/parse-document` and `POST /api/v1/loads/{load_id}/confirm-document-snapshot` have login/tenant checks but no dedicated active role gate in examined paths. | **CODE / OPEN** — `loads.py:140,369`. | Verify who may parse/confirm business documents and whether other service restrictions matter. |
| **PERM-05** | High | L4 | `POST /api/v1/loads/{load_id}/cancel` and `/mark-ready` enforce tenant and business state, but have **no active capability binding** despite prospective `loads.records.cancel/mark_ready`. | **CODE / OPEN** — `loads.py:427,393`; Load service state rules reported. | Define/correct actor authority; do not confuse status checks with authorization. |
| **PERM-06** | High | L5 | Load POD upload/list/download (`loads.py:504,535,546`) lack per-person or business-role gate in the examined path. | **CODE/REPORT / OPEN** — tenant/file validation does not establish actor permission. | Determine who may upload/view POD and how download policy is enforced. |
| **PERM-07** | Review | L5 | Load custody views/events and notes list/create (`loads.py:452,463,598,609`) allow ordinary signed-in members under the currently examined logic; no role/record-owner gate. | **CODE / OPEN**. | Separate notes read/create and custody read permissions; verify business requirements for each. |
| **PERM-08** | **High** | T1 | `POST /api/v1/trips/{trip_id}/cancel`: `get_current_user` authenticates but no role/assigned-driver/dispatcher gate runs; service blocks completed/already-cancelled state but may cancel assigned/in-progress trip and remove open TripLoads. | **CODE / OPEN** — `trips.py:71`, `services/trips.py:2133`. | Establish proper role and business authority for cancellation; verify effects in safe tests, not production. |
| **PERM-09** | High | T2 | `POST /api/v1/trips/{trip_id}/complete` checks in-progress status/zero open TripLoads and records actor but no business-role or assignment gate. | **CODE / OPEN** — `trips.py:83`, `services/trips.py:2181`. | Define who can complete a trip, separately from state eligibility. |
| **PERM-10** | High | T3 | Trip custody accept, yard handoff, final delivery and take-custody, stop arrival/departure/unload and execution signals lack a verified check that the caller is **assigned driver or authorized dispatcher**. Actor ID is used for events, not permission. | **CODE/REPORT / OPEN** — `trips.py:163+`, `load_custody_transitions.py`. | Check each transition's service-specific rules and compare with MASTER own-trip policy. |
| **PERM-11** | High | T3 | Trip-load add/remove/activate/complete and related operational changes lack a distinct role gate in examined routes. | **CODE / OPEN** — `trips.py:107–160`. | Decide authorized dispatcher/driver operations; confirm service guards. |
| **PERM-12** | High | T3 | Trip creation, assignment, schedule and movement-plan writes are protected only by disabled-by-default dispatch pilot checks rather than active business-role authorization. | **CODE / OPEN** — `trips.py:39,431–475` and dispatch enforcement dependency. | Verify live flags, then map each action to correct permissions; keep existing state validation. |
| **PERM-13** | Review | T3 | Trip list/detail and Dispatch board reads do not enforce driver-owned trip restrictions in reviewed path. | **REPORT/CODE / DESIGN** — `trips.py:397,418`, `dispatch.py`. | Plan SQL filtering and detail check parity for driver access rather than post-fetch UI hiding. |
| **PERM-14** | High | L1 | Workspace draft Rate Confirmation PDF `load_workspace_drafts.py:168` is reported to require login only; **`get_workspace_draft_pdf_row` tenant filtering not confirmed**. | **REPORT / VERIFY**. | Inspect the exact draft lookup query, owner/tenant scope and download response. |

## C. Wiring / coverage / business-process / audit issues

| Issue | Category | Priority | Source | Finding | Evidence / state | Next action |
|---|---|---|---|---|---|---|
| **WIRE-01** | WIRING | High | L2, T3, pilot scan | Loads/Dispatch Casbin gates exist but are **disabled by default**. Reported gate counts differ (**17 / 21 / 28**) because scan coverage/definitions differ. | **CODE** (source default), **UNKNOWN** (deployed settings) / VERIFY. | Reconcile method/path manifest and environment-specific flag values. **Do not enable flags as a test.** |
| **WIRE-02** | WIRING | High | L4, L5, T1–T3 | Proposed Casbin resources/actions **do not reliably bind to the corresponding routes**: cancel, mark-ready, complete, custody, notes, POD, Rate Confirmation view and other operations may bypass catalog intentions even if pilots become active. | **CODE/REPORT / OPEN**. | Route-by-route object/action binding matrix; distinguish a missing Casbin *object* from a missing *gate*. |
| **WIRE-03** | WIRING | High | L2 / prior policy scan | Rate Confirmation modifications are coupled to generic `loads.records:update`, which cannot express the owner's **rate-edit denial while load editing remains allowed**. | **CODE / DESIGN**. | Propose separate capability/field-level enforcement only after reviewed contract. |
| **WIRE-04** | WIRING | High | Prior RBAC audit | Stored Roles & Permissions matrix (33 items), Fuel names and Casbin 37-object prospective policy are **different vocabularies and enforcement paths**. Matrix storage does not automatically feed Casbin, and its enforcement flag is disabled by default. | **CODE/REPORT / OPEN**. | Map stored policy → canonical Casbin resource/action → actual routes. Verify live settings. |
| **WIRE-05** | WIRING | Review | Prior route audits | The static totals **428, 430, 432** and pilot totals vary; module route counts also conflict. An actual one-row-per-registered-method/path ledger has not yet been produced. | **CODE/REPORT / VERIFY**. | Produce/reconcile actual FastAPI registered-route manifest and annotate every entry using [CASBIN_ROUTE_CHECKLIST.md](CASBIN_ROUTE_CHECKLIST.md). |
| **AUDIT-01** | AUDIT | High | T1 | `cancel_trip_manual(db,tenant_id,trip_id)` receives **no actor identity**, unlike trip completion. Claude did not check for audit elsewhere. | **CODE** (function signature), **UNKNOWN** (complete audit chain) / VERIFY. | Search event/audit writers for cancellation; confirm end-to-end actor attribution and intent. |
| **BEH-01** | BEHAVIOR | Review | P5 | The GET People-document list handler may reconcile accepted documents and **commit database changes during a read**. | **CODE / OPEN** — `people_documents.py:178–192`. | Determine intended reconciliation trigger and read-idempotency implications; keep separate from access control. |
| **DESIGN-01** | DESIGN | High | P1/P5/P8/T3 | MASTER target **self-profile / driver-own-trip** access is not implemented by current general read paths; an employee's login, People identity and assigned records need an explicit mapping. | **CODE/REPORT / DESIGN**. | Define owner-approved self-only and dispatcher behavior, including list/detail/file filters. |
| **DESIGN-02** | DESIGN | High | L1/L2 | **Sensitive-field restrictions** (e.g. customer rate or Rate Confirmation editing) are not expressed by the coarse role/pilot checks. | **CODE/REPORT / DESIGN**. | Separate data-area permission, record ownership, field visibility and field write authorization. |
| **DEFER-01** | WIRING | Deferred | L3 | `DELETE /api/v1/loads/{load_id}` currently lacks a dedicated role gate **but the service unconditionally refuses physical deletion** with `LOAD_PHYSICAL_DELETE_TEMPORARILY_DISABLED`. | **CODE / DEFERRED** — `services/loads.py:1824+`. **Not a live physical-delete vulnerability.** | Before any future enablement, decide and implement explicit authorized delete policy; no present remediation to a blocked operation. |

## D. Findings in the report that are **not open defects**

These must remain documented so future agents do not regenerate false positives:

| Source | Verified protection / known behavior | Interpretation |
|---|---|---|
| **P4** | People account unlock, suspend, reactivate, remove and access-level writes use `has_full_access`; self-change and last-admin guards reported. | **Existing admin protection**; not an unguarded-write issue. |
| **P6** | People document create, deactivate, review and file upload use `_WRITES` → `get_current_user` + `has_full_access`. | **Existing admin protection**; issue is the asymmetric read side (SEC-01). |
| **P7** | All 15 inspected People workspace handlers call `_require_admin`. | **Existing admin protection**; self-only profile read remains an unimplemented requirement (DESIGN-01). |
| **L3** | Physical Load delete always raises a disabled-operation error. | Recorded as **DEFER-01** so its missing future role gate is not lost, but do not claim deletion currently works. |
| **Middleware / tenant filtering** | Middleware requires a signed token on tenant routes, and inspected service queries filter tenant IDs. | Good baseline; **not** proof of per-person or full session validation on every route. |
| **Business-state checks** | Loads/Trips validate status, locks, concurrency and related records. | Valuable operational safeguards, **not** user authorization. |

## E. Unanswered verification questions — attached to issues, not repeated as new defects

| Question from Claude | Existing issue(s) | What would close this question? |
|---|---|---|
| Can ordinary `TENANT_MEMBER` get account/security/driver details? | SEC-05, SEC-06, SEC-08, SEC-09 | Confirm response models, exact role and ownership logic; controlled non-admin GET if authorized |
| Can People-document reads be used with a suspended/revoked token? What is the access token TTL? | SEC-01, SEC-02 | Inspect token logic/config; controlled test after approval |
| Can token A be replayed on company B's host for People Documents? | SEC-01, SEC-03 | Trace other tenant checks and test with isolated tenants after approval |
| What additional sensitive fields are in `build_sign_in_security_panel`? | SEC-06 | Read service and response model |
| Is a trip cancel actor audited elsewhere? | AUDIT-01 | Inspect all relevant audit/event writers |
| Does `get_workspace_draft_pdf_row` enforce tenant scope? | PERM-14 | Read query helper and its callers |
| Do ordinary non-admin employees have working sign-ins in practice? | DESIGN-01; SEC-05 and related | Check identity/account assumptions with authorized non-secret evidence |
| Are UI screens hiding controls by role, and does that match the backend? | WIRE-02, WIRE-04 | Frontend scan after canonical backend mapping; never treat hidden control as API authorization |
| What Casbin/stored-matrix flags are **actually** enabled in local/demo/prod? | WIRE-01, WIRE-04 | Permitted read-only environment inspection; do not assume defaults |
| Which source routes are fully accounted for? | WIRE-05 | Reconciled registered-route ledger, one entry per method/path |
| Are own-record driver restrictions correctly enforced? | DESIGN-01, PERM-10, PERM-13 | Actor/person/driver assignment analysis and list/detail parity tests |

## F. Earlier route-scan risk backlog — **not** proven by the new service report

These were raised in the **earlier** 430-route scan and helper audit. Keep them visible until their service-level checks are examined one by one; **do not call them confirmed exploits**.

| Issue | Module(s) | Reported concern | Evidence/state |
|---|---|---|---|
| **BACK-01** | Brokers / Customs Brokers | Signed-in CRUD, archive/unarchive and contact edits without obvious role gates (33 + 11 reported route counts). | **REPORT / VERIFY** — service rules and actual authorized users not yet traced |
| **BACK-02** | Trucks / Trailers / Terminals | Several create/edit operations lack explicit admin gates in routers; equipment confirmation has separate legacy admin helper. | **REPORT / VERIFY** — source route counts disputed |
| **BACK-03** | Tolls | Uploads, reviews and manual entries may be restricted only by `admin_sensitive` company entitlement, not individual role permission. | **REPORT / VERIFY** |
| **BACK-04** | Email Threads | Inbox, pull, draft and intake-review operations may rely on `email_inbox` entitlement but lack person-specific authorization. | **REPORT / VERIFY** |
| **BACK-05** | Load Lab / Drafts | Some upload, learning and promotion paths have no role gate or only disabled pilot; caller-ID is not established as ownership. | **REPORT / VERIFY** |
| **BACK-06** | Platform, public applicant/webhooks | Platform-key/session reports conflict in parts; public/token routes need their proper token/actor check validated, not ordinary user RBAC. | **REPORT / VERIFY** |
| **BACK-07** | Dev tools | Sources appear conditionally mounted in dev/CI; verify real mount state without treating development-only paths as production-accessible. | **REPORT / VERIFY** |

## G. Issue resolution rules and checkpoints

1. When Claude maps routes, **link each route entry to all matching IDs above**. One route can have multiple issues, and one issue can span several routes. Completing a route's investigation checkbox must **never close an open problem**.
2. When an unanswered fact is settled, update its issue **in place**, with exact source/line or non-destructive test evidence, date and branch revision. Do not create duplicate issues for the same underlying cause; retain original P/L/T IDs for traceability.
3. Distinguish a documented requirement/design decision from a verified vulnerability. Do **not** assign implementation priorities solely by number of endpoints.
4. For an actual fix, record the exact PR/commit, tests including denied paths, environment verification and owner's acceptance before marking **CLOSED**. If a risk is accepted or a feature deferred, say so explicitly.
5. Keep `MASTER.md` unchanged unless the owner approves an architectural decision. **No current fix or testing has been approved by this register.**
6. Payroll remains **excluded from active issue triage** until its development starts; its registered paths will be counted as `DEFERRED` in the master route ledger.

### Checkpoint: initial consolidation

- **People/Loads/Trips report:** all **P1–P8, L1–L5, T1–T3** are represented, including protected findings and disabled Load deletion.
- **Actionable issue IDs:** 10 SECURITY + 14 PERMISSION + 5 WIRING + 1 AUDIT + 1 BEHAVIOR + 2 DESIGN + 1 DEFERRED = **34 tracked entries**; plus **7 earlier-scan backlog entries** to investigate.
- **State:** no application changes, flags toggled or endpoints exercised.
- **Next update:** convert verification answers into explicit issue states; reconcile registered-route checklist and reference issue IDs next to individually reviewed endpoints.
