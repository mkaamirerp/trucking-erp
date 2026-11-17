# Casbin / RBAC — API Route Enforcement Inventory

> **Status:** investigative snapshot, **not** an approved policy, a complete security audit, or proof of exploitability.
>
> **Source:** Claude's read-only report supplied by the owner, scanned from \`people-slice-1\` at commit \`8c83fd24d00eb73ad8ad3ff965c03852cab4a3a7\`. The scripts/raw scan results remain outside the repository on the owner's laptop and are **not** included here. No live endpoint testing was performed.
>
> **Authority:** [MASTER.md](MASTER.md) remains the RBAC design authority; [casbin.md](casbin.md) captures cross-module drift and open design concerns; [CASBIN_PROSPECTIVE_PERMISSION_INVENTORY.md](CASBIN_PROSPECTIVE_PERMISSION_INVENTORY.md) records the **proposed Casbin objects**, not enforced routes.

## 1. Purpose and limits

This inventory records **how the API was reported to be protected in the scanned code**, including legacy checks, feature-plan checks, disabled Casbin gates, and public/token endpoints. Its purpose is to preserve the concrete evidence that modules developed different authorization patterns without one enforced contract.

**Important distinction:** Authentication (signed in), tenant selection, plan entitlement, role authorization, object/record ownership, and business-state validation are separate layers. A route with no visible role check is **not automatically an exploitable vulnerability**. The original scan did not fully inspect the service layer or run requests as restricted users.

### Who and operations (notation from source report)

| Symbol | Meaning |
|---|---|
| \`A\` | Owner, Admin, Tenant Admin, Tenant Owner (legacy admin checks) |
| \`S\` | Any signed-in, active tenant member, irrespective of role |
| \`P\` | Public or token-based endpoint |
| \`K\` | Platform secret key |
| \`+plan:x\` | Tenant must have entitlement \`x\`; **not** a user/role grant |
| \`R\`, \`C/A\`, \`E\`, \`D\` | Read; create/action; edit; delete |
| \`R?\` | Caller ID appears in route body; own-record restriction **not verified** |

The resource labels in the original scan were inferred from the beginning of paths, **not independently established resource/action mappings**.

## 2. Baseline authentication and isolation — as reported

- \`app/middleware/tenant_context.py\` / \`TenantContextMiddleware\`: the report states ordinary tenant routes require a signed-in user, an active tenant membership, and tenant resolution from the host. **Middleware does not decide business roles.**
- The report lists exceptions for login/recovery, selected auth/OTP, public, applicant-token, and Gmail/Microsoft webhook endpoints. Each exception needs its own authentication or token review.
- \`get_tenant_db\`: the report states tenant routes use their tenant's database. Individual query predicates and non-tenant resources were **not** inspected for full isolation.
- Role determination was reported as the JWT's first role or the tenant user's \`workspace_role\`. Confirm identity/role consistency in each authentication path.
- No verified general person-owned/record-owned permission layer was identified in this static review. \`R?\` is an unresolved hint, **not** a verified restriction.

## 3. Route classification totals

| Scanned authorization status | Routes (report) | Meaning |
|---|---:|---|
| Active legacy admin-role check | ~158 | Checks one of four admin role labels |
| Sign-in only, no role check identified | 188 | May have deeper checks not examined |
| Casbin gate present, disabled by flag | 21 | Gate exists; treated as sign-in-only while disabled |
| Platform key | 21 | Key-based, not person-role authorization |
| Public / token based | 42 | Requires separate token/public-surface assessment |
| **Reported scan total** | **430** | Static counts, not live outcomes |

The **earlier** rough scan estimated 428 routes and 17 Casbin gates. The later report says 430 / 21 after including dispatch gates and router-level checks. The platform section separately enumerates **20 platform routes**, while the total table says **21**: reconcile before treating either platform figure as definitive. Also, \`tenant_api\` and dynamically registered or nested routes may be missing.

## 4. Findings by module

This is the **reported module-level detail**, not a verified exhaustive 430-row export.

### Consistently admin-gated in this scan

| Module | Count | Reported access | Notable scope |
|---|---:|---|---|
| \`admin_email_config\` | 18 | A + \`email_mailbox\` | Authorization, mailbox test/sync; 2 OAuth callbacks remain unclear |
| \`admin_onboarding\` | 4 | A + \`admin_sensitive\` | Invite/reject/onboarding administrative actions |
| \`dispatch_numbering_admin\` | 2 | A + \`admin_sensitive\` | Dispatch numbering GET/PUT |
| \`driver_person_extension\` | 2 | A + \`admin_sensitive\` | GET/PUT person extension |
| \`tenant_admin\` | 5 | A + \`admin_sensitive\` | Company/setup/admin settings |
| \`rbac_admin\` | 12 | A | Matrix, audit, policies, member assignments and limits |
| \`fuel\` | 55 | A + \`admin_sensitive\` | Providers, review, reconciliation, uploads and manual entry |

**Fuel clarification:** \`app/deps/fuel_rbac.py\` uses named Fuel capabilities but ultimately checks the same four admin roles through \`is_tenant_admin\`. It is not independently enforcing fine-grained Fuel policies. Changes in the Roles & Permissions screen are not applied to these 55 routes under the reported disabled stored-policy state.

**RBAC screen clarification:** \`rbac_admin\` endpoints are protected against non-admin changes, but the policies saved by the screen are not generally enforced while \`rbac_policy_enforcement\` is off.

### Mixed admin-gated and sign-in-only

| Module | Count | Reported admin-gated operations | Reported sign-in / token-only operations |
|---|---:|---|---|
| \`driver_onboarding\` | 31 | 16 review/approval/application-management operations | 15 applicant-token paths (special token credentials) |
| \`drivers\` | 6 | Create and update | List, detail, summary, assignment hints |
| \`driver_phones\` | 4 | Create, delete, reactivate | List |
| \`load_lab\` | 9 | OpenAI smoke test, delete runs | Run reads, extraction/review and some actions; some R? |
| \`onboarding\` | 2 | License confirm | Driver-license OCR |
| \`trucks\` | 9 | Equipment-state confirmation and confirm-current | List/detail, create/edit truck, hints and equipment-state read |
| \`pay_runs\` | 10 | Create, generate, finalize pay runs | Pay-run list/detail/payees/items, settlement and pay-document read/download (+ payroll plan) |
| \`payroll\` | 16 | Create/open/close periods; create/update/deactivate pay profiles | Period/profile reads, period update; pay-entry create/list/edit/void; summary (+ payroll plan) |
| \`people_account\` | 10 | Invite, unlock, resend, suspend, remove, reactivate, access-level update | Resolve-login-user, account read, sign-in-security read (+ admin-sensitive plan) |
| \`people_documents\` | 9 | Add/deactivate/review/files changes | Person-document reads/files/download (+ driver-documents plan); upload-session paths use entitlement only |
| \`people_workspace\` | 15 | 14 People details, compensation, audit, role configuration, editing, suspend/disable/reactivate | Request-documents (+ admin-sensitive plan) |
| \`audit_events\` | 1 | None shown at route | Read by entity; \`load\` entity uses disabled Loads gate, other types unverified |

### No active role gate identified by the scan

| Module | Count | Reported pattern / noteworthy operations |
|---|---:|---|
| \`brokers\` | 33 | Signed-in CRUD for brokers, contacts, domains, aliases, known senders |
| \`customs_brokers\` | 11 | Signed-in search/CRUD and contact CRUD |
| \`trips\` | 21 | Cancel, load changes, stops, custody transitions, completion and reads; 4 dispatch pilot gates disabled, some R? |
| \`loads\` | 21 | Parse/confirm, mark ready, cancel, delete, POD, PDF, notes; list/create/update and rate-confirmation paths with disabled Casbin gate |
| \`future_movement_plans\` | 8 | Disabled Casbin gates; convert checks two prospective capabilities |
| \`load_workspace_drafts\` | 8 | Seven without role gate; promote has disabled Casbin gate |
| \`email_threads\` | 18 | \`email_inbox\` entitlement only at scanned layer; some R? |
| \`tolls\` | 17 | \`admin_sensitive\` entitlement only at scanned layer; some R? |
| \`terminals\` | 5 | Sign-in only |
| \`trailers\` | 4 | Sign-in only |
| \`fleet\` | 1 | Sign-in only |
| \`dashboard\` | 2 | Sign-in only |
| \`dispatch\` | 1 | Sign-in only |
| \`meta\` | 1 | Sign-in only |
| \`me\` | 2 | Uses caller ID; own-object semantics need confirmation |
| \`auth\` | 10 | Mix of public auth endpoints, sign-in-only me/refresh, and platform-JWT workspace operation |
| \`dev_tools\`, \`dev_tools_db\` | 3 + 4 | Only mounted with development/CI resolution shortcuts; check production mount behavior |

### Platform/public

- \`platform_tenants\`, \`platform_global_booking_brokers\`, \`platform_extraction_learning\`, \`platform_testing\`, and \`platform_diagnostics\` were reported to use \`require_platform_admin_key\` with a shared header secret; no person-based roles. Report's per-module counts total 20 vs 21 in summary.
- \`public_signup\` (12), \`workspace_intake\` (3), \`gmail_pubsub\` (1), health, root/\`healthz\`/\`docs\` and some auth routes were classified as intentionally public or token-based. Confirm authentication/token protection appropriate to each endpoint.

## 5. Highest-value verification questions

These are **open investigations**, not claims that a restricted user successfully accessed protected data:

1. **Payroll exposure and modification:** Can a non-admin active member read pay-run payees/items or download another person's pay documents? Can that member create/edit/void pay entries or update pay periods? Check full response models, service-layer guards, entitlements and actual restricted-user outcomes.
2. **People account/security visibility:** Can one member request another person's \`/people/{id}/account\` and \`sign-in-security\` response? What sensitive fields are returned, and are any service-level constraints present?
3. **Trip and Load mutations:** Do service/business-state checks restrict cancellation, completion, custody transitions, load deletion, Rate Confirmation edits and document operations despite missing/disabled route-level role gates?
4. **Tenant and own-record boundaries:** Verify membership, tenant DB routing, user/person linkage, query constraints, and whether \`R?\` usages represent actual ownership checks or merely audit stamps.
5. **Environment flags:** Inspect permitted config sources separately for local, demo and production. The source scan confirmed **defaults**, not actual flag values in deployed environments; local.env / EC2 settings were not inspected.
6. **Full enforcement surface:** Inspect service calls, router-level dependencies, mounted subrouters/dynamic routes, \`tenant_api\`, exports, PDFs, file downloads, background jobs and non-HTTP callers.
7. **Route totals and coverage:** Reconcile 430 versus 428, 21 versus 17 Casbin-gated routes, and 21 versus 20 platform-key routes using a generated endpoint table with source evidence.
8. **Policy consumption:** Map every business operation to a canonical resource/action, to the existing enforcement function (if any), and to the proposed 37-object Casbin catalog; do not assume the catalog covers a route merely because a matching object name exists.
9. **Stored-policy behavior:** Verify which 33 matrix items are saved and read, whether they ever reach Casbin, and whether the disabled stored-policy path can supersede Casbin when flags change.
10. **Negative tests and parity:** After the exact access contract is agreed, validate as admin, dispatcher, other member and self-only principal; include denied requests and list-vs-detail record-scope parity. Do not infer security from successful administrator tests.

## 6. Important engineering guardrails

- **Do not add another module-local RBAC scheme.** Future work should use the reviewed common authorization contract, not invent a custom role check in each module.
- **Do not equate an entitlement with user authorization.** A company paying for Payroll is not a grant to every employee.
- **Do not remove legacy guards based on a static inventory.** Establish their current behavior first, then design a reviewed migration.
- **Do not silently preserve overbroad grants either.** “Preserve behavior” is an integration strategy, not approval of insecure access.
- **Do not treat the prospective CSV as shipped access.** Use the separate prospective inventory for proposed objects and this report for investigated routes.
- **No implementation authorization:** do not modify \`MASTER.md\`, policy files, permissions, routes, enforcement flags, database schema, or user-facing roles from this report.

## 7. Scan limitations (explicit from source)

- Source scripts were scratch-only and are not attached to this document.
- Only files matching the scanner's \`app/*.py\` coverage were included; \`tenant_api\` (1 route), nested/dynamic routes and service-layer checks were not exhaustively classified.
- Helper function matching could misclassify identically named helpers.
- 56 inline admin-check routes were examined: 54 produced immediate 403s; two OAuth callback checks remained uncertain. A separate check of 72 helper/body routes was also reported.
- No restricted-user live API tests were performed.
- This report does **not** prove an exploit, a cross-tenant leak, or full RBAC compliance.

---

**Next checkpoint:** Review the open questions with evidence. Keep this inventory separate from the prospective Casbin object catalog, then decide specific architectural changes only after owner approval.
