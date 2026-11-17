# Casbin / RBAC — API Route Enforcement Inventory

> **Status:** investigative snapshot, **not** an approved policy, a complete security audit, or proof of exploitability.
>
> **Source:** Claude's read-only report supplied by the owner, scanned from `people-slice-1` at commit `8c83fd24d00eb73ad8ad3ff965c03852cab4a3a7`. The scripts/raw scan results remain outside the repository on the owner's laptop and are **not** included here. No live endpoint testing was performed.
>
> **Authority:** [MASTER.md](MASTER.md) remains the RBAC design authority; [casbin.md](casbin.md) captures cross-module drift and open design concerns; [CASBIN_PROSPECTIVE_PERMISSION_INVENTORY.md](CASBIN_PROSPECTIVE_PERMISSION_INVENTORY.md) records the **proposed Casbin objects**, not enforced routes.

 > **Ongoing route-by-route progress:** Use [CASBIN_ROUTE_CHECKLIST.md](CASBIN_ROUTE_CHECKLIST.md) for the route ledger. The newer FastAPI introspection at `a229ab4` reports **444 production-like / 451 including dev** method/path entries. The **451-row source-derived checklist has now been populated**; Claude's original raw runtime manifest is still external and needs a row-by-row parity comparison. The historical 430 static scan remains unreproduced. **This file preserves source-audit findings and resolved/open questions; it does not itself mean every route was mapped.**

**Issue tracking:** [CASBIN_ISSUE_REGISTER.md](CASBIN_ISSUE_REGISTER.md) contains the full categorized backlog, including earlier-scan risks, and separates real code gaps from unverified exploit scenarios and confirmed protections. Link every issue to the exact route(s) during mapping. This inventory itself remains a historical scan/reference.

## Addendum — later registered-route and dependency correction (Nov 17, `a229ab4`)

**Historical-source warning:** The totals and tables below preserve the earlier static report tied to commit `8c83fd24`. They are **not current**. In Claude's newer FastAPI registration audit at `a229ab4`, the reported count is **444 production-like registered method/path entries (440 router + 4 direct)**, or **451 with 7 development-only**. There are 373 unique production-like paths, no duplicate method/path keys, and four excluded framework-generated docs/OpenAPI endpoints plus a static mount. Claude's **runtime-export rows** remain in its scratch area; an independent **source-derived 451-row ledger is now recorded in the repository checklist**, pending row-parity verification.

The **21** pilot-gated registered entries contain **22 gate dependency instances** (17 Loads + 5 Dispatch), because future-plan conversion has two. One additional audit-events route calls a Loads pilot conditionally. The older **28** claim was erroneous; 17 was a partial scan. Platform gate changed from **key at pinned source** to **session at newer source**; Trucks, Trailers and People Account route counts also changed. This is source-version drift, not reason to erase older evidence.

**Security correction:** the three People Documents read/list/download routes **do have `get_current_user`** through the router's entitlement dependency. **SEC-02 and SEC-03 are closed-refuted**; **SEC-01 remains open for missing person/role authorization** and storage metadata considerations. The `request-documents` route has a **misplaced decorator**, recorded as **WIRE-06**. See [current issue register](CASBIN_ISSUE_REGISTER.md) and [detailed findings](CASBIN_PEOPLE_LOADS_TRIPS_FINDINGS.md).

## 1. Purpose and limits

**Owner scope decision:** Payroll development has not started. **Payroll and pay runs are excluded from the active RBAC investigation and follow-up testing for now.** Their mentions in the original scan are retained solely to preserve what the scanner reported about existing scaffolding; do not interpret them as a production-ready payroll module or active remediation priority. Revisit only when the owner starts Payroll work.

This inventory records **how the API was reported to be protected in the scanned code**, including legacy checks, feature-plan checks, disabled Casbin gates, and public/token endpoints. Its purpose is to preserve the concrete evidence that modules developed different authorization patterns without one enforced contract.

**Important distinction:** Authentication (signed in), tenant selection, plan entitlement, role authorization, object/record ownership, and business-state validation are separate layers. A route with no visible role check is **not automatically an exploitable vulnerability**. The original scan did not fully inspect the service layer or run requests as restricted users.

### Who and operations (notation from source report)

| Symbol | Meaning |
|---|---|
| `A` | Owner, Admin, Tenant Admin, Tenant Owner (legacy admin checks) |
| `S` | Any signed-in, active tenant member, irrespective of role |
| `P` | Public or token-based endpoint |
| `K` | Platform secret key |
| `+plan:x` | Tenant must have entitlement `x`; **not** a user/role grant |
| `R`, `C/A`, `E`, `D` | Read; create/action; edit; delete |
| `R?` | Caller ID appears in route body; own-record restriction **not verified** |

The resource labels in the original scan were inferred from the beginning of paths, **not independently established resource/action mappings**.

## 2. Baseline authentication and isolation — as reported

- `app/middleware/tenant_context.py` / `TenantContextMiddleware`: ordinary tenant API requests require a valid access token with numeric subject and host-derived tenant context, but **middleware alone does not check the user's ACTIVE/workspace status, session version or token-tenant/host match**. Those stronger checks run in `get_current_user` (`app/deps/auth.py`), including **indirectly via router-level `require_entitlement(...)`**, whose generated dependency calls `get_current_user` (`app/deps/entitlements.py:47–49`). **Middleware does not decide business roles.**
- The report lists exceptions for login/recovery, selected auth/OTP, public, applicant-token, and Gmail/Microsoft webhook endpoints. Each exception needs its own authentication or token review.
- `get_tenant_db`: the report states tenant routes use their tenant's database. Individual query predicates and non-tenant resources were **not** inspected for full isolation.
- Role determination was reported as the JWT's first role or the tenant user's `workspace_role`. Confirm identity/role consistency in each authentication path.
- No verified general person-owned/record-owned permission layer was identified in this static review. `R?` is an unresolved hint, **not** a verified restriction.

## 3. Route classification totals

| Scanned authorization status | Routes (report) | Meaning |
|---|---:|---|
| Active legacy admin-role check | ~158 | Checks one of four admin role labels |
| Sign-in only, no role check identified | 188 | May have deeper checks not examined |
| Casbin gate present, disabled by flag | 21 | Gate exists; treated as sign-in-only while disabled |
| Platform key | 21 | Key-based, not person-role authorization |
| Public / token based | 42 | Requires separate token/public-surface assessment |
| **Reported scan total** | **430** | Static counts, not live outcomes |

The **earlier** rough scan estimated 428 routes and 17 Casbin gates. The later report says 430 / 21 after including dispatch gates and router-level checks. The platform section separately enumerates **20 platform routes**, while the total table says **21**: reconcile before treating either platform figure as definitive. Also, `tenant_api` and dynamically registered or nested routes may be missing.

## 4. Findings by module

This is the **reported module-level detail**, not a verified exhaustive 430-row export.

### Consistently admin-gated in this scan

| Module | Count | Reported access | Notable scope |
|---|---:|---|---|
| `admin_email_config` | 18 | A + `email_mailbox` | Authorization, mailbox test/sync; 2 OAuth callbacks remain unclear |
| `admin_onboarding` | 4 | A + `admin_sensitive` | Invite/reject/onboarding administrative actions |
| `dispatch_numbering_admin` | 2 | A + `admin_sensitive` | Dispatch numbering GET/PUT |
| `driver_person_extension` | 2 | A + `admin_sensitive` | GET/PUT person extension |
| `tenant_admin` | 5 | A + `admin_sensitive` | Company/setup/admin settings |
| `rbac_admin` | 12 | A | Matrix, audit, policies, member assignments and limits |
| `fuel` | 55 | A + `admin_sensitive` | Providers, review, reconciliation, uploads and manual entry |

**Fuel clarification:** `app/deps/fuel_rbac.py` uses named Fuel capabilities but ultimately checks the same four admin roles through `is_tenant_admin`. It is not independently enforcing fine-grained Fuel policies. Changes in the Roles & Permissions screen are not applied to these 55 routes under the reported disabled stored-policy state.

**RBAC screen clarification:** `rbac_admin` endpoints are protected against non-admin changes, but the policies saved by the screen are not generally enforced while `rbac_policy_enforcement` is off.

### Mixed admin-gated and sign-in-only

| Module | Count | Reported admin-gated operations | Reported sign-in / token-only operations |
|---|---:|---|---|
| `driver_onboarding` | 31 | 16 review/approval/application-management operations | 15 applicant-token paths (special token credentials) |
| `drivers` | 6 | Create and update | List, detail, summary, assignment hints |
| `driver_phones` | 4 | Create, delete, reactivate | List |
| `load_lab` | 9 | OpenAI smoke test, delete runs | Run reads, extraction/review and some actions; some R? |
| `onboarding` | 2 | License confirm | Driver-license OCR |
| `trucks` | 9 | Equipment-state confirmation and confirm-current | List/detail, create/edit truck, hints and equipment-state read |
| `pay_runs` | 10 | Create, generate, finalize pay runs | Pay-run list/detail/payees/items, settlement and pay-document read/download (+ payroll plan) |
| `payroll` | 16 | Create/open/close periods; create/update/deactivate pay profiles | Period/profile reads, period update; pay-entry create/list/edit/void; summary (+ payroll plan) |
| `people_account` | 10 | Invite, unlock, resend, suspend, remove, reactivate, access-level update | Resolve-login-user, account read, sign-in-security read (+ admin-sensitive plan) |
| `people_documents` | 9 (historical) | Add/deactivate/review/files changes guarded by legacy admin | Reads/list/downloads require **`get_current_user` indirectly through `driver_documents` entitlement**, but have no separate role/own-record check (P5 corrected); token applicant upload session separate |
| `people_workspace` | 15 (historical scan) | Normal People detail, compensation, audit, role configuration, editing and lifecycle handlers have admin guards | **Request-documents decorator incorrectly attaches to helper**, so intended admin-protected handler is unregistered (WIRE-06, confirmed in newer source) |
| `audit_events` | 1 | None shown at route | Read by entity; `load` entity uses disabled Loads gate, other types unverified |

### No active role gate identified by the scan

| Module | Count | Reported pattern / noteworthy operations |
|---|---:|---|
| `brokers` | 33 | Signed-in CRUD for brokers, contacts, domains, aliases, known senders |
| `customs_brokers` | 11 | Signed-in search/CRUD and contact CRUD |
| `trips` | 21 | Cancel, load changes, stops, custody transitions, completion and reads; 4 dispatch pilot gates disabled, some R? |
| `loads` | 21 | Parse/confirm, mark ready, cancel, delete, POD, PDF, notes; list/create/update and rate-confirmation paths with disabled Casbin gate |
| `future_movement_plans` | 8 | Disabled Casbin gates; convert checks two prospective capabilities |
| `load_workspace_drafts` | 8 | Seven without role gate; promote has disabled Casbin gate |
| `email_threads` | 18 | `email_inbox` entitlement only at scanned layer; some R? |
| `tolls` | 17 | `admin_sensitive` entitlement only at scanned layer; some R? |
| `terminals` | 5 | Sign-in only |
| `trailers` | 4 | Sign-in only |
| `fleet` | 1 | Sign-in only |
| `dashboard` | 2 | Sign-in only |
| `dispatch` | 1 | Sign-in only |
| `meta` | 1 | Sign-in only |
| `me` | 2 | Uses caller ID; own-object semantics need confirmation |
| `auth` | 10 | Mix of public auth endpoints, sign-in-only me/refresh, and platform-JWT workspace operation |
| `dev_tools`, `dev_tools_db` | 3 + 4 | Only mounted with development/CI resolution shortcuts; check production mount behavior |

### Platform/public

- `platform_tenants`, `platform_global_booking_brokers`, `platform_extraction_learning`, `platform_testing`, and `platform_diagnostics` were reported to use `require_platform_admin_key` with a shared header secret; no person-based roles. Report's per-module counts total 20 vs 21 in summary.
- `public_signup` (12), `workspace_intake` (3), `gmail_pubsub` (1), health, root/`healthz`/`docs` and some auth routes were classified as intentionally public or token-based. Confirm authentication/token protection appropriate to each endpoint.

## 5. Investigation status after the follow-up helper audit

**Follow-up source:** Owner-supplied read-only audit of permission helpers outside `app/authz/` and the 47 router files (Nov 17 investigation). This additional report is a **static analysis**, not an executed authorization test. The points below distinguish **closed code-level questions**, **discrepancies**, and **remaining unknowns**. Closed questions are removed from the actionable investigation queue rather than requested again.

### Closed from source-code review — do not re-audit without new contrary evidence

| Previously open question | Established answer / limit |
|---|---|
| Which roles does the legacy admin rule accept? | `app/deps/admin.py` defines `TENANT_ADMIN_ROLES` and `FULL_ACCESS_ROLES` as the **same four subjects**: `OWNER`, `ADMIN`, `TENANT_ADMIN`, `TENANT_OWNER`. `require_tenant_admin`, common local helpers, and inline checks reuse this logic. |
| Are named Fuel permissions granular? | No: `require_fuel_capability` ultimately checks legacy tenant admin. Fuel's eight capability names **do not** independently apply stored person policies. |
| Are feature entitlements role permissions? | No: `require_entitlement` checks company-level feature availability, not a person's business permissions. |
| Is the RBAC admin router itself generally unguarded? | No: `app/routers/rbac_admin.py` uses a router-level `require_tenant_admin` dependency; the **separate** concern is that saved matrix changes are not enforced on most business routes. |
| What are the current competing evaluators? | Legacy admin checks are active at many routes; Casbin pilots and the stored-policy path are independent, disabled-by-default paths. The stored policy is not automatically a Casbin policy. |
| Are People job roles and active workspace authorization interchangeable? | No. People job roles such as Dispatcher/Driver do not by themselves cause the legacy `workspace_role` checks to grant access. |
| Does the source have *any* dedicated platform gate? | Yes. On pinned commit `8c83fd24d00eb73ad8ad3ff965c03852cab4a3a7`, `app/routers/platform_tenants.py` uses `require_platform_admin_key`. Its security properties still deserve the separate platform review if in scope. |

**Not closed by these findings:** actual flag values deployed on EC2/demo, concrete non-admin API responses, record/field scoping, service-level authorization, and full coverage.

### Contradictions found — do not use newer counts as verified

The follow-up helper report and the first 430-route inventory disagree. A targeted read of the **same pinned commit** `8c83fd24d00eb73ad8ad3ff965c03852cab4a3a7` shows:

| Module | New helper-audit claim | Source check at pinned commit |
|---|---|---|
| `driver_phones.py` | All 4 admin-gated | **3** mutating routes have `require_tenant_admin`; `GET /` has no such dependency |
| `onboarding.py` | Both routes admin-gated | **1** confirm route has `require_tenant_admin`; OCR route does not |
| `drivers.py` | 3 of 6 admin-gated | **2 of 6** decorated at the pinned scan; later manifest at `a229ab4` identifies **7 registered methods**, including always-405 `DELETE /api/v1/drivers/{driver_id}` |
| `people_workspace.py` | All 15 admin-gated | **Corrected after full route registration trace:** `request-documents` decorator is on `_public_request_base_url`, not the intended `_require_admin` handler. Other normal People handlers have the guard; the registered request-documents route is miswired (WIRE-06). |
| `trucks.py` | 16 routes | **9** route decorators; role helper is invoked for equipment writes, not broad CRUD |
| `trailers.py` | 8 routes | **4** route decorators |
| `people_account.py` | 8 routes | **10** route decorators; 7 change actions check `has_full_access` |
| Platform gate | Platform admin session cookie | **Code drift:** pinned `8c83fd24` used `require_platform_admin_key`; later `a229ab4` has `require_platform_admin_session` on 21 platform entries. Both are true for their respective revisions, not a contemporaneous contradiction. |

Some counters may differ because reports use different scanning rules; the numbers above are **pinned-file decorator / explicit role check observations**, not a runtime route census. Existing route-summary tables in section 4 are preserved as the **original report**, not silently rewritten to a new interpretation.

**Completed service-level read with later corrections:** [CASBIN_PEOPLE_LOADS_TRIPS_FINDINGS.md](CASBIN_PEOPLE_LOADS_TRIPS_FINDINGS.md) records P1–P8, L1–L5 and T1–T3. Account-change and People-document-write admin gates were found. **The earlier claim of missing `get_current_user` on People-document reads was refuted by the transitive entitlement dependency.** Missing person/role authorization on those reads remains open. Request-documents is additionally **miswired** (WIRE-06). Physical Load deletion is disabled by its service. Avoid repeated broad scans; pursue targeted open issues.

### Still open — focused investigation queue

1. **People sensitive access — targeted verification (highest priority):** P5 document reads **do invoke `get_current_user` via entitlement**, but do not check **role or own-person document scope**. SEC-02 and SEC-03 session/tenant bypass claims are **CLOSED-REFUTED**. Verify permitted reader roles and file metadata exposure; investigate P1/P2/P8 restricted-role response fields and `build_sign_in_security_panel`. **WIRE-06** tracks the misregistered request-documents handler. **Payroll remains excluded.**
2. **Operational mutations — remaining questions:** For Loads/Trips the inspected service paths already establish that tenant/state checks are not role checks; now verify actual environment flags, draft-PDF scope and trip-cancel audit. For Fuel, Brokers, Tolls, equipment and email, trace service-level checks not yet examined. Avoid repeating the Loads/Trips general scan.
3. **Record and tenant boundaries:** Inspect query and service checks on individual resources, user-to-person links, tenant DB isolation, and whether caller-ID (`R?`) usages are authorization versus audit stamps. Compare list, detail, download and export behavior.
4. **Actual environment flags:** Confirm the enabled/disabled state of Casbin pilot and stored-policy enforcement in permitted local, demo, and production configurations. Source-code defaults alone do not settle deployment state.
5. **Accurate route manifest:** Claude reports a generated FastAPI manifest at `a229ab4`: **444 production-like method/path entries**, plus **7 dev-only = 451**, with 0 duplicate keys. **Compare the 451 source-derived checklist rows with Claude's actual scratch runtime export**; no invented or unverified entries and no checkboxes marked complete. Keep 428/430/432 as historical figures (430 unreproduced). Pilots: **21 method/path entries, 22 dependency instances** (17 Loads, 5 Dispatch), plus one conditional audit-events call; the old 28 figure was a mistaken text tally. **No new generic helper scan necessary.**
6. **Policy-to-operation mapping:** Map the screen's stored 33 matrix items, Fuel's capability vocabulary, Casbin's 37 prospective objects, and actual endpoint operations. Identify absent/ambiguous mappings; inspect how stored policies could be fed into Casbin without adding a competing evaluator.
7. **Casbin capability experiment (read-only/throwaway):** Validate multiple access roles, tenant-scoped policies, an individual deny overriding grants, and a true person-owned record condition. Confirm planned per-record vs SQL-list filter parity; do not make a migration decision solely from the experiment.
8. **Other execution paths:** Verify exports, reports, PDFs, private file downloads, async/background work, token/public flows, OAuth/webhook handlers and remaining platform controllers for appropriate checks. Investigate only where relevant evidence identifies a meaningful gap.
9. **Negative authorization tests:** When explicitly approved, test admin, ordinary member, self-only and restricted users against the critical paths; never equate “no check found in router” with proof of unrestricted live access.

**Priority order:** establish actual protection of active People data and critical business mutations; reconcile relevant route contradictions; then investigate policy-to-Casbin integration. **Payroll is out of scope until development starts.** Keep implementation/flag changes out of this phase.

## 6. Important engineering guardrails

- **Do not add another module-local RBAC scheme.** Future work should use the reviewed common authorization contract, not invent a custom role check in each module.
- **Do not equate an entitlement with user authorization.** A company's enabled subscription feature is not a grant to every employee.
- **Do not remove legacy guards based on a static inventory.** Establish their current behavior first, then design a reviewed migration.
- **Do not silently preserve overbroad grants either.** “Preserve behavior” is an integration strategy, not approval of insecure access.
- **Do not treat the prospective CSV as shipped access.** Use the separate prospective inventory for proposed objects and this report for investigated routes.
- **No implementation authorization:** do not modify `MASTER.md`, policy files, permissions, routes, enforcement flags, database schema, or user-facing roles from this report.

## 7. Scan limitations (explicit from source)

- Source scripts were scratch-only and are not attached to this document.
- Only files matching the scanner's `app/*.py` coverage were included; `tenant_api` (1 route), nested/dynamic routes and service-layer checks were not exhaustively classified.
- Helper function matching could misclassify identically named helpers.
- 56 inline admin-check routes were examined: 54 produced immediate 403s; two OAuth callback checks remained uncertain. A separate check of 72 helper/body routes was also reported.
- No restricted-user live API tests were performed.
- This report does **not** prove an exploit, a cross-tenant leak, or full RBAC compliance.

---

**Next checkpoint:** Review the open questions with evidence. Keep this inventory separate from the prospective Casbin object catalog, then decide specific architectural changes only after owner approval.
