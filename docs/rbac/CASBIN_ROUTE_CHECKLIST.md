# TruckERP RBAC — Master Route Checklist

> **Living audit tracker.** A route is not accounted for because a module was scanned; it is accounted for only when its **HTTP method + complete registered path** appears in the route ledger, with its security checks and evidence. This file tracks investigation and does not authorize code changes.
>
> **Updated working baseline:** Claude reports **444 registered method/path entries in a production-like FastAPI import at commit `a229ab4`**, or **451 including 7 conditional dev-tools entries**. The earlier **428 / 430 / 432** are historical/static figures, **not the current mapping target**; 430 remains unreproduced. The raw manifest files are still on Claude's scratch filesystem, **not yet imported into this repository**. Do not mark all 444 reviewed or invent route rows.
>
> **Branch:** `people-slice-1`. **Registration reference:** `app/main.py` as reviewed for this checkpoint. **Scope:** all mounted API routes, including public/token, platform, health, conditional development and unfinished modules. **Payroll is explicitly DEFERRED from security investigation** at the owner's direction; it must remain present in the full route count (if mounted), and must never be marked completed merely because deferred.
>
> **Authority and evidence:** [MASTER](MASTER.md) (RBAC decisions), [casbin.md](casbin.md) (cross-module lessons), [CASBIN_ROUTE_ENFORCEMENT_INVENTORY.md](CASBIN_ROUTE_ENFORCEMENT_INVENTORY.md) (investigative findings and open questions), [CASBIN_PROSPECTIVE_PERMISSION_INVENTORY.md](CASBIN_PROSPECTIVE_PERMISSION_INVENTORY.md) (37 *proposed*, not active, Casbin objects). These files retain findings; this file owns the **route-by-route audit progress**.

## Owner rule — two checklists, one user-permission engine

**[MASTER.md](MASTER.md) is authoritative:** every **permission-bearing user operation** must use the central Casbin engine (page/module access; view/list/read/download; create/update/delete/cancel/approve; field and own-record scope). HTTP login, session/token validity, tenant checks, entitlements and service business rules are independent requirements; they are not permission grants.

**Two separate reviews for every registered HTTP method + full path:**

1. **HTTP/security checklist:** Is the route correctly registered? Does it use the required login/session, tenant, token/signature, subscription, public/technical, and security controls? A legitimate login, health, docs or verified webhook route may have **no user-permission decision**, with an explicit reason and appropriate security checks.
2. **Casbin user-permission checklist:** Is this a permission-bearing action? If so, identify its principal, tenant/domain, object, action, field/record scope, and whether Casbin actually enforces that decision. A missing or disabled Casbin binding is **an open issue**, not an acceptable “login-only” completion. Do not use “technical” as an exemption for a protected applicant/platform/business operation.

The **People → Access** screen manages policies; it is not a separate evaluator. Application business-state/assignment checks still apply. For each route, the ledger must carry **both** classifications, the matched issue IDs from [CASBIN_ISSUE_REGISTER.md](CASBIN_ISSUE_REGISTER.md), and evidence. A route's static-review checkbox never means its permission issue is fixed. Retain all registered routes, including public and Payroll (Payroll is **DEFERRED** for current investigation).

**The target requirement is not fully enforced in code today.** Continue read-only mapping; retain current safeguards pending owner-approved migration and negative testing.

## How to use this file — required process

1. **Enumerate from the running FastAPI registration table without calling business endpoints.** In a read-only local context, inspect `app.routes` / `APIRoute` to export each registered **method + full path**, router module, endpoint function and source reference. Also account separately for direct `@app` routes, automatically provided docs/OpenAPI endpoints, conditional mounts, and any nested/dynamic routers. Record the revision and environment used for enumeration. **Do not confuse source decorator count with registered-route count.**
2. **Reconcile the denominator first.** Report *registered method/path entries*, *excluded framework-generated paths*, *environment-conditional entries*, *duplicate method/path keys*, *routes in modules not found in the source registration list*, and *unmatched source decorators*. Use the **444/451** registered baseline at the pinned revision; document **428/430/432** as historical scan differences before declaring a final total. A route with two methods is two entries; a route mounted twice is not automatically one entry. Do not silently drop public, platform, dev, or deferred routes.
3. **Populate the one-to-one route ledger** below, grouped by module, with an unchecked `- [ ]` per **actual route**. Use a stable identifier `METHOD full/path` plus source/router identity when needed. Keep alphabetical or registered order consistent. No route can vanish in later updates; mark removed/replaced with commit evidence.
4. **Investigate one route at a time**, tracing authentication, tenant, plan, route dependencies, inline/helper and service checks, record/field scoping, any Casbin/stored-policy flags, and the actual business action. Put **file/function/line evidence** with each entry or in a uniquely keyed linked evidence report. The source path alone is not sufficient to complete it.
5. **Check `[x]` only when the static authorization path has been reviewed and recorded** (or when intentional public/token/conditional behavior is reviewed and recorded). “Checked” means *investigation accounted for*, **not** “secure” or “live-tested.” If restricted-user testing is still needed, mark `TEST-PENDING` or `RISK-OPEN` in the entry even when `[x]`.
6. **Defer Payroll accurately:** label every Payroll/pay-run route `DEFERRED — module not started`; keep it **unchecked**, and count it in the separate deferred tally. Do not spend the current investigation on Payroll.
7. **Keep the proof of completeness:** `Manifest count = checked + unchecked active entries`; no unexplained or duplicate route keys; all registered routers accounted for; every exception justified. If code changes after the baseline, use a manifest diff and reconcile added/removed methods before marking overall coverage complete.
8. **Work sequentially and commit documentation checkpoints** after each module. Preserve completed evidence and unresolved questions. No code edits, deployments, policy changes, migrations or live mutating tests without owner approval.

### Status vocabulary

- `UNREVIEWED`: route enumerated, security trace still missing; checkbox `[ ]`.
- `REVIEWED / RISK-OPEN`: traced and documented, but risk requires action; checkbox `[x]`, explicit risk label.
- `REVIEWED / TEST-PENDING`: static checks documented; a safe restricted-user test still required; checkbox `[x]`, explicit test-pending label.
- `REVIEWED / EXPECTED`: documented intended public/self-service/platform behavior; checkbox `[x]`, with evidence.
- `DEFERRED`: Payroll/pay-run route excluded until module starts; checkbox remains `[ ]`, separated from “under active review.”
- `UNKNOWN / BLOCKED`: could not trace; checkbox `[ ]` and state missing evidence. **Never assume allow or deny.**
- `REMOVED`: route no longer registered; preserve record with source revision and a manifest diff, excluded from current active denominator.

## Progress and reconciliation

| Metric | Current value | Required proof |
|---|---:|---|
| New registered-route baseline | **444 production-like / 451 including 7 dev routes (reported)** | Claude FastAPI introspection at `a229ab4`; raw manifest to be checked into documentation |
| Earlier counts | **428 / 430 / 432 (historical)** | 432 may equal 428 source decorators + 4 direct; 430 unreproduced |
| Router registrations from `app/main.py` | **47 mounted (49 listed; R14 fleet and R20 onboarding REMOVED, kept for history)** | All listed in registration index below; reconciled 2026-11-18 |
| Distinct mounted router source files | **48** | `people_documents.py` mounted twice |
| Direct `@app` routes noted | **4** | See direct-route source index below |
| Registered method/path count | **451 source-derived** = **444 production-like + 7 conditional dev** | Exactly matches Claude's reported method counts; actual scratch `app.routes` export not compared row by row |
| Routes entered individually in ledger | **451** | Each contains method, full path, file, decorator line, registered handler name and review fields; 7 marked DEV-ONLY |
| Fully statically reviewed routes | **0** | Checkboxes only after documented trace |
| Reviewed with risk/test outstanding | **0** | Separate from “secure” |
| Deferred Payroll routes | **26** | Individually present and unchecked; 16 payroll + 10 pay runs |
| **FastAPI reconciliation 2026-11-18 (`people-slice-1`)** | **441 registered API routes** (one-off isolated import, `ENVIRONMENT=test`) + 7 conditional dev-tools (not mounted in that import; verified from router source) + 3 **REMOVED** entries (`GET /api/v1/fleet` `70721a2`; `POST /api/v1/onboarding/driver-license/ocr` and `/confirm` `3e792f8`) = **451 ledger rows**; 0 unmatched, 0 duplicate method/path keys in the ledger; 5 framework entries (`/openapi.json`, `/docs`, `/docs/oauth2-redirect`, `/redoc`, `/static`) intentionally not ledgered | Path, file, handler and decorator line of every row compared with the registered route; the 4 direct routes are repeated in the source index (lines 145-148) by design |
| Unreconciled/duplicate/conditional entries | **0 duplicate method/path keys in this ledger; 7 conditional dev; 430 historical count unreproduced** | Confirm exact row parity with Claude's FastAPI export; source-derived counting alone does not settle runtime registration |

**Completeness rule:** All routes must appear in the manifest and the ledger, including public routes and explicitly deferred Payroll. *Audit complete* requires every active non-deferred route to have a checked, evidenced result, every deferred route counted, and no unexplained count difference. A status of `RISK-OPEN` must not be mistaken for remediation.

## Registered-route snapshot from Claude's Nov 17 report

> **Reconciliation checkpoint:** Claude generated the FastAPI `app.routes` report at commit `a229ab4` without calling business endpoints. GPT-6 independently reconstructed all **451 source-derived method/path entries** at the same pinned commit and inserted them below. **Counts and per-method distribution match** Claude's report, but its raw `ledger.tsv`/`ledger.json` are still inaccessible here, so **row-level parity with the runtime export remains unverified**. Re-pin and diff after any code changes.

| Category | Count |
|---|---:|
| Production-like registered methods + paths | **444** |
| Conditional development-only methods + paths | **7** |
| Combined route manifest (`ledger.tsv`) | **451** |
| Distinct production-like paths | 373 |
| Duplicate method/path keys observed | 0 |
| Production-like router entries | 440 |
| Direct app entries | 4 |
| Framework OpenAPI/docs paths excluded | 4 |
| Static mounts excluded | 1 |
| Production-like registered pilot-gated entries | **21** |
| Pilot dependency instances across those entries | **22** (17 Loads, 5 Dispatch) |
| Additional conditional Loads pilot call | **1** (`GET /api/v1/audit-events/by-entity`, only when `entity_type=load`) |
| Payroll/pay-run route entries | **26 — DEFERRED** |

**Coarse per-entry gate labels (reported; not service-level proof):** 172 signed-in-only; 147 legacy admin; 51 public/token; 26 deferred Payroll; 22 signed-in with disabled pilot or conditional audit; 21 platform session; 3 public direct; 2 no user dependency (HTML shell GET `/dashboard`, permanently 405 DELETE `/api/v1/drivers/{driver_id}`). These add to 444, but do **not** establish that missing helper/service checks are absent.

**Specific route-wiring defect:** `POST /api/v1/people/{person_id}/request-documents` currently registers `_public_request_base_url`, **not** the intended admin-protected request handler, due to a misplaced decorator in `people_workspace.py:560–572`. See **WIRE-06** in [issue register](CASBIN_ISSUE_REGISTER.md). No repair approved.

**Manifest milestone reached — source-derived ledger populated:** **451 separate method/path entries**, including **7 DEV-ONLY** and **26 DEFERRED Payroll**, with **312 entries linked to candidate existing issue IDs** (many issues span entire modules). No method/path duplicates and no missing endpoint handler names were detected. The remaining tasks are to **compare each entry to Claude's raw FastAPI export** and then review actual HTTP/security dependency chains and Casbin resource/action enforcement individually. All 451 ledger checkboxes are still unchecked; no live or negative tests were performed.

## Router registration index (source coverage; NOT individual permission review)

These are source registration **units** seen in `app/main.py`, not 49 routes. A checkbox here is marked only when **all route entries for that registration** have been reconciled against the canonical registered-route ledger. None is reviewed yet.

- [ ] **R01** — `app/routers/health.py` · `router` · include prefix `/api/v1` · `app/main.py:164`
- [ ] **R02** — `app/routers/public_signup.py` · `router` · `app/main.py:165`
- [ ] **R03** — `app/routers/workspace_intake.py` · `router` · include prefix `/api/v1/public` · `app/main.py:166`
- [ ] **R04** — `app/routers/platform_tenants.py` · `router` · `app/main.py:167`
- [ ] **R05** — `app/routers/platform_admin_auth.py` · `router` · `app/main.py:168`
- [ ] **R06** — `app/routers/platform_extraction_learning.py` · `router` · `app/main.py:169`
- [ ] **R07** — `app/routers/platform_global_booking_brokers.py` · `router` · `app/main.py:170`
- [ ] **R08** — `app/routers/platform_diagnostics.py` · `router` · `app/main.py:171`
- [ ] **R09** — `app/routers/platform_testing.py` · `router` · `app/main.py:172`
- [ ] **R10** — `app/routers/drivers.py` · `router` · include prefix `/api/v1` · `app/main.py:173`
- [ ] **R11** — `app/routers/driver_person_extension.py` · `router` · include prefix `/api/v1` · `app/main.py:174`
- [ ] **R12** — `app/routers/people_account.py` · `router` · `app/main.py:175`
- [ ] **R13** — `app/routers/people_directory.py` · `router` · `app/main.py:176`
- [ ] **R14** — `app/routers/fleet.py` · `router` · include prefix `/api/v1` · `app/main.py:179` · **REMOVED** in commit `70721a2` (registration and source file deleted)
- [ ] **R15** — `app/routers/driver_phones.py` · `router` · include prefix `/api/v1` · `app/main.py:177`
- [ ] **R16** — `app/routers/people_documents.py` · `router` · include prefix `/api/v1` · `app/main.py:178`
- [ ] **R17** — `app/routers/people_documents.py` · `upload_public_router` · `app/main.py:179`
- [ ] **R18** — `app/routers/application_onboarding_admin.py` · `router` · `app/main.py:180`
- [ ] **R19** — `app/routers/application_onboarding.py` · `router` · `app/main.py:181`
- [ ] **R20** — `app/routers/onboarding.py` · `router` · `app/main.py:185` · **REMOVED** in commit `3e792f8` (registration and source file deleted)
- [ ] **R21** — `app/routers/meta.py` · `router` · `app/main.py:182`
- [ ] **R22** — `app/routers/payroll.py` · `router` · `app/main.py:183`
- [ ] **R23** — `app/routers/pay_runs.py` · `router` · `app/main.py:184`
- [ ] **R24** — `app/routers/me.py` · `router` · `app/main.py:185`
- [ ] **R25** — `app/routers/auth.py` · `router` · `app/main.py:186`
- [ ] **R26** — `app/routers/brokers.py` · `router` · include prefix `/api/v1` · `app/main.py:187`
- [ ] **R27** — `app/routers/customs_brokers.py` · `router` · include prefix `/api/v1` · `app/main.py:188`
- [ ] **R28** — `app/routers/loads.py` · `router` · include prefix `/api/v1` · `app/main.py:189`
- [ ] **R29** — `app/routers/load_workspace_drafts.py` · `router` · include prefix `/api/v1` · `app/main.py:190`
- [ ] **R30** — `app/routers/terminals.py` · `router` · include prefix `/api/v1` · `app/main.py:191`
- [ ] **R31** — `app/routers/trips.py` · `router` · include prefix `/api/v1` · `app/main.py:192`
- [ ] **R32** — `app/routers/future_movement_plans.py` · `router` · include prefix `/api/v1` · `app/main.py:193`
- [ ] **R33** — `app/routers/load_lab.py` · `router` · include prefix `/api/v1` · `app/main.py:194`
- [ ] **R34** — `app/routers/audit_events.py` · `router` · include prefix `/api/v1` · `app/main.py:195`
- [ ] **R35** — `app/routers/dispatch.py` · `router` · include prefix `/api/v1` · `app/main.py:196`
- [ ] **R36** — `app/routers/trucks.py` · `router` · include prefix `/api/v1` · `app/main.py:197`
- [ ] **R37** — `app/routers/trailers.py` · `router` · include prefix `/api/v1` · `app/main.py:198`
- [ ] **R38** — `app/routers/dashboard.py` · `router` · include prefix `/api/v1` · `app/main.py:199`
- [ ] **R39** — `app/routers/dev_tools.py` · `router` · `app/main.py:202` · **Dev/CI conditional registration**
- [ ] **R40** — `app/routers/dev_tools_db.py` · `router` · `app/main.py:203` · **Dev/CI conditional registration**
- [ ] **R41** — `app/routers/tenant_admin.py` · `router` · `app/main.py:204`
- [ ] **R42** — `app/routers/rbac_admin.py` · `router` · `app/main.py:205`
- [ ] **R43** — `app/routers/dispatch_numbering_admin.py` · `router` · `app/main.py:206`
- [ ] **R44** — `app/routers/admin_email_config.py` · `router` · `app/main.py:207`
- [ ] **R45** — `app/routers/fuel.py` · `router` · include prefix `/api/v1` · `app/main.py:208`
- [ ] **R46** — `app/routers/tolls.py` · `router` · include prefix `/api/v1` · `app/main.py:209`
- [ ] **R47** — `app/routers/email_threads.py` · `router` · include prefix `/api/v1` · `app/main.py:210`
- [ ] **R48** — `app/routers/gmail_pubsub.py` · `router` · include prefix `/api/v1` · `app/main.py:211`
- [ ] **R49** — `app/routers/microsoft_graph_webhook.py` · `router` · include prefix `/api/v1` · `app/main.py:212`

### Direct application routes (source-only index)

- [ ] **GET** `/dashboard` — `app/main.py:221`
- [ ] **GET** `/` — `app/main.py:236`
- [ ] **GET** `/healthz` — `app/main.py:241`
- [ ] **GET** `/api/v1/healthz` — `app/main.py:246`

Also determine whether `/openapi.json`, `/docs`, `/redoc`, `/docs/oauth2-redirect` and other framework-provided paths are counted in the authoritative denominator. Do not silently equate a direct `@app` declaration with the framework's generated routes.

## Route-by-route ledger (source-derived, reconcile with Claude's FastAPI manifest)

> **Registration baseline:** `a229ab4`. These are **source-derived method/path entries** traced through `app/main.py` mounts and decorators; they match Claude's reported totals and method distribution, but its actual `app.routes` row export remains in its scratch folder and has **not** been compared. Do not claim independently verified runtime row parity until comparison. `[ ]` = **unreviewed**, even if a related issue or preliminary service finding already exists. **HTTP** and **Casbin** reviews are independent. All issues are tracked separately in [CASBIN_ISSUE_REGISTER.md](CASBIN_ISSUE_REGISTER.md).
>
> **Source of full path:** app mount prefix + router prefix + decorator path. Actual handler names and source lines are included to catch miswired decorators. `UNMAPPED` means the exact Casbin object/action has not yet been assigned; it does not claim no gate runs. Payroll routes must be kept as `DEFERRED` when listed.

### Router registrations 01–07

- [ ] **GET** `/api/v1/health` — `app/routers/health.py:5` · `health` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **GET** `/api/v1/public/tenant/{slug}` — `app/routers/public_signup.py:129` · `get_tenant_status` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-06
- [ ] **GET** `/api/v1/public/check-slug-availability` — `app/routers/public_signup.py:187` · `check_slug_availability` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-06
- [ ] **GET** `/api/v1/public/check-signup-email` — `app/routers/public_signup.py:220` · `check_signup_email_availability` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-06
- [ ] **GET** `/api/v1/public/check-signup-phone` — `app/routers/public_signup.py:236` · `check_signup_phone_availability` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-06
- [ ] **GET** `/api/v1/public/signup/draft` — `app/routers/public_signup.py:291` · `signup_draft_status` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-06
- [ ] **POST** `/api/v1/public/signup` — `app/routers/public_signup.py:308` · `public_signup` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-06
- [ ] **POST** `/api/v1/public/verify-otp` — `app/routers/public_signup.py:443` · `verify_otp` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-06
- [ ] **POST** `/api/v1/public/resend-otp` — `app/routers/public_signup.py:677` · `resend_otp` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-06
- [ ] **POST** `/api/v1/public/cancel-signup` — `app/routers/public_signup.py:725` · `cancel_signup` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-06
- [ ] **POST** `/api/v1/public/company-setup/w9-upload` — `app/routers/public_signup.py:737` · `upload_w9_document` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-06
- [ ] **GET** `/api/v1/public/company-setup/document` — `app/routers/public_signup.py:761` · `download_company_setup_document` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-06
- [ ] **GET** `/api/v1/public/company-setup/prefill` — `app/routers/public_signup.py:786` · `company_setup_prefill` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-06
- [ ] **POST** `/api/v1/public/company-setup` — `app/routers/public_signup.py:822` · `company_setup` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-06
- [ ] **GET** `/api/v1/public/workspace-intake/check-email` — `app/routers/workspace_intake.py:77` · `check_workspace_intake_email` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-06
- [ ] **POST** `/api/v1/public/workspace-intake` — `app/routers/workspace_intake.py:94` · `create_workspace_intake` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-06
- [ ] **POST** `/api/v1/public/workspace-intake/consume` — `app/routers/workspace_intake.py:140` · `consume_workspace_intake` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-06
- [ ] **GET** `/api/v1/public/workspace-intake/session` — `app/routers/workspace_intake.py:161` · `workspace_intake_session` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-06
- [ ] **GET** `/api/v1/platform/tenants` — `app/routers/platform_tenants.py:35` · `list_tenants` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-06
- [ ] **POST** `/api/v1/platform/tenants` — `app/routers/platform_tenants.py:53` · `create_tenant` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-06
- [ ] **POST** `/api/v1/platform/tenants/{tenant_id}/provision` — `app/routers/platform_tenants.py:77` · `provision_tenant` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-06
- [ ] **GET** `/api/v1/platform/tenants/{tenant_id}` — `app/routers/platform_tenants.py:175` · `get_tenant` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-06
- [ ] **POST** `/api/v1/platform/tenants/{tenant_id}/retry-provision` — `app/routers/platform_tenants.py:195` · `retry_provision` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-06
- [ ] **POST** `/api/v1/platform/auth/login` — `app/routers/platform_admin_auth.py:85` · `platform_admin_login` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-06
- [ ] **POST** `/api/v1/platform/auth/resend-code` — `app/routers/platform_admin_auth.py:108` · `platform_admin_resend_code` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-06
- [ ] **POST** `/api/v1/platform/auth/verify-code` — `app/routers/platform_admin_auth.py:123` · `platform_admin_verify_code` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-06
- [ ] **POST** `/api/v1/platform/auth/logout` — `app/routers/platform_admin_auth.py:166` · `platform_admin_logout` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-06
- [ ] **GET** `/api/v1/platform/auth/me` — `app/routers/platform_admin_auth.py:175` · `platform_admin_me` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-06
- [ ] **GET** `/api/v1/platform/extraction-sanitized-patterns` — `app/routers/platform_extraction_learning.py:21` · `list_sanitized_patterns` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-06
- [ ] **PUT** `/api/v1/platform/extraction-sanitized-patterns` — `app/routers/platform_extraction_learning.py:34` · `upsert_sanitized_pattern` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-06
- [ ] **GET** `/api/v1/platform/global-booking-brokers` — `app/routers/platform_global_booking_brokers.py:75` · `list_global_booking_brokers` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-06
- [ ] **GET** `/api/v1/platform/global-booking-broker-duplicate-candidates` — `app/routers/platform_global_booking_brokers.py:101` · `list_global_booking_broker_duplicate_candidates` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-06
- [ ] **POST** `/api/v1/platform/global-booking-brokers/merge/preview` — `app/routers/platform_global_booking_brokers.py:155` · `preview_global_booking_broker_merge` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-06
- [ ] **POST** `/api/v1/platform/global-booking-brokers/merge/execute` — `app/routers/platform_global_booking_brokers.py:192` · `execute_global_booking_broker_merge_endpoint` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-06
- [ ] **POST** `/api/v1/platform/global-booking-broker-duplicate-candidates/refresh` — `app/routers/platform_global_booking_brokers.py:220` · `refresh_global_booking_broker_duplicate_candidates_endpoint` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-06
- [ ] **PATCH** `/api/v1/platform/global-booking-broker-duplicate-candidates/{candidate_id}` — `app/routers/platform_global_booking_brokers.py:238` · `patch_global_booking_broker_duplicate_candidate` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-06
- [ ] **POST** `/api/v1/platform/global-booking-brokers` — `app/routers/platform_global_booking_brokers.py:303` · `create_global_booking_broker` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-06
- [ ] **GET** `/api/v1/platform/global-booking-brokers/{broker_id}/audit-events` — `app/routers/platform_global_booking_brokers.py:397` · `list_global_booking_broker_audit_events` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-06
- [ ] **PATCH** `/api/v1/platform/global-booking-brokers/{broker_id}/profile` — `app/routers/platform_global_booking_brokers.py:431` · `patch_global_booking_broker_profile` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-06
- [ ] **PATCH** `/api/v1/platform/global-booking-brokers/{broker_id}` — `app/routers/platform_global_booking_brokers.py:468` · `patch_global_booking_broker` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-06

### Router registrations 08–14

- [ ] **GET** `/api/v1/platform/login-failures` — `app/routers/platform_diagnostics.py:21` · `list_login_failures` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-06
- [ ] **POST** `/api/v1/platform/testing/login-lock-status` — `app/routers/platform_testing.py:33` · `testing_login_lock_status` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-06
- [ ] **POST** `/api/v1/platform/testing/unlock-login` — `app/routers/platform_testing.py:60` · `testing_unlock_login` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-06
- [ ] **POST** `/api/v1/platform/testing/unlock-platform-admin` — `app/routers/platform_testing.py:138` · `testing_unlock_platform_admin` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-06
- [ ] **POST** `/api/v1/drivers` — `app/routers/drivers.py:66` · `create_driver` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **GET** `/api/v1/drivers` — `app/routers/drivers.py:104` · `list_drivers` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: SEC-08
- [ ] **GET** `/api/v1/drivers/{driver_id}/assignment-hints` — `app/routers/drivers.py:185` · `get_driver_assignment_hints` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: SEC-08
- [ ] **GET** `/api/v1/drivers/{driver_id}` — `app/routers/drivers.py:203` · `get_driver` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: SEC-08
- [ ] **PATCH** `/api/v1/drivers/{driver_id}` — `app/routers/drivers.py:236` · `update_driver` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **DELETE** `/api/v1/drivers/{driver_id}` — `app/routers/drivers.py:332` · `delete_driver` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · KNOWN 405 stub
- [ ] **GET** `/api/v1/drivers/{driver_id}/summary` — `app/routers/drivers.py:340` · `driver_summary` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: SEC-08
- [ ] **GET** `/api/v1/driver-person-extensions/{person_id}` — `app/routers/driver_person_extension.py:25` · `get_driver_person_extension` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **PUT** `/api/v1/driver-person-extensions/{person_id}` — `app/routers/driver_person_extension.py:52` · `upsert_driver_person_extension` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **GET** `/api/v1/people/resolve-login-user/{platform_user_id}` — `app/routers/people_account.py:105` · `resolve_login_user` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: SEC-07
- [ ] **GET** `/api/v1/people/{person_id}/account` — `app/routers/people_account.py:119` · `get_person_account` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: SEC-05
- [ ] **GET** `/api/v1/people/{person_id}/account/sign-in-security` — `app/routers/people_account.py:130` · `get_person_sign_in_security` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: SEC-06
- [ ] **POST** `/api/v1/people/{person_id}/account/unlock-sign-in` — `app/routers/people_account.py:144` · `unlock_person_sign_in` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **POST** `/api/v1/people/{person_id}/account/suspend` — `app/routers/people_account.py:211` · `suspend_person_workspace_access` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **POST** `/api/v1/people/{person_id}/account/reactivate` — `app/routers/people_account.py:239` · `reactivate_person_workspace_access` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **POST** `/api/v1/people/{person_id}/account/remove-workspace-access` — `app/routers/people_account.py:257` · `remove_person_workspace_access` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **PATCH** `/api/v1/people/{person_id}/account/access-level` — `app/routers/people_account.py:288` · `patch_person_workspace_access_level` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **GET** `/api/v1/people` — `app/routers/people_directory.py:137` · `list_people` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: DESIGN-01
- [ ] **PATCH** `/api/v1/people/{person_id}/driver-profile` — `app/routers/people_directory.py:182` · `patch_person_driver_profile` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · **REMOVED** in commit `e8d83d3` (rename sheet row 4: route, handler and driver_profiles table retired; licence edits use PATCH /people/{person_id})
- [ ] **GET** `/api/v1/people/{person_id}/compensation-setup` — `app/routers/people_directory.py:258` · `get_person_compensation_setup` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **PATCH** `/api/v1/people/{person_id}/compensation-setup` — `app/routers/people_directory.py:273` · `patch_person_compensation_setup` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **GET** `/api/v1/people/{person_id}/driver-role-configuration` — `app/routers/people_directory.py:335` · `get_person_driver_role_configuration` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **PATCH** `/api/v1/people/{person_id}/driver-role-configuration` — `app/routers/people_directory.py:359` · `patch_person_driver_role_configuration` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **GET** `/api/v1/people/{person_id}/audit-log` — `app/routers/people_directory.py:428` · `list_person_maintenance_audit_log` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **GET** `/api/v1/people/{person_id}` — `app/routers/people_directory.py:489` · `get_person_detail` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: DESIGN-01
- [ ] **GET** `/api/v1/people/{person_id}/hire-packets` — `app/routers/people_directory.py:506` · `list_person_hire_packets` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **GET** `/api/v1/people/{person_id}/hire-packets/file` — `app/routers/people_directory.py:536` · `get_person_hire_packet_file` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **POST** `/api/v1/people/{person_id}/request-documents` — `app/routers/people_directory.py:560` · `_public_request_base_url` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-06
- [ ] **POST** `/api/v1/people/{person_id}/suspend` — `app/routers/people_directory.py:667` · `suspend_person` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **POST** `/api/v1/people/{person_id}/disable` — `app/routers/people_directory.py:705` · `disable_person` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **POST** `/api/v1/people/{person_id}/reactivate` — `app/routers/people_directory.py:738` · `reactivate_person` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **PATCH** `/api/v1/people/{person_id}` — `app/routers/people_directory.py:771` · `patch_person_core` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **GET** `/api/v1/fleet` — `app/routers/fleet.py:22` · `get_fleet` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · **REMOVED** in commit `70721a2` (route and source file deleted; entry kept for history)

### Router registrations 15–21

- [ ] **GET** `/api/v1/driver-phones` — `app/routers/driver_phones.py:21` · `list_driver_phones` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: SEC-09
- [ ] **POST** `/api/v1/driver-phones` — `app/routers/driver_phones.py:41` · `create_driver_phone` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **DELETE** `/api/v1/driver-phones/{phone_id}` — `app/routers/driver_phones.py:54` · `deactivate_driver_phone` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **POST** `/api/v1/driver-phones/{phone_id}/reactivate` — `app/routers/driver_phones.py:80` · `reactivate_driver_phone` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **GET** `/api/v1/people-documents/{person_id}` — `app/routers/people_documents.py:178` · `list_people_documents` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: SEC-01, BEH-01
- [ ] **POST** `/api/v1/people-documents/{person_id}` — `app/routers/people_documents.py:196` · `create_people_document_for_person` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **POST** `/api/v1/people-documents/{document_id}/deactivate` — `app/routers/people_documents.py:233` · `deactivate_people_document` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **POST** `/api/v1/people-documents/{document_id}/review` — `app/routers/people_documents.py:264` · `review_people_document` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **POST** `/api/v1/people-documents/{document_id}/files` — `app/routers/people_documents.py:346` · `upload_people_document_file` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **GET** `/api/v1/people-documents/{document_id}/files` — `app/routers/people_documents.py:408` · `list_people_document_files` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: SEC-01, SEC-04
- [ ] **GET** `/api/v1/people-documents/{document_id}/files/{file_id}/download` — `app/routers/people_documents.py:430` · `download_people_document_file` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: SEC-01
- [ ] **GET** `/api/v1/people-document-upload/session` — `app/routers/people_documents.py:470` · `get_people_document_upload_session` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-06
- [ ] **POST** `/api/v1/people-document-upload/upload` — `app/routers/people_documents.py:517` · `upload_people_document_via_token` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-06
- [ ] **POST** `/api/v1/admin/onboarding/invite-check` — `app/routers/application_onboarding_admin.py:169` · `invite_check` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **POST** `/api/v1/admin/onboarding/invite-link` — `app/routers/application_onboarding_admin.py:281` · `create_invite_link` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **POST** `/api/v1/admin/onboarding/applications/{application_id}/resend-link` — `app/routers/application_onboarding_admin.py:337` · `resend_invite_link` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **POST** `/api/v1/admin/onboarding/applications/{application_id}/reject-again` — `app/routers/application_onboarding_admin.py:407` · `reject_again` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **GET** `/api/v1/application-onboarding/applicant/application` — `app/routers/application_onboarding.py:1406` · `get_applicant_application` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **GET** `/api/v1/application-onboarding/applicant/application/events` — `app/routers/application_onboarding.py:1426` · `stream_applicant_application_events` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **PUT** `/api/v1/application-onboarding/applicant/application` — `app/routers/application_onboarding.py:1469` · `update_applicant_application` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **POST** `/api/v1/application-onboarding/applicant/application/intake` — `app/routers/application_onboarding.py:1516` · `save_applicant_intake` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **POST** `/api/v1/application-onboarding/applicant/application/reset` — `app/routers/application_onboarding.py:1589` · `reset_applicant_application` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **POST** `/api/v1/application-onboarding/applicant/application/dl-upload` — `app/routers/application_onboarding.py:1638` · `upload_applicant_dl` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **POST** `/api/v1/application-onboarding/applicant/application/dl-confirm` — `app/routers/application_onboarding.py:1667` · `confirm_applicant_dl` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **GET** `/api/v1/application-onboarding/applicant/dl-capture/{token}` — `app/routers/application_onboarding.py:1701` · `get_dl_capture_session` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **POST** `/api/v1/application-onboarding/applicant/dl-capture/{token}/upload` — `app/routers/application_onboarding.py:1729` · `upload_dl_capture_side` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **POST** `/api/v1/application-onboarding/applicant/dl-capture/{token}/confirm` — `app/routers/application_onboarding.py:1805` · `confirm_dl_capture_side` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **GET** `/api/v1/application-onboarding/applicant/dl-capture/{token}/file` — `app/routers/application_onboarding.py:1874` · `get_dl_capture_file` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **POST** `/api/v1/application-onboarding/applications/{application_id}/dl-capture-link` — `app/routers/application_onboarding.py:1949` · `issue_dl_capture_link` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **POST** `/api/v1/application-onboarding/applicant/application/dl-capture-link` — `app/routers/application_onboarding.py:1968` · `issue_applicant_dl_capture_link` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **POST** `/api/v1/application-onboarding/applicant/application/dl-capture-link/email` — `app/routers/application_onboarding.py:2011` · `email_applicant_dl_capture_link` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **GET** `/api/v1/application-onboarding/applicant/application/file` — `app/routers/application_onboarding.py:2055` · `get_applicant_application_file` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **POST** `/api/v1/application-onboarding/applicant/application/document-upload` — `app/routers/application_onboarding.py:2118` · `upload_applicant_document` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **GET** `/api/v1/application-onboarding/applications` — `app/routers/application_onboarding.py:2354` · `list_person_applications` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **POST** `/api/v1/application-onboarding/applications/{application_id}/mark-admin-review-engaged` — `app/routers/application_onboarding.py:2423` · `mark_admin_review_engaged` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **GET** `/api/v1/application-onboarding/applications/{application_id}` — `app/routers/application_onboarding.py:2451` · `get_person_application_admin` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **PATCH** `/api/v1/application-onboarding/applications/{application_id}/review-fields` — `app/routers/application_onboarding.py:2589` · `patch_person_application_review_fields` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **POST** `/api/v1/application-onboarding/applications/{application_id}/request-documents` — `app/routers/application_onboarding.py:2636` · `request_person_application_documents` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **POST** `/api/v1/application-onboarding/applications/{application_id}/documents/accept` — `app/routers/application_onboarding.py:2718` · `set_person_application_document_acceptance` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **POST** `/api/v1/application-onboarding/applications/{application_id}/document-upload` — `app/routers/application_onboarding.py:2759` · `admin_upload_person_application_document` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **GET** `/api/v1/application-onboarding/applications/{application_id}/file` — `app/routers/application_onboarding.py:2798` · `get_admin_application_file` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **POST** `/api/v1/application-onboarding/applications/{application_id}/materialize-person-for-combined-setup` — `app/routers/application_onboarding.py:2827` · `materialize_person_for_combined_setup` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **GET** `/api/v1/application-onboarding/applications/{application_id}/combined-approve-readiness` — `app/routers/application_onboarding.py:2878` · `get_combined_approve_readiness` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **POST** `/api/v1/application-onboarding/applications/{application_id}/approve` — `app/routers/application_onboarding.py:2919` · `approve_person_application` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **POST** `/api/v1/application-onboarding/applications/{application_id}/reject` — `app/routers/application_onboarding.py:3058` · `reject_person_application` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **GET** `/api/v1/application-onboarding/applications/{application_id}/compensation-setup` — `app/routers/application_onboarding.py:3102` · `get_application_compensation_setup` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **PUT** `/api/v1/application-onboarding/applications/{application_id}/compensation-setup` — `app/routers/application_onboarding.py:3139` · `put_application_compensation_setup` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **POST** `/api/v1/application-onboarding/applications/{application_id}/complete-onboarding` — `app/routers/application_onboarding.py:3201` · `complete_person_application_onboarding` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **POST** `/api/v1/onboarding/driver-license/ocr` — `app/routers/onboarding.py:35` · `driver_license_ocr` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · **REMOVED** in commit `3e792f8` (route and source file deleted; entry kept for history)
- [ ] **POST** `/api/v1/onboarding/driver-license/confirm` — `app/routers/onboarding.py:45` · `driver_license_confirm` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · **REMOVED** in commit `3e792f8` (route and source file deleted; entry kept for history)
- [ ] **GET** `/api/v1/meta/roles` — `app/routers/meta.py:17` · `list_roles` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**

### Router registrations 22–28

- [ ] **POST** `/api/v1/payroll/pay-periods` — `app/routers/payroll.py:63` · `create_pay_period` · **DEFERRED — Payroll not started**
- [ ] **GET** `/api/v1/payroll/pay-periods` — `app/routers/payroll.py:91` · `list_pay_periods` · **DEFERRED — Payroll not started**
- [ ] **GET** `/api/v1/payroll/pay-periods/{pay_period_id}` — `app/routers/payroll.py:118` · `get_pay_period` · **DEFERRED — Payroll not started**
- [ ] **PATCH** `/api/v1/payroll/pay-periods/{pay_period_id}` — `app/routers/payroll.py:127` · `update_pay_period` · **DEFERRED — Payroll not started**
- [ ] **POST** `/api/v1/payroll/pay-periods/{pay_period_id}/open` — `app/routers/payroll.py:157` · `open_pay_period` · **DEFERRED — Payroll not started**
- [ ] **POST** `/api/v1/payroll/pay-periods/{pay_period_id}/close` — `app/routers/payroll.py:178` · `close_pay_period` · **DEFERRED — Payroll not started**
- [ ] **POST** `/api/v1/payroll/pay-profiles` — `app/routers/payroll.py:240` · `create_pay_profile` · **DEFERRED — Payroll not started**
- [ ] **GET** `/api/v1/payroll/pay-profiles` — `app/routers/payroll.py:280` · `list_pay_profiles` · **DEFERRED — Payroll not started**
- [ ] **GET** `/api/v1/payroll/pay-profiles/{profile_id}` — `app/routers/payroll.py:304` · `get_pay_profile` · **DEFERRED — Payroll not started**
- [ ] **PATCH** `/api/v1/payroll/pay-profiles/{profile_id}` — `app/routers/payroll.py:313` · `update_pay_profile` · **DEFERRED — Payroll not started**
- [ ] **POST** `/api/v1/payroll/pay-profiles/{profile_id}/deactivate` — `app/routers/payroll.py:347` · `deactivate_pay_profile` · **DEFERRED — Payroll not started**
- [ ] **POST** `/api/v1/payroll/pay-entries` — `app/routers/payroll.py:399` · `create_pay_entry` · **DEFERRED — Payroll not started**
- [ ] **GET** `/api/v1/payroll/pay-entries` — `app/routers/payroll.py:469` · `list_pay_entries` · **DEFERRED — Payroll not started**
- [ ] **PATCH** `/api/v1/payroll/pay-entries/{entry_id}` — `app/routers/payroll.py:489` · `update_pay_entry` · **DEFERRED — Payroll not started**
- [ ] **POST** `/api/v1/payroll/pay-entries/{entry_id}/void` — `app/routers/payroll.py:520` · `void_pay_entry` · **DEFERRED — Payroll not started**
- [ ] **GET** `/api/v1/payroll/pay-periods/{pay_period_id}/summary` — `app/routers/payroll.py:542` · `summarize_pay_period` · **DEFERRED — Payroll not started**
- [ ] **GET** `/api/v1/payroll/pay-runs` — `app/routers/pay_runs.py:129` · `list_pay_runs` · **DEFERRED — Payroll not started**
- [ ] **POST** `/api/v1/payroll/pay-runs` — `app/routers/pay_runs.py:154` · `create_pay_run` · **DEFERRED — Payroll not started**
- [ ] **POST** `/api/v1/payroll/pay-runs/{run_id}/generate` — `app/routers/pay_runs.py:201` · `generate_pay_run` · **DEFERRED — Payroll not started**
- [ ] **POST** `/api/v1/payroll/pay-runs/{run_id}/finalize` — `app/routers/pay_runs.py:345` · `finalize_pay_run` · **DEFERRED — Payroll not started**
- [ ] **GET** `/api/v1/payroll/pay-runs/{run_id}` — `app/routers/pay_runs.py:393` · `get_pay_run` · **DEFERRED — Payroll not started**
- [ ] **GET** `/api/v1/payroll/pay-runs/{run_id}/payees` — `app/routers/pay_runs.py:413` · `list_pay_run_payees` · **DEFERRED — Payroll not started**
- [ ] **GET** `/api/v1/payroll/pay-runs/{run_id}/items` — `app/routers/pay_runs.py:461` · `list_pay_run_items` · **DEFERRED — Payroll not started**
- [ ] **GET** `/api/v1/payroll/loads/{load_id}/settlement` — `app/routers/pay_runs.py:499` · `get_load_settlement` · **DEFERRED — Payroll not started**
- [ ] **GET** `/api/v1/payroll/documents` — `app/routers/pay_runs.py:572` · `list_pay_documents` · **DEFERRED — Payroll not started**
- [ ] **GET** `/api/v1/payroll/documents/{document_id}/download` — `app/routers/pay_runs.py:598` · `download_pay_document` · **DEFERRED — Payroll not started**
- [ ] **GET** `/api/v1/me` — `app/routers/me.py:50` · `get_me` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **GET** `/api/v1/me/owner-address` — `app/routers/me.py:96` · `get_me_owner_address` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **PATCH** `/api/v1/me/preferences` — `app/routers/me.py:121` · `patch_me_preferences` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **POST** `/api/v1/auth/refresh` — `app/routers/auth.py:98` · `refresh` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **POST** `/api/v1/auth/logout` — `app/routers/auth.py:171` · `logout` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **GET** `/api/v1/auth/me` — `app/routers/auth.py:186` · `auth_me` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **POST** `/api/v1/auth/forgot-password` — `app/routers/auth.py:273` · `forgot_password` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **POST** `/api/v1/auth/reset-password` — `app/routers/auth.py:341` · `reset_password` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **POST** `/api/v1/auth/accept-invite` — `app/routers/auth.py:393` · `accept_invite` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **POST** `/api/v1/auth/login` — `app/routers/auth.py:469` · `login` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **POST** `/api/v1/auth/login-step-up/issue` — `app/routers/auth.py:608` · `login_step_up_issue` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **POST** `/api/v1/auth/login-step-up/verify` — `app/routers/auth.py:640` · `login_step_up_verify` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **POST** `/api/v1/auth/workspaces` — `app/routers/auth.py:670` · `create_workspace` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **POST** `/api/v1/brokers` — `app/routers/brokers.py:36` · `create_broker` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-01
- [ ] **GET** `/api/v1/brokers` — `app/routers/brokers.py:47` · `list_brokers` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-01
- [ ] **GET** `/api/v1/brokers/resolve-identity` — `app/routers/brokers.py:71` · `resolve_broker_identity` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-01
- [ ] **POST** `/api/v1/brokers/{broker_id}/archive` — `app/routers/brokers.py:92` · `archive_broker` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-01
- [ ] **POST** `/api/v1/brokers/{broker_id}/unarchive` — `app/routers/brokers.py:103` · `unarchive_broker` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-01
- [ ] **GET** `/api/v1/brokers/{broker_id}/workspace` — `app/routers/brokers.py:114` · `get_broker_workspace` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-01
- [ ] **GET** `/api/v1/brokers/{broker_id}` — `app/routers/brokers.py:130` · `get_broker` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-01
- [ ] **PATCH** `/api/v1/brokers/{broker_id}` — `app/routers/brokers.py:143` · `update_broker` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-01
- [ ] **DELETE** `/api/v1/brokers/{broker_id}` — `app/routers/brokers.py:155` · `delete_broker` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-01
- [ ] **GET** `/api/v1/brokers/{broker_id}/contacts` — `app/routers/brokers.py:169` · `list_contacts` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-01
- [ ] **POST** `/api/v1/brokers/{broker_id}/contacts` — `app/routers/brokers.py:186` · `create_contact` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-01
- [ ] **GET** `/api/v1/brokers/{broker_id}/contacts/{contact_id}` — `app/routers/brokers.py:202` · `get_contact` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-01
- [ ] **PATCH** `/api/v1/brokers/{broker_id}/contacts/{contact_id}` — `app/routers/brokers.py:216` · `update_contact` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-01
- [ ] **POST** `/api/v1/brokers/{broker_id}/contacts/{contact_id}/archive` — `app/routers/brokers.py:229` · `archive_contact` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-01
- [ ] **POST** `/api/v1/brokers/{broker_id}/contacts/{contact_id}/unarchive` — `app/routers/brokers.py:241` · `unarchive_contact` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-01
- [ ] **GET** `/api/v1/brokers/{broker_id}/domains` — `app/routers/brokers.py:256` · `list_domains` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-01
- [ ] **POST** `/api/v1/brokers/{broker_id}/domains` — `app/routers/brokers.py:273` · `create_domain` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-01
- [ ] **GET** `/api/v1/brokers/{broker_id}/domains/{domain_id}` — `app/routers/brokers.py:289` · `get_domain` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-01
- [ ] **PATCH** `/api/v1/brokers/{broker_id}/domains/{domain_id}` — `app/routers/brokers.py:303` · `update_domain` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-01
- [ ] **POST** `/api/v1/brokers/{broker_id}/domains/{domain_id}/archive` — `app/routers/brokers.py:316` · `archive_domain` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-01
- [ ] **POST** `/api/v1/brokers/{broker_id}/domains/{domain_id}/unarchive` — `app/routers/brokers.py:328` · `unarchive_domain` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-01
- [ ] **GET** `/api/v1/brokers/{broker_id}/aliases` — `app/routers/brokers.py:343` · `list_aliases` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-01
- [ ] **POST** `/api/v1/brokers/{broker_id}/aliases` — `app/routers/brokers.py:360` · `create_alias` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-01
- [ ] **GET** `/api/v1/brokers/{broker_id}/aliases/{alias_id}` — `app/routers/brokers.py:376` · `get_alias` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-01
- [ ] **PATCH** `/api/v1/brokers/{broker_id}/aliases/{alias_id}` — `app/routers/brokers.py:390` · `update_alias` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-01
- [ ] **POST** `/api/v1/brokers/{broker_id}/aliases/{alias_id}/archive` — `app/routers/brokers.py:403` · `archive_alias` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-01
- [ ] **POST** `/api/v1/brokers/{broker_id}/aliases/{alias_id}/unarchive` — `app/routers/brokers.py:415` · `unarchive_alias` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-01
- [ ] **GET** `/api/v1/brokers/{broker_id}/known-senders` — `app/routers/brokers.py:430` · `list_known_senders` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-01
- [ ] **POST** `/api/v1/brokers/{broker_id}/known-senders` — `app/routers/brokers.py:447` · `create_known_sender` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-01
- [ ] **GET** `/api/v1/brokers/{broker_id}/known-senders/{known_sender_id}` — `app/routers/brokers.py:463` · `get_known_sender` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-01
- [ ] **PATCH** `/api/v1/brokers/{broker_id}/known-senders/{known_sender_id}` — `app/routers/brokers.py:477` · `update_known_sender` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-01
- [ ] **POST** `/api/v1/brokers/{broker_id}/known-senders/{known_sender_id}/archive` — `app/routers/brokers.py:490` · `archive_known_sender` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-01
- [ ] **POST** `/api/v1/brokers/{broker_id}/known-senders/{known_sender_id}/unarchive` — `app/routers/brokers.py:502` · `unarchive_known_sender` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-01
- [ ] **GET** `/api/v1/customs-brokers/search` — `app/routers/customs_brokers.py:22` · `search_customs_brokers` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-01
- [ ] **POST** `/api/v1/customs-brokers` — `app/routers/customs_brokers.py:36` · `create_customs_broker` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-01
- [ ] **GET** `/api/v1/customs-brokers` — `app/routers/customs_brokers.py:46` · `list_customs_brokers` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-01
- [ ] **GET** `/api/v1/customs-brokers/{broker_id}` — `app/routers/customs_brokers.py:62` · `get_customs_broker` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-01
- [ ] **PATCH** `/api/v1/customs-brokers/{broker_id}` — `app/routers/customs_brokers.py:75` · `update_customs_broker` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-01
- [ ] **DELETE** `/api/v1/customs-brokers/{broker_id}` — `app/routers/customs_brokers.py:86` · `delete_customs_broker` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-01
- [ ] **GET** `/api/v1/customs-brokers/{broker_id}/contacts` — `app/routers/customs_brokers.py:97` · `list_customs_broker_contacts` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-01
- [ ] **POST** `/api/v1/customs-brokers/{broker_id}/contacts` — `app/routers/customs_brokers.py:109` · `create_customs_broker_contact` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-01
- [ ] **GET** `/api/v1/customs-brokers/{broker_id}/contacts/{contact_id}` — `app/routers/customs_brokers.py:125` · `get_customs_broker_contact` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-01
- [ ] **PATCH** `/api/v1/customs-brokers/{broker_id}/contacts/{contact_id}` — `app/routers/customs_brokers.py:139` · `update_customs_broker_contact` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-01
- [ ] **DELETE** `/api/v1/customs-brokers/{broker_id}/contacts/{contact_id}` — `app/routers/customs_brokers.py:151` · `delete_customs_broker_contact` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-01
- [ ] **POST** `/api/v1/loads` — `app/routers/loads.py:75` · `create_load` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **GET** `/api/v1/loads` — `app/routers/loads.py:96` · `list_loads` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: PERM-01
- [ ] **POST** `/api/v1/loads/parse-document` — `app/routers/loads.py:140` · `parse_load_workspace_document` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: PERM-04
- [ ] **POST** `/api/v1/loads/{load_id}/rate-confirmation-revised-attachment` — `app/routers/loads.py:201` · `attach_revised_rate_confirmation` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: PERM-03
- [ ] **POST** `/api/v1/loads/{load_id}/rate-confirmation-reparse` — `app/routers/loads.py:233` · `reparse_load_rate_confirmation` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: PERM-03
- [ ] **POST** `/api/v1/loads/{load_id}/rate-confirmation-reparse/save` — `app/routers/loads.py:272` · `save_load_reparse` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: PERM-03
- [ ] **GET** `/api/v1/loads/{load_id}` — `app/routers/loads.py:322` · `get_load_detail` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: PERM-01
- [ ] **PATCH** `/api/v1/loads/{load_id}` — `app/routers/loads.py:346` · `update_load` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: PERM-03
- [ ] **POST** `/api/v1/loads/{load_id}/confirm-document-snapshot` — `app/routers/loads.py:369` · `confirm_document_snapshot` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: PERM-04
- [ ] **POST** `/api/v1/loads/{load_id}/mark-ready` — `app/routers/loads.py:393` · `mark_load_ready` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: PERM-05
- [ ] **POST** `/api/v1/loads/{load_id}/cancel` — `app/routers/loads.py:427` · `cancel_load` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: PERM-05
- [ ] **GET** `/api/v1/loads/{load_id}/custody` — `app/routers/loads.py:452` · `get_load_custody` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: PERM-07
- [ ] **GET** `/api/v1/loads/{load_id}/custody-events` — `app/routers/loads.py:463` · `list_load_custody_events` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: PERM-07
- [ ] **POST** `/api/v1/loads/{load_id}/custody-events/{event_id}/correct` — `app/routers/loads.py:478` · `correct_load_custody_event` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: PERM-07
- [ ] **POST** `/api/v1/loads/{load_id}/pod` — `app/routers/loads.py:504` · `upload_load_pod` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: PERM-06
- [ ] **GET** `/api/v1/loads/{load_id}/pod` — `app/routers/loads.py:535` · `list_load_pod` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: PERM-06
- [ ] **GET** `/api/v1/loads/{load_id}/pod/{pod_id}/file` — `app/routers/loads.py:546` · `download_load_pod_file` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: PERM-06
- [ ] **GET** `/api/v1/loads/{load_id}/rate-confirmation-pdf` — `app/routers/loads.py:566` · `download_load_rate_confirmation_pdf` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: PERM-02, PERM-03
- [ ] **GET** `/api/v1/loads/{load_id}/notes` — `app/routers/loads.py:598` · `list_load_notes` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: PERM-07
- [ ] **POST** `/api/v1/loads/{load_id}/notes` — `app/routers/loads.py:609` · `add_load_note` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: PERM-07
- [ ] **DELETE** `/api/v1/loads/{load_id}` — `app/routers/loads.py:633` · `delete_load` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: DEFER-01

### Router registrations 29–35

- [ ] **POST** `/api/v1/load-workspace-drafts` — `app/routers/load_workspace_drafts.py:47` · `create_load_workspace_draft` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-05
- [ ] **GET** `/api/v1/load-workspace-drafts` — `app/routers/load_workspace_drafts.py:63` · `list_load_workspace_drafts` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-05
- [ ] **GET** `/api/v1/load-workspace-drafts/{draft_id}` — `app/routers/load_workspace_drafts.py:83` · `get_load_workspace_draft` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-05
- [ ] **POST** `/api/v1/load-workspace-drafts/{draft_id}/discard` — `app/routers/load_workspace_drafts.py:96` · `discard_load_workspace_draft` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-05
- [ ] **PATCH** `/api/v1/load-workspace-drafts/{draft_id}` — `app/routers/load_workspace_drafts.py:116` · `update_load_workspace_draft` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-05
- [ ] **POST** `/api/v1/load-workspace-drafts/{draft_id}/parse-document` — `app/routers/load_workspace_drafts.py:134` · `parse_workspace_draft_document` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-05
- [ ] **GET** `/api/v1/load-workspace-drafts/{draft_id}/rate-confirmation-pdf` — `app/routers/load_workspace_drafts.py:168` · `download_workspace_draft_rate_confirmation_pdf` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-05
- [ ] **POST** `/api/v1/load-workspace-drafts/{draft_id}/promote` — `app/routers/load_workspace_drafts.py:187` · `promote_load_workspace_draft` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-05
- [ ] **GET** `/api/v1/terminals` — `app/routers/terminals.py:22` · `list_terminals` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-02
- [ ] **POST** `/api/v1/terminals` — `app/routers/terminals.py:32` · `create_terminal` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-02
- [ ] **GET** `/api/v1/terminals/{terminal_id}` — `app/routers/terminals.py:44` · `get_terminal` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-02
- [ ] **PUT** `/api/v1/terminals/{terminal_id}` — `app/routers/terminals.py:54` · `update_terminal` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-02
- [ ] **PATCH** `/api/v1/terminals/{terminal_id}` — `app/routers/terminals.py:67` · `patch_terminal` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-02
- [ ] **POST** `/api/v1/trips` — `app/routers/trips.py:39` · `create_planned_trip` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: PERM-12, WIRE-01
- [ ] **POST** `/api/v1/trips/{trip_id}/cancel` — `app/routers/trips.py:71` · `cancel_trip` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: PERM-08, AUDIT-01
- [ ] **POST** `/api/v1/trips/{trip_id}/complete` — `app/routers/trips.py:83` · `complete_trip` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: PERM-09
- [ ] **POST** `/api/v1/trips/{trip_id}/loads` — `app/routers/trips.py:107` · `add_load_to_trip` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: PERM-11
- [ ] **POST** `/api/v1/trips/{trip_id}/loads/{load_id}/remove` — `app/routers/trips.py:122` · `remove_load_from_trip` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: PERM-11
- [ ] **POST** `/api/v1/trips/{trip_id}/loads/{load_id}/activate` — `app/routers/trips.py:135` · `activate_trip_load` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: PERM-11
- [ ] **POST** `/api/v1/trips/{trip_id}/loads/{load_id}/complete` — `app/routers/trips.py:149` · `complete_trip_load` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: PERM-11
- [ ] **POST** `/api/v1/trips/{trip_id}/loads/{load_id}/accept-custody` — `app/routers/trips.py:163` · `accept_load_custody` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: PERM-11
- [ ] **POST** `/api/v1/trips/{trip_id}/loads/{load_id}/yard-handoff` — `app/routers/trips.py:188` · `yard_handoff_load_custody` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: PERM-11
- [ ] **POST** `/api/v1/trips/{trip_id}/loads/{load_id}/final-delivery` — `app/routers/trips.py:213` · `final_delivery_load_custody` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: PERM-11
- [ ] **POST** `/api/v1/trips/{trip_id}/loads/{load_id}/take-custody` — `app/routers/trips.py:238` · `take_load_custody` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: PERM-11
- [ ] **POST** `/api/v1/trips/{trip_id}/loads/{load_id}/stops/{stop_id}/arrival` — `app/routers/trips.py:269` · `record_stop_arrival` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: PERM-11
- [ ] **POST** `/api/v1/trips/{trip_id}/loads/{load_id}/stops/{stop_id}/departure` — `app/routers/trips.py:301` · `record_stop_departure` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: PERM-11
- [ ] **POST** `/api/v1/trips/{trip_id}/loads/{load_id}/stops/{stop_id}/unloading-started` — `app/routers/trips.py:333` · `record_unloading_started` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: PERM-11
- [ ] **POST** `/api/v1/trips/{trip_id}/loads/{load_id}/stops/{stop_id}/unloading-completed` — `app/routers/trips.py:365` · `record_unloading_completed` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: PERM-11
- [ ] **GET** `/api/v1/trips` — `app/routers/trips.py:397` · `list_trips` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: PERM-12, WIRE-01
- [ ] **GET** `/api/v1/trips/{trip_id}` — `app/routers/trips.py:418` · `get_trip` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: PERM-13
- [ ] **PUT** `/api/v1/trips/{trip_id}/assignment` — `app/routers/trips.py:431` · `put_trip_assignment` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: PERM-12, WIRE-01
- [ ] **PUT** `/api/v1/trips/{trip_id}/schedule` — `app/routers/trips.py:457` · `put_trip_schedule` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: PERM-12, WIRE-01
- [ ] **PUT** `/api/v1/trips/{trip_id}/movement-plan` — `app/routers/trips.py:471` · `put_trip_movement_plan` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: PERM-12, WIRE-01
- [ ] **POST** `/api/v1/trips/{trip_id}/execution-signal` — `app/routers/trips.py:497` · `post_trip_execution_signal` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: PERM-10
- [ ] **POST** `/api/v1/future-movement-plans` — `app/routers/future_movement_plans.py:25` · `create_plan` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-01
- [ ] **GET** `/api/v1/future-movement-plans` — `app/routers/future_movement_plans.py:42` · `list_plans` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-01
- [ ] **GET** `/api/v1/future-movement-plans/terminal-pool-loads` — `app/routers/future_movement_plans.py:56` · `terminal_pool_loads` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-01
- [ ] **GET** `/api/v1/future-movement-plans/{plan_id}` — `app/routers/future_movement_plans.py:68` · `get_plan` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-01
- [ ] **PUT** `/api/v1/future-movement-plans/{plan_id}` — `app/routers/future_movement_plans.py:78` · `update_plan` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-01
- [ ] **POST** `/api/v1/future-movement-plans/{plan_id}/cancel` — `app/routers/future_movement_plans.py:91` · `cancel_plan` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-01
- [ ] **POST** `/api/v1/future-movement-plans/{plan_id}/convert` — `app/routers/future_movement_plans.py:106` · `convert_plan` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-01
- [ ] **POST** `/api/v1/future-movement-plans/loads/{load_id}/yard-drop-instruction` — `app/routers/future_movement_plans.py:128` · `yard_drop_instruction` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-01
- [ ] **POST** `/api/v1/load-lab/openai-smoke` — `app/routers/load_lab.py:31` · `openai_smoke` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-05
- [ ] **POST** `/api/v1/load-lab/runs/upload` — `app/routers/load_lab.py:64` · `upload_run` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-05
- [ ] **GET** `/api/v1/load-lab/runs` — `app/routers/load_lab.py:91` · `list_runs` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-05
- [ ] **DELETE** `/api/v1/load-lab/runs` — `app/routers/load_lab.py:102` · `clear_runs` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-05
- [ ] **GET** `/api/v1/load-lab/runs/{run_id}` — `app/routers/load_lab.py:115` · `get_run` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-05
- [ ] **POST** `/api/v1/load-lab/runs/{run_id}/semantic-extract` — `app/routers/load_lab.py:128` · `semantic_extract` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-05
- [ ] **GET** `/api/v1/load-lab/runs/{run_id}/field-learning-events` — `app/routers/load_lab.py:161` · `list_field_learning_events` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-05
- [ ] **POST** `/api/v1/load-lab/runs/{run_id}/field-learning-events` — `app/routers/load_lab.py:198` · `create_field_learning_event` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-05
- [ ] **POST** `/api/v1/load-lab/runs/{run_id}/lab-review` — `app/routers/load_lab.py:239` · `recompute_lab_review` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-05
- [ ] **GET** `/api/v1/audit-events/by-entity` — `app/routers/audit_events.py:29` · `list_audit_events_by_entity` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-01
- [ ] **GET** `/api/v1/dispatch/board` — `app/routers/dispatch.py:18` · `get_dispatch_board` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: PERM-13

### Router registrations 36–42

- [ ] **GET** `/api/v1/trucks/{truck_id}/equipment-state` — `app/routers/trucks.py:97` · `read_current_equipment` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-02
- [ ] **POST** `/api/v1/trucks/{truck_id}/equipment-state` — `app/routers/trucks.py:116` · `change_physical_equipment` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-02
- [ ] **POST** `/api/v1/trucks/{truck_id}/confirm-current` — `app/routers/trucks.py:152` · `confirm_current_equipment_pair` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-02
- [ ] **GET** `/api/v1/trucks/owner-candidates` — `app/routers/trucks.py:224` · `owner_candidates` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-02
- [ ] **GET** `/api/v1/trucks/asset-type-suggestions` — `app/routers/trucks.py:235` · `asset_type_suggestions` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-02
- [ ] **GET** `/api/v1/trucks/vin-lookup/{vin}` — `app/routers/trucks.py:245` · `vin_lookup` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-02
- [ ] **POST** `/api/v1/trucks/registration-read` — `app/routers/trucks.py:261` · `registration_read` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-02
- [ ] **GET** `/api/v1/trucks/{truck_id}/registration-document` — `app/routers/trucks.py:271` · `registration_document_info` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-02
- [ ] **GET** `/api/v1/trucks/{truck_id}/registration-document/file` — `app/routers/trucks.py:286` · `registration_document_file` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-02
- [ ] **POST** `/api/v1/trucks/{truck_id}/registration-document` — `app/routers/trucks.py:307` · `registration_document` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-02
- [ ] **POST** `/api/v1/trucks` — `app/routers/trucks.py:322` · `create_truck` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-02
- [ ] **GET** `/api/v1/trucks` — `app/routers/trucks.py:332` · `list_trucks` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-02
- [ ] **GET** `/api/v1/trucks/{truck_id}/assignment-hints` — `app/routers/trucks.py:362` · `get_truck_assignment_hints` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-02
- [ ] **GET** `/api/v1/trucks/{truck_id}/suggested-trailer` — `app/routers/trucks.py:377` · `get_truck_suggested_trailer` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-02
- [ ] **GET** `/api/v1/trucks/{truck_id}` — `app/routers/trucks.py:394` · `get_truck` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-02
- [ ] **PATCH** `/api/v1/trucks/{truck_id}` — `app/routers/trucks.py:407` · `update_truck` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-02
- [ ] **POST** `/api/v1/trailers/registration-read` — `app/routers/trailers.py:20` · `registration_read` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-02
- [ ] **GET** `/api/v1/trailers/{trailer_id}/registration-document` — `app/routers/trailers.py:30` · `registration_document_info` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-02
- [ ] **GET** `/api/v1/trailers/{trailer_id}/registration-document/file` — `app/routers/trailers.py:45` · `registration_document_file` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-02
- [ ] **POST** `/api/v1/trailers/{trailer_id}/registration-document` — `app/routers/trailers.py:66` · `registration_document` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-02
- [ ] **POST** `/api/v1/trailers` — `app/routers/trailers.py:81` · `create_trailer` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-02
- [ ] **GET** `/api/v1/trailers` — `app/routers/trailers.py:91` · `list_trailers` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-02
- [ ] **GET** `/api/v1/trailers/{trailer_id}` — `app/routers/trailers.py:121` · `get_trailer` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-02
- [ ] **PATCH** `/api/v1/trailers/{trailer_id}` — `app/routers/trailers.py:134` · `update_trailer` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-02
- [ ] **GET** `/api/v1/dashboard/summary` — `app/routers/dashboard.py:42` · `dashboard_summary` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **POST** `/api/v1/tools/send-test-email` — `app/routers/dev_tools.py:29` · `send_test_email_endpoint` · **DEV-ONLY** · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-07
- [ ] **POST** `/api/v1/tools/unlock` — `app/routers/dev_tools.py:37` · `unlock` · **DEV-ONLY** · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-07
- [ ] **GET** `/api/v1/tools/ping` — `app/routers/dev_tools.py:55` · `ping` · **DEV-ONLY** · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-07
- [ ] **GET** `/api/v1/tools/db/describe` — `app/routers/dev_tools_db.py:23` · `describe_table` · **DEV-ONLY** · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-07
- [ ] **GET** `/api/v1/tools/db/count` — `app/routers/dev_tools_db.py:58` · `count_table` · **DEV-ONLY** · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-07
- [ ] **GET** `/api/v1/tools/db/tables` — `app/routers/dev_tools_db.py:73` · `list_tables` · **DEV-ONLY** · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-07
- [ ] **GET** `/api/v1/tools/db/sample` — `app/routers/dev_tools_db.py:104` · `sample_table` · **DEV-ONLY** · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-07
- [ ] **GET** `/api/v1/admin/company-profile` — `app/routers/tenant_admin.py:97` · `get_company_profile` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **PATCH** `/api/v1/admin/person-setup-ui-mode` — `app/routers/tenant_admin.py:159` · `patch_person_setup_ui_mode` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **PATCH** `/api/v1/admin/doc-request-link-expiry` — `app/routers/tenant_admin.py:190` · `patch_doc_request_link_expiry` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **GET** `/api/v1/admin/broker-intake-settings` — `app/routers/tenant_admin.py:218` · `get_broker_intake_settings` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **PATCH** `/api/v1/admin/broker-intake-settings` — `app/routers/tenant_admin.py:232` · `patch_broker_intake_settings` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **GET** `/api/v1/admin/rbac/matrix` — `app/routers/rbac_admin.py:57` · `get_matrix` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **POST** `/api/v1/admin/rbac/seed` — `app/routers/rbac_admin.py:65` · `post_seed` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **POST** `/api/v1/admin/rbac/backfill` — `app/routers/rbac_admin.py:82` · `post_backfill` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **GET** `/api/v1/admin/rbac/audit` — `app/routers/rbac_admin.py:112` · `get_rbac_audit` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **POST** `/api/v1/admin/rbac/policies` — `app/routers/rbac_admin.py:122` · `create_policy` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **PUT** `/api/v1/admin/rbac/policies/{policy_id}` — `app/routers/rbac_admin.py:143` · `update_policy` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **DELETE** `/api/v1/admin/rbac/policies/{policy_id}` — `app/routers/rbac_admin.py:167` · `delete_policy` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **GET** `/api/v1/admin/rbac/members` — `app/routers/rbac_admin.py:186` · `list_members` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **PUT** `/api/v1/admin/rbac/members/{member_source}/{member_id}/policies` — `app/routers/rbac_admin.py:198` · `set_member_policies_route` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **PUT** `/api/v1/admin/rbac/members/{member_source}/{member_id}/limits` — `app/routers/rbac_admin.py:226` · `set_member_limits_route` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **GET** `/api/v1/admin/rbac/members/{member_source}/{member_id}/person` — `app/routers/rbac_admin.py:254` · `get_member_person` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **GET** `/api/v1/admin/rbac/members/{member_source}/{member_id}/effective` — `app/routers/rbac_admin.py:276` · `get_member_effective` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04

### Router registrations 43–49

- [ ] **GET** `/api/v1/admin/dispatch-numbering` — `app/routers/dispatch_numbering_admin.py:33` · `get_dispatch_numbering` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **PUT** `/api/v1/admin/dispatch-numbering` — `app/routers/dispatch_numbering_admin.py:51` · `put_dispatch_numbering` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **GET** `/api/v1/admin/email-config/gmail/authorize` — `app/routers/admin_email_config.py:384` · `gmail_authorize` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **GET** `/api/v1/admin/email-config/gmail/ingestion-health` — `app/routers/admin_email_config.py:407` · `gmail_ingestion_health` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **GET** `/api/v1/admin/email-config/gmail/callback` — `app/routers/admin_email_config.py:485` · `gmail_callback` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **GET** `/api/v1/admin/email-config/microsoft/oauth-status` — `app/routers/admin_email_config.py:683` · `microsoft_oauth_status` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **GET** `/api/v1/admin/email-config/microsoft/authorize` — `app/routers/admin_email_config.py:695` · `microsoft_authorize` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **GET** `/api/v1/admin/email-config/microsoft/callback` — `app/routers/admin_email_config.py:717` · `microsoft_callback` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **POST** `/api/v1/admin/email-config/microsoft/renew-subscription` — `app/routers/admin_email_config.py:820` · `microsoft_renew_subscription_route` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **POST** `/api/v1/admin/email-config/microsoft/sync-now` — `app/routers/admin_email_config.py:851` · `microsoft_sync_now` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **POST** `/api/v1/admin/email-config/primary/disconnect` — `app/routers/admin_email_config.py:877` · `disconnect_primary_email_config` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **GET** `/api/v1/admin/email-config/primary` — `app/routers/admin_email_config.py:940` · `get_primary_email_config` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **PUT** `/api/v1/admin/email-config/primary` — `app/routers/admin_email_config.py:974` · `upsert_primary_email_config` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **POST** `/api/v1/admin/email-config/primary/test` — `app/routers/admin_email_config.py:1183` · `test_primary_email_config` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **POST** `/api/v1/admin/email-config/primary/test-inbound` — `app/routers/admin_email_config.py:1334` · `test_primary_inbound_only` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **POST** `/api/v1/admin/email-config/primary/test-outbound` — `app/routers/admin_email_config.py:1420` · `test_primary_outbound_only` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **POST** `/api/v1/admin/email-config/other/sync-now` — `app/routers/admin_email_config.py:1501` · `other_imap_sync_now` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **POST** `/api/v1/admin/email-config/gmail/register-watch` — `app/routers/admin_email_config.py:1540` · `gmail_register_watch` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **POST** `/api/v1/admin/email-config/gmail/renew-watch` — `app/routers/admin_email_config.py:1585` · `gmail_renew_watch` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **POST** `/api/v1/admin/email-config/gmail/sync-now` — `app/routers/admin_email_config.py:1646` · `gmail_sync_now` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **GET** `/api/v1/fuel/providers` — `app/routers/fuel.py:99` · `list_fuel_providers` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **GET** `/api/v1/fuel/providers/{provider_code}` — `app/routers/fuel.py:107` · `get_fuel_provider` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **GET** `/api/v1/fuel/provider-connections` — `app/routers/fuel.py:119` · `list_fuel_provider_connections` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **POST** `/api/v1/fuel/provider-connections` — `app/routers/fuel.py:130` · `create_fuel_provider_connection` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **GET** `/api/v1/fuel/provider-connections/{connection_id}` — `app/routers/fuel.py:148` · `get_fuel_provider_connection` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **PUT** `/api/v1/fuel/provider-connections/{connection_id}` — `app/routers/fuel.py:162` · `update_fuel_provider_connection` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **POST** `/api/v1/fuel/provider-connections/{connection_id}/test` — `app/routers/fuel.py:180` · `test_fuel_provider_connection` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **POST** `/api/v1/fuel/provider-connections/{connection_id}/sync` — `app/routers/fuel.py:196` · `sync_fuel_provider_connection` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **GET** `/api/v1/fuel/dashboard/stats` — `app/routers/fuel.py:215` · `get_fuel_dashboard_stats` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **GET** `/api/v1/fuel/processed` — `app/routers/fuel.py:229` · `list_processed_fuel_route` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **GET** `/api/v1/fuel/processed/{batch_id}` — `app/routers/fuel.py:247` · `get_processed_fuel_batch_route` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **GET** `/api/v1/fuel/review/queue` — `app/routers/fuel.py:272` · `list_fuel_review_queue` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **GET** `/api/v1/fuel/review/batches/{batch_id}` — `app/routers/fuel.py:283` · `get_fuel_review_workspace` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **GET** `/api/v1/fuel/review/batches/{batch_id}/document` — `app/routers/fuel.py:298` · `get_fuel_review_document` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **POST** `/api/v1/fuel/review/batches/{batch_id}/start` — `app/routers/fuel.py:334` · `start_fuel_batch_review` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **POST** `/api/v1/fuel/review/batches/{batch_id}/rows/{entity_type}/{entity_id}/confirm` — `app/routers/fuel.py:361` · `confirm_fuel_review_row` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **POST** `/api/v1/fuel/review/batches/{batch_id}/process` — `app/routers/fuel.py:396` · `process_fuel_batch_review` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **GET** `/api/v1/fuel/reconciliation/batches/{batch_id}` — `app/routers/fuel.py:423` · `get_fuel_batch_reconciliation` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **POST** `/api/v1/fuel/reconciliation/batches/{batch_id}/run` — `app/routers/fuel.py:456` · `run_fuel_batch_reconciliation` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **POST** `/api/v1/fuel/bvd/imports` — `app/routers/fuel.py:490` · `upload_bvd_import` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **GET** `/api/v1/fuel/bvd/imports` — `app/routers/fuel.py:522` · `list_bvd_imports` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **GET** `/api/v1/fuel/bvd/history` — `app/routers/fuel.py:540` · `list_bvd_completed_history` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **GET** `/api/v1/fuel/bvd/imports/{import_id}/completed-basic` — `app/routers/fuel.py:551` · `get_bvd_completed_basic` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **GET** `/api/v1/fuel/bvd/imports/{import_id}/rows` — `app/routers/fuel.py:568` · `list_bvd_import_rows` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **GET** `/api/v1/fuel/bvd/imports/{import_id}/source-reconciliation` — `app/routers/fuel.py:584` · `get_bvd_import_source_reconciliation` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **GET** `/api/v1/fuel/bvd/imports/{import_id}/summary` — `app/routers/fuel.py:601` · `get_bvd_import_summary` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **POST** `/api/v1/fuel/bvd/imports/{import_id}/save-review` — `app/routers/fuel.py:614` · `save_bvd_import_review` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **POST** `/api/v1/fuel/bvd/imports/{import_id}/process` — `app/routers/fuel.py:633` · `process_bvd_import_review` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **POST** `/api/v1/fuel/bvd/imports/{import_id}/discard` — `app/routers/fuel.py:656` · `discard_bvd_import_stage` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **GET** `/api/v1/fuel/charge-categories` — `app/routers/fuel.py:678` · `list_fuel_charge_categories` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **GET** `/api/v1/fuel/bvd/imports/{import_id}/canonical-transactions` — `app/routers/fuel.py:707` · `list_bvd_import_canonical_transactions` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **POST** `/api/v1/fuel/bvd/imports/{import_id}/classify-canonical` — `app/routers/fuel.py:730` · `classify_bvd_import_canonical_transactions` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **PATCH** `/api/v1/fuel/transactions/{transaction_id}/classification` — `app/routers/fuel.py:753` · `set_fuel_transaction_classification` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **GET** `/api/v1/fuel/bvd/imports/{import_id}/classification-summary` — `app/routers/fuel.py:787` · `get_bvd_import_classification_summary` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **GET** `/api/v1/fuel/bvd/imports/{import_id}/classification-unresolved-groups` — `app/routers/fuel.py:812` · `list_bvd_import_unresolved_classification_groups` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **POST** `/api/v1/fuel/bvd/imports/{import_id}/classification-reason-group` — `app/routers/fuel.py:837` · `classify_bvd_import_reason_group` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **GET** `/api/v1/fuel/bvd/imports/{import_id}/classification-audit` — `app/routers/fuel.py:872` · `list_bvd_import_classification_audit` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **GET** `/api/v1/fuel/nationwide/history` — `app/routers/fuel.py:893` · `list_nationwide_completed_history` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **GET** `/api/v1/fuel/nationwide/imports/{import_id}/completed-basic` — `app/routers/fuel.py:906` · `get_nationwide_completed_basic` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **POST** `/api/v1/fuel/nationwide/imports` — `app/routers/fuel.py:920` · `upload_nationwide_import` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **GET** `/api/v1/fuel/nationwide/imports/{import_id}/rows` — `app/routers/fuel.py:950` · `list_nationwide_import_rows` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **GET** `/api/v1/fuel/nationwide/imports/{import_id}/source-reconciliation` — `app/routers/fuel.py:966` · `get_nationwide_import_source_reconciliation` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **GET** `/api/v1/fuel/nationwide/imports/{import_id}/summary` — `app/routers/fuel.py:983` · `get_nationwide_import_summary` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **POST** `/api/v1/fuel/nationwide/imports/{import_id}/save-review` — `app/routers/fuel.py:997` · `save_nationwide_import_review` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **POST** `/api/v1/fuel/nationwide/imports/{import_id}/process` — `app/routers/fuel.py:1016` · `process_nationwide_import_review_route` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **POST** `/api/v1/fuel/nationwide/imports/{import_id}/discard` — `app/routers/fuel.py:1039` · `discard_nationwide_import_stage_route` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **GET** `/api/v1/fuel/nationwide/imports/{import_id}/document` — `app/routers/fuel.py:1061` · `get_nationwide_import_document` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **POST** `/api/v1/fuel/manual-entry/stages` — `app/routers/fuel.py:1088` · `create_manual_entry_stage` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **POST** `/api/v1/fuel/manual-entry/stages/receipt` — `app/routers/fuel.py:1107` · `create_manual_entry_receipt_stage` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **GET** `/api/v1/fuel/manual-entry/stages/{stage_id}` — `app/routers/fuel.py:1142` · `get_manual_entry_stage` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **PATCH** `/api/v1/fuel/manual-entry/stages/{stage_id}` — `app/routers/fuel.py:1156` · `patch_manual_entry_stage` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **POST** `/api/v1/fuel/manual-entry/stages/{stage_id}/validate` — `app/routers/fuel.py:1181` · `validate_manual_entry_stage` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **POST** `/api/v1/fuel/manual-entry/stages/{stage_id}/process` — `app/routers/fuel.py:1206` · `process_manual_entry_stage` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **POST** `/api/v1/fuel/manual-entry/stages/{stage_id}/discard` — `app/routers/fuel.py:1231` · `discard_manual_entry_stage` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **GET** `/api/v1/fuel/bvd/imports/{import_id}/document` — `app/routers/fuel.py:1244` · `get_bvd_import_document` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: WIRE-04
- [ ] **GET** `/api/v1/tolls/providers` — `app/routers/tolls.py:68` · `list_toll_providers` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-03
- [ ] **POST** `/api/v1/tolls/files/upload` — `app/routers/tolls.py:73` · `upload_toll_file` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-03
- [ ] **POST** `/api/v1/tolls/files/csv` — `app/routers/tolls.py:105` · `upload_toll_csv_file` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-03
- [ ] **GET** `/api/v1/tolls/files` — `app/routers/tolls.py:132` · `list_toll_csv_files` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-03
- [ ] **GET** `/api/v1/tolls/files/{batch_id}` — `app/routers/tolls.py:144` · `get_toll_csv_file_batch` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-03
- [ ] **POST** `/api/v1/tolls/files/pdf` — `app/routers/tolls.py:168` · `upload_toll_pdf_file` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-03
- [ ] **GET** `/api/v1/tolls/pdf-reviews` — `app/routers/tolls.py:197` · `list_toll_pdf_review_batches` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-03
- [ ] **GET** `/api/v1/tolls/pdf-reviews/{batch_id}` — `app/routers/tolls.py:209` · `get_toll_pdf_review_batch` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-03
- [ ] **PATCH** `/api/v1/tolls/pdf-reviews/{batch_id}/rows/{row_id}` — `app/routers/tolls.py:233` · `patch_toll_pdf_review_row` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-03
- [ ] **POST** `/api/v1/tolls/pdf-reviews/{batch_id}/process` — `app/routers/tolls.py:267` · `process_toll_pdf_review_batch` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-03
- [ ] **POST** `/api/v1/tolls/manual-entry/stages` — `app/routers/tolls.py:291` · `create_toll_manual_stage` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-03
- [ ] **GET** `/api/v1/tolls/manual-entry/stages` — `app/routers/tolls.py:311` · `list_toll_manual_stages` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-03
- [ ] **GET** `/api/v1/tolls/manual-entry/stages/{stage_id}` — `app/routers/tolls.py:322` · `get_toll_manual_stage` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-03
- [ ] **PATCH** `/api/v1/tolls/manual-entry/stages/{stage_id}` — `app/routers/tolls.py:337` · `patch_toll_manual_stage` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-03
- [ ] **POST** `/api/v1/tolls/manual-entry/stages/{stage_id}/validate` — `app/routers/tolls.py:358` · `validate_toll_manual_stage` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-03
- [ ] **POST** `/api/v1/tolls/manual-entry/stages/{stage_id}/discard` — `app/routers/tolls.py:377` · `discard_toll_manual_stage` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-03
- [ ] **POST** `/api/v1/tolls/manual-entry/stages/{stage_id}/process` — `app/routers/tolls.py:392` · `process_toll_manual_stage_endpoint` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-03
- [ ] **POST** `/api/v1/email-threads/gmail/pull-delta` — `app/routers/email_threads.py:78` · `gmail_pull_delta_from_inbox` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-04
- [ ] **GET** `/api/v1/email-threads` — `app/routers/email_threads.py:131` · `list_email_threads` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-04
- [ ] **POST** `/api/v1/email-threads/{thread_id}/create-draft-load` — `app/routers/email_threads.py:154` · `create_draft_load_from_email_thread` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-04
- [ ] **POST** `/api/v1/email-threads/{thread_id}/link-load` — `app/routers/email_threads.py:170` · `link_load_to_email_thread` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-04
- [ ] **GET** `/api/v1/email-threads/{thread_id}` — `app/routers/email_threads.py:187` · `get_email_thread_detail` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-04
- [ ] **GET** `/api/v1/email-threads/{thread_id}/intake-qr-extractions` — `app/routers/email_threads.py:197` · `list_email_thread_intake_qr_extractions` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-04
- [ ] **GET** `/api/v1/email-threads/{thread_id}/messages` — `app/routers/email_threads.py:210` · `list_email_thread_messages` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-04
- [ ] **POST** `/api/v1/email-threads/{thread_id}/recompute-intake` — `app/routers/email_threads.py:228` · `recompute_email_thread_intake` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-04
- [ ] **POST** `/api/v1/email-threads/{thread_id}/upload-pdf` — `app/routers/email_threads.py:239` · `upload_pdf_to_email_thread` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-04
- [ ] **POST** `/api/v1/email-threads/{thread_id}/disregard` — `app/routers/email_threads.py:258` · `disregard_email_thread` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-04
- [ ] **GET** `/api/v1/email-threads/{thread_id}/intake-review` — `app/routers/email_threads.py:268` · `get_email_thread_intake_review` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-04
- [ ] **POST** `/api/v1/email-threads/{thread_id}/intake-review/claim` — `app/routers/email_threads.py:285` · `claim_email_thread_intake_review` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-04
- [ ] **POST** `/api/v1/email-threads/{thread_id}/intake-review/resolve` — `app/routers/email_threads.py:313` · `resolve_email_thread_intake_review` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-04
- [ ] **POST** `/api/v1/email-threads/{thread_id}/intake-review/dismiss` — `app/routers/email_threads.py:338` · `dismiss_email_thread_intake_review` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-04
- [ ] **POST** `/api/v1/email-threads/{thread_id}/intake-review/duplicate/link-prior` — `app/routers/email_threads.py:363` · `duplicate_intake_review_link_prior` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-04
- [ ] **POST** `/api/v1/email-threads/{thread_id}/intake-review/duplicate/confirm` — `app/routers/email_threads.py:393` · `duplicate_intake_review_confirm` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-04
- [ ] **POST** `/api/v1/email-threads/{thread_id}/intake-review/duplicate/dismiss-false-positive` — `app/routers/email_threads.py:417` · `duplicate_intake_review_dismiss_false_positive` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-04
- [ ] **POST** `/api/v1/email-threads/{thread_id}/intake-review/reopen` — `app/routers/email_threads.py:441` · `reopen_email_thread_intake_review` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-04
- [ ] **POST** `/api/v1/webhooks/gmail/pubsub` — `app/routers/gmail_pubsub.py:62` · `gmail_pubsub_push` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-06
- [ ] **GET** `/api/v1/webhooks/microsoft-graph` — `app/routers/microsoft_graph_webhook.py:22` · `microsoft_graph_notification` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-06
- [ ] **POST** `/api/v1/webhooks/microsoft-graph` — `app/routers/microsoft_graph_webhook.py:22` · `microsoft_graph_notification` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · Issues: BACK-06

### Direct application routes

- [ ] **GET** `/dashboard` — `app/main.py:221` · `serve_dashboard` · HTTP **UNREVIEWED** · Casbin **UNMAPPED** · static HTML shell (reported)
- [ ] **GET** `/` — `app/main.py:236` · `root` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **GET** `/healthz` — `app/main.py:241` · `healthz` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**
- [ ] **GET** `/api/v1/healthz` — `app/main.py:246` · `healthz_v1` · HTTP **UNREVIEWED** · Casbin **UNMAPPED**

## Linked issue register — independent of route review

**[CASBIN_ISSUE_REGISTER.md](CASBIN_ISSUE_REGISTER.md)** is the categorized open-issues tracker (SECURITY, PERMISSION, WIRING, AUDIT, BEHAVIOR, DESIGN, DEFERRED). As each canonical method/path is reviewed, **attach all applicable issue IDs** to that route. A reviewed `[x]` route does **not** close any issue: only evidence of resolution and required tests do. The register also retains cross-module risks from earlier scans without calling them verified exploits.

## Service-level findings checkpoint — source-reviewed, not full-route sign-off

**New linked evidence:** [CASBIN_PEOPLE_LOADS_TRIPS_FINDINGS.md](CASBIN_PEOPLE_LOADS_TRIPS_FINDINGS.md) records **P1–P8, L1–L5 and T1–T3**. It distinguishes code-supported findings from tests still needed. *A finding ID is not itself one checked-off route.* The complete route ledger must still be generated and each method/path linked to the relevant finding.

| Finding group | Established from source | Outstanding status |
|---|---|---|
| P1–P3 | People account, sign-in panel and login-to-person ID reads lack admin/self restrictions in inspected handlers | `TEST-PENDING`, inspect sign-in panel fields |
| **P5** | People-document read/list/download routes **do invoke `get_current_user` via router-level `require_entitlement('driver_documents')`**; active session and host-tenant checks exist. They still lack **role/own-person document permission**; file-list exposes `storage_key` | **`RISK-OPEN` for per-person authorization; `SEC-02`/`SEC-03` CLOSED-REFUTED** |
| P4 / P6 / P7 | People account changes, document writes and People profile handlers use active legacy admin checks | Static gates established; deeper field/record checks where necessary |
| P8 | Driver/driver-phone reads lack a self-only/admin restriction in examined handlers | `RISK-OPEN`, restricted-role response needed |
| L1 / L2 / L4 / L5 | Load/Rate Confirmation read and modification paths lack enforced fine-grained business-role control under default-off pilots | `RISK-OPEN`; confirm actual environment flags and data scope |
| **L3** | Physical Load delete currently throws `LOAD_PHYSICAL_DELETE_TEMPORARILY_DISABLED` in service | **Present behavior answered**; check authorization before enabling deletion |
| T1 / T2 / T3 | Trip cancel/complete/custody paths check authentication/tenant/state but lack assigned-person/business-role enforcement in reviewed code | `RISK-OPEN`; trip cancellation audit and restricted-user tests pending |

**Important correction:** The P5 routes are not public and **do receive full `get_current_user` validation through the entitlement dependency**. The unresolved concern is missing **per-person/role document authorization**, not suspended-session or cross-tenant-token bypass. The earlier P5 wording was incorrect.

**Next action:** reconcile the canonical method/path manifest, link evidence findings to the relevant exact routes, and increment counters **only after** each reviewed route is represented individually. **Current reviewed-route count remains 0** because the canonical ledger is not populated.

## Preserved key findings (already answered — do not repeatedly rescan)

- [x] Legacy `is_tenant_admin` and `has_full_access` recognize the same four admin roles. Multiple helpers/inline checks ultimately implement this rule.
- [x] Fuel capability labels resolve to admin checks, **not** independent granular permissions.
- [x] Company subscription entitlements are not employee authorizations.
- [x] RBAC matrix-admin endpoints are admin-guarded, but saving a matrix is **not** evidence its permissions are enforced throughout the app.
- [x] Casbin Loads/Dispatch pilot checks and the separate stored-policy enforcement are disabled **by default** in source. Their actual environment flags remain unverified.
- [x] People job roles and workspace authorization are separate; assigning a Dispatcher/Driver job does not grant workspace access automatically.
- [x] Pinned-file checks identified disagreements between the two scan reports (including `driver_phones`, `onboarding`, `drivers`, `people_workspace`, `trucks`, `trailers`, `people_account`, platform gating). See the enforcement inventory for exact discrepancies.

## Outstanding questions — keep open until evidence closes them

*Do not repeat the broad People/Loads/Trips service scan already saved in [the findings report](CASBIN_PEOPLE_LOADS_TRIPS_FINDINGS.md). What remains is verification of the precise issues below.*

- [ ] **People follow-up:** P5 per-person/role document access and `storage_key` exposure; inspect sign-in panel fields; safely validate P1/P2/P8 restricted-role reads and intended self-only behavior. **SEC-02 and SEC-03 are CLOSED-REFUTED; do not retest their incorrect premise without new evidence.**
- [ ] **Loads/Trips follow-up:** Confirm deployed pilot flags, draft-PDF tenant scoping, T1 cancellation audit and intended driver/dispatcher authority. The code-level lack of role checks versus business-state rules is already recorded; do not rescan it from scratch.
- [ ] **Other active operations:** Brokers, Fuel, Tolls, equipment, email, uploads, downloads, reports and background paths where appropriate.
- [ ] **Tenant/own record:** Confirm actual tenant boundary and person/record filtering (including `R?` caller-ID uses).
- [ ] **Configuration:** Confirm live pilot and stored-policy flags in permitted environments; do not infer from source defaults.
- [ ] **Inventory fidelity:** Import and audit Claude's **444 production-like / 451 including dev** manifest at `a229ab4`; account for 4 direct routes, 7 dev routes, 4 framework-generated endpoints excluded, 1 webhook with GET and POST, 5 hidden-schema routes, and changed platform session gating. Historical **430 remains unreproduced**; `tenant_api`/nested routes need checking against the actual manifest.
- [ ] **Casbin design fit:** Experiment with multiple roles, tenant-scoped subjects, person-specific deny and record-owned conditions, then map existing 33 stored matrix items and proposed 37 Casbin objects to real operations. Preserve SQL-list versus one-record decision parity.
- [ ] **Negative tests:** Only when authorized, safely confirm restricted-user outcomes. Do not turn a static suspicion into a claimed exploit.

**Payroll is intentionally absent from these active questions** but its route entries are **still required in the canonical ledger as DEFERRED**.

## Change and sign-off log

| Checkpoint | Scope reviewed | Manifest revision | Count reconciled? | Routes checked | Risks/test pending | Reviewer |
|---|---|---|---|---:|---|---|
| Initialization | 49 router registrations and 4 direct app routes identified; individual ledger pending | `people-slice-1` (registration file read) | **No** | 0 | Not assessed | GPT-6 |
| People/Loads/Trips service checkpoint | Linked P1–P8, L1–L5, T1–T3 with code-supported findings and unresolved tests; canonical ledger still not generated | `people-slice-1` source review | **No** | **0** | **RISK-OPEN / TEST-PENDING**, see linked report | GPT-6 |
| Route manifest + correction checkpoint | Claude reports 444 production-like / 451 incl. dev at `a229ab4`; SEC-02/SEC-03 refuted and WIRE-06 registered | `a229ab4` report | **Partially; 430 historical unresolved** | **0** | P5 permission and WIRE-06 open | Claude report / GPT-6 documentation |
| Source-derived route ledger populated | **451 unique method/path rows** traced from pinned router decorators and mounts; 7 DEV-ONLY, 26 Payroll DEFERRED, 0 duplicate method/path keys; FastAPI export row comparison pending | `a229ab4` source | **Counts match; row parity not tested** | **0** | Existing issue IDs linked without closing issues | GPT-6 |
| Naming cleanup reconciliation (docs only) | All 451 ledger rows compared with registered FastAPI routes: 30 `driver-onboarding` URLs -> `application-onboarding`; files `driver_onboarding.py` -> `application_onboarding.py`, `people_workspace.py` -> `people_directory.py`; handler names/line numbers refreshed; 3 routes marked REMOVED with commits; statuses, checkboxes and issue references unchanged | `people-slice-1` | **Yes (441 + 7 dev + 3 removed)** | **0** | Unchanged | Claude |

> **Boundary:** No backend code, RBAC policy, config, database, UI, or enforcement toggle was changed by creating this tracker.
