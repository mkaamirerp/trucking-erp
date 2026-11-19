# RBAC — Full Route Classification Report (Claude, 2026-11-19)

> **Source:** User-provided Claude classification report, preserved below.  
> **Branch:** `people-slice-1`  
> **Purpose:** Evidence and design foundation for People → Roles & access / Casbin. **Report only — not an approved permission policy or implementation.**  
> **Source limitation:** The detailed 426-row route CSV is referenced as a temporary Claude scratchpad file but was **not included** with this report. This Markdown preserves the supplied summary, module breakdown, counts, gaps, and owner decision questions.  
> **Developer tools owner rule:** See [DEV_TOOLS_ACCESS_NOTE.md](DEV_TOOLS_ACCESS_NOTE.md); exclude from business permissions, deny by default, restrict to explicitly authorized Admin/System in approved environments.

---

The full per-route table (426 rows plus header) is in a scratchpad CSV outside the repo. I changed no repo files, database, bindings, environment or
deployment, and I did not save your instruction under docs/owner_instructions/ because you said not to touch documentation. The read-only API container
checks left no data behind. I also created and then removed a scratch test file and a temporary git worktree earlier in this session.

Full file: /tmp/claude-1000/-home-admin-trucking-erp/ca0be391-5f86-4268-8277-8e3dbaf42803/scratchpad/route_classification_all_426.csv

## 4. Exact counts and corrections

I counted the registered route table inside the production container and again from the working tree.

```text
┌──────────────────────────────┬──────────────────────────────────────────────────────────────────┬──────────┐
│                              │                     Prod (ENVIRONMENT=prod)                      │ Dev/test │
├──────────────────────────────┼──────────────────────────────────────────────────────────────────┼──────────┤
│ Registered method+path pairs │ 426                                                              │ 433      │
├──────────────────────────────┼──────────────────────────────────────────────────────────────────┼──────────┤
│ Duplicate registrations      │ 0                                                                │ 0        │
├──────────────────────────────┼──────────────────────────────────────────────────────────────────┼──────────┤
│ Non-APIRoute routes          │ 5 (/openapi.json, /docs, /docs/oauth2-redirect, /redoc, /static) │ 5        │
└──────────────────────────────┴──────────────────────────────────────────────────────────────────┴──────────┘
```

The 7 extra dev/test routes are the /tools/* developer routes. They exist only when allows_tenant_resolution_shortcuts() is true (app/main.py:201).

The 426 prod routes break down as:

```text
┌────────────────────────────────────┬───────┐
│               Class                │ Count │
├────────────────────────────────────┼───────┤
│ Bound to a Casbin capability       │ 199   │
├────────────────────────────────────┼───────┤
│ Public (PUBLIC_ROUTES)             │ 35    │
├────────────────────────────────────┼───────┤
│ Self-service (SELF_SERVICE_ROUTES) │ 3     │
├────────────────────────────────────┼───────┤
│ Unbound (denied under enforcement) │ 189   │
└────────────────────────────────────┴───────┘
```

I got three numbers wrong in earlier reports:
- Denied count: I said 52. The real count is 189 in prod and 196 in dev/test. I said 195 in the next message because wc -l undercounted by one.
- Public routes: I said 36. The real count is 35.
- Bound routes: I said "56" fuel route uses. There are 55 fuel routes.

The 189 unbound routes split as follows:

```text
┌────────────────────────┬───────┐
│          Area          │ Count │
├────────────────────────┼───────┤
│ /admin/*               │ 36    │
├────────────────────────┼───────┤
│ brokers                │ 33    │
├────────────────────────┼───────┤
│ application-onboarding │ 31    │
├────────────────────────┼───────┤
│ platform               │ 23    │
├────────────────────────┼───────┤
│ email-threads          │ 18    │
├────────────────────────┼───────┤
│ customs-brokers        │ 11    │
├────────────────────────┼───────┤
│ trips                  │ 6     │
├────────────────────────┼───────┤
│ load-workspace-drafts  │ 6     │
├────────────────────────┼───────┤
│ loads                  │ 5     │
├────────────────────────┼───────┤
│ terminals              │ 5     │
├────────────────────────┼───────┤
│ person-phones          │ 4     │
├────────────────────────┼───────┤
│ people lifecycle       │ 3     │
├────────────────────────┼───────┤
│ person-work-details    │ 2     │
├────────────────────────┼───────┤
│ Single routes          │ 6     │
└────────────────────────┴───────┘
```

Live protection on those 189:
- 107 have sign-in only, with no role check. This covers all of brokers, customs-brokers, terminals and email-threads, six load-workspace-draft routes,
  and the load POD routes.
- 81 have a role check (tenant admin, or the platform session for /platform).
- 1 has a Casbin pilot dependency but no binding: PUT /trips/{id}/movement-plan, which already carries trips.schedule/manage.

Live protection on the 199 bound routes:
- 90 are sign-in only. The capability exists in the catalog, but no role check runs today.
- 55 are fuel, tenant-admin only.
- 34 have a role check.
- 20 use the Casbin pilot dependency.

## 1–3, 5. Classification by module

"Bound" means a Casbin capability exists today. "Gap" means unbound.

### Fuel (55 routes, all bound, all tenant-admin only plus a plan entitlement)

Everything is bound to 3 coarse capabilities, and fuel.review/manage covers too many distinct business actions.

```text
┌────────────────────┬────────────────────────────────────────────────────┬──────────────────────┬─────────────────────────────────┬────────────────┐
│  Screen/function   │                       Routes                       │   Actual behavior    │       Existing capability       │ Proposed group │
├────────────────────┼────────────────────────────────────────────────────┼──────────────────────┼─────────────────────────────────┼─────────────────┤
│ Dashboard and      │ GET /fuel/dashboard/stats, /fuel/processed[/{id}], │                      │                                 │                 │
│ processed history  │  /fuel/bvd/history, /fuel/nationwide/history,      │ Read only            │ fuel.review/view                │ View            │
│                    │ charge-categories                                  │                      │                                 │                 │
├────────────────────┼────────────────────────────────────────────────────┼──────────────────────┼─────────────────────────────────┼─────────────────┤
│ Provider catalog   │                                                    │ Create or edit       │                                 │ View / Edit     │
│ and connections    │ 4 GETs, POST/PUT /fuel/provider-connections        │ provider config      │ fuel.providers/view and /manage │ (Add = create   │
│                    │                                                    │ (credentials)        │                                 │ connection)     │
├────────────────────┼────────────────────────────────────────────────────┼──────────────────────┼─────────────────────────────────┼─────────────────┤
│ Test connection,   │ POST …/test, POST …/sync                           │ Calls the provider   │ fuel.providers/test_connection  │ Special actions │
│ Sync               │                                                    │ API and pulls data   │ and /sync                       │  (Test, Sync)   │
├────────────────────┼────────────────────────────────────────────────────┼──────────────────────┼─────────────────────────────────┼─────────────────┤
│ Statement imports  │ POST /fuel/{bvd,nationwide}/imports plus document, │ Uploads a statement  │ fuel.review/manage (writes),    │ Add (upload),   │
│ (BVD and           │  rows, summary and source-reconciliation reads     │ into staging         │ /view (reads)                   │ View            │
│ Nationwide)        │                                                    │                      │                                 │                 │
├────────────────────┼────────────────────────────────────────────────────┼──────────────────────┼─────────────────────────────────┼─────────────────┤
│ Review and         │ POST …/save-review, review start, row confirm, GET │ Edits staged rows    │ fuel.review/manage              │ Edit            │
│ correction         │  /fuel/review/*                                    │                      │                                 │                 │
├────────────────────┼────────────────────────────────────────────────────┼──────────────────────┼─────────────────────────────────┼─────────────────┤
│ Discard stage      │ POST …/discard (bvd, nationwide, manual)           │ Throws away a staged │ fuel.review/manage              │ Delete          │
│                    │                                                    │  import              │                                 │                 │
├────────────────────┼────────────────────────────────────────────────────┼──────────────────────┼─────────────────────────────────┼─────────────────┤
│                    │                                                    │ Posts staged data    │                                 │                 │
│ Final Process      │ POST …/process (bvd, nationwide, review batch,     │ into the fuel ledger │ fuel.review/manage              │ Special action  │
│                    │ manual)                                            │  (the irreversible   │                                 │ (Process)       │
│                    │                                                    │ step)                │                                 │                 │
├────────────────────┼────────────────────────────────────────────────────┼──────────────────────┼─────────────────────────────────┼─────────────────┤
│                    │                                                    │ Compares the         │ fuel.reconciliation/view and    │ View / Special  │
│ Reconciliation     │ GET/POST /fuel/reconciliation/batches/{id}[/run]   │ statement with the   │ /run                            │ (Reconcile)     │
│                    │                                                    │ source               │                                 │                 │
├────────────────────┼────────────────────────────────────────────────────┼──────────────────────┼─────────────────────────────────┼─────────────────┤
│                    │                                                    │ Hand-keyed or        │                                 │ Add / Edit /    │
│ Manual fuel        │ POST /fuel/manual-entry/stages[/receipt], PATCH,   │ receipt fuel entry,  │ fuel.review/manage              │ Delete, plus    │
│ entries            │ validate, process, discard, GET                    │ staged then          │                                 │ Process         │
│                    │                                                    │ processed            │                                 │                 │
├────────────────────┼────────────────────────────────────────────────────┼──────────────────────┼─────────────────────────────────┼─────────────────┤
│ Transaction        │ PATCH /fuel/transactions/{id}/classification,      │ Sets charge category │                                 │ Edit;           │
│ classification     │ classify-canonical, classification-reason-group,   │  on posted or staged │ fuel.review/manage and /view    │ reason-group is │
│                    │ GET …classification-*                              │  transactions        │                                 │  a bulk edit    │
└────────────────────┴────────────────────────────────────────────────────┴──────────────────────┴─────────────────────────────────┴─────────────────┘
```

### Loads (21 routes, plus 8 load-workspace-draft routes)

```text
┌─────────────────────────┬────────────────────────────────────────────────────┬────────────────────────┬─────────────────────────────────┬──────────┐
│        Function         │                       Routes                       │  Existing protection   │           Capability            │  Status  │
├─────────────────────────┼────────────────────────────────────────────────────┼────────────────────────┼─────────────────────────────────┼──────────┤
│ Create, list, detail,   │                                                    │ Pilot dependency (only │                                 │          │
│ edit load               │ POST/GET /loads, GET/PATCH /loads/{id}             │  when the switch is    │ loads.records                   │ Bound    │
│                         │                                                    │ on)                    │                                 │          │
├─────────────────────────┼────────────────────────────────────────────────────┼────────────────────────┼─────────────────────────────────┼──────────┤
│                         │                                                    │ Sign-in only. The      │                                 │          │
│ Delete load             │ DELETE /loads/{id}                                 │ service hard-deletes   │ none (domain_policy_unresolved) │ Gap      │
│                         │                                                    │ with a concurrency     │                                 │          │
│                         │                                                    │ check.                 │                                 │          │
├─────────────────────────┼────────────────────────────────────────────────────┼────────────────────────┼─────────────────────────────────┼──────────┤
│ Cancel, mark-ready      │ POST …/cancel, …/mark-ready                        │ Sign-in only           │ loads.records/cancel,           │ Bound    │
│                         │                                                    │                        │ /mark_ready                     │          │
├─────────────────────────┼────────────────────────────────────────────────────┼────────────────────────┼─────────────────────────────────┼──────────┤
│ Notes                   │ GET/POST …/notes                                   │ Sign-in only           │ loads.notes                     │ Bound    │
├─────────────────────────┼────────────────────────────────────────────────────┼────────────────────────┼─────────────────────────────────┼──────────┤
│ Parse or reparse rate   │ POST /loads/parse-document,                        │ Mixed: some pilot,     │ loads.documents/parse and       │          │
│ confirmation, confirm   │ …/rate-confirmation-reparse[/save],                │ some sign-in only      │ /confirm, loads.records/update  │ Bound    │
│ snapshot                │ …/revised-attachment, …/confirm-document-snapshot  │                        │                                 │          │
├─────────────────────────┼────────────────────────────────────────────────────┼────────────────────────┼─────────────────────────────────┼──────────┤
│ Custody view and        │ GET …/custody[-events], POST                       │ Reads sign-in only;    │ loads.custody/view,             │ Bound    │
│ corrections             │ …/custody-events/{id}/correct                      │ correct is pilot       │ trips.custody/transition        │          │
├─────────────────────────┼────────────────────────────────────────────────────┼────────────────────────┼─────────────────────────────────┼──────────┤
│ POD upload, list,       │ POST/GET …/pod, …/pod/{id}/file, GET               │                        │                                 │ Gap (4   │
│ download;               │ …/rate-confirmation-pdf                            │ Sign-in only           │ none                            │ routes)  │
│ rate-confirmation PDF   │                                                    │                        │                                 │          │
├─────────────────────────┼────────────────────────────────────────────────────┼────────────────────────┼─────────────────────────────────┼──────────┤
│ Load draft CRUD,        │ POST/GET/PATCH /load-workspace-drafts[/{id}],      │ Sign-in only           │ none                            │ Gap (6   │
│ discard, PDF            │ …/discard, …/rate-confirmation-pdf                 │                        │                                 │ routes)  │
├─────────────────────────┼────────────────────────────────────────────────────┼────────────────────────┼─────────────────────────────────┼──────────┤
│ Draft parse, promote    │ …/parse-document, …/promote                        │ Promote is pilot       │ loads.documents/parse,          │ Bound    │
│                         │                                                    │                        │ loads.records/create            │          │
├─────────────────────────┼────────────────────────────────────────────────────┼────────────────────────┼─────────────────────────────────┼──────────┤
│ Audit by entity         │ GET /audit-events/by-entity                        │ Custom check (load     │ loads.records/view              │ Bound    │
│                         │                                                    │ view)                  │                                 │          │
└─────────────────────────┴────────────────────────────────────────────────────┴────────────────────────┴─────────────────────────────────┴──────────┘
```

### Dispatch and Trips (22 routes plus 8 future-movement-plan routes)

Function: Dispatch board
Routes: GET /dispatch/board
Protection: Sign-in only
Capability: dispatch.board/view
Status: Bound
────────────────────────────────────────
Function: Trip create, list, detail
Routes: POST/GET /trips, GET /trips/{id}
Protection: Create has the dispatch pilot dependency
Capability: trips.records
Status: Bound
────────────────────────────────────────
Function: Assignment, schedule
Routes: PUT …/assignment, PUT …/schedule
Protection: Dispatch pilot dependency
Capability: trips.assignment/manage, trips.schedule/manage
Status: Bound
────────────────────────────────────────
Function: Movement plan
Routes: PUT /trips/{id}/movement-plan
Protection: Dispatch pilot dependency for trips.schedule/manage
Capability: none
Status: Gap (a binding was just missed)
────────────────────────────────────────
Function: Trip cancel, complete, execution signal
Routes: POST …/cancel, …/complete, …/execution-signal
Protection: Sign-in only
Capability: trips.records/cancel and /complete, trips.execution/signal
Status: Bound
────────────────────────────────────────
Function: Trip membership
Routes: POST …/loads, …/activate, …/complete, …/remove
Protection: Sign-in only
Capability: trips.membership/manage
Status: Bound
────────────────────────────────────────
Function: Custody transitions
Routes: accept-custody, take-custody, yard-handoff
Protection: Sign-in only
Capability: trips.custody/transition
Status: Bound
────────────────────────────────────────
Function: Final delivery, stop arrival, departure, unloading started, unloading completed
Routes: 5 POSTs
Protection: Sign-in only
Capability: none
Status: Gap (5 routes). These are driver and receiver field actions, a different permission concept.
────────────────────────────────────────
Function: Future movement plans
Routes: /future-movement-plans (8)
Protection: Pilot dependency
Capability: trips.records, trips.custody
Status: Bound

### Assets (23 bound)

- Trucks (16) and trailers (8): all sign-in only, bound to assets.trucks, assets.trailers and assets.fleet.
- Equipment state:
  - POST …/equipment-state and …/confirm-current require the FULL_ACCESS role inline.
  - GET …/equipment-state is unbound (Gap) and sign-in only.
- Two read-style actions are bound as manage: GET /trucks/vin-lookup/{vin} and POST /trucks/registration-read (a Claude API call).

### Payroll (26 bound)

```text
┌────────────────────────────────────────────┬───────────────────────────────────────────────────────────┐
│                  Function                  │                     Protection today                      │
├────────────────────────────────────────────┼───────────────────────────────────────────────────────────┤
│ Pay periods: create, open, close           │ Tenant admin                                              │
├────────────────────────────────────────────┼───────────────────────────────────────────────────────────┤
│ Pay periods: update, list, detail, summary │ Sign-in only                                              │
├────────────────────────────────────────────┼───────────────────────────────────────────────────────────┤
│ Pay profiles: create, update, deactivate   │ Tenant admin                                              │
├────────────────────────────────────────────┼───────────────────────────────────────────────────────────┤
│ Pay profiles: list, detail                 │ Sign-in only                                              │
├────────────────────────────────────────────┼───────────────────────────────────────────────────────────┤
│ Pay runs: create, generate, finalize       │ Tenant admin (finalize is a Special action)               │
├────────────────────────────────────────────┼───────────────────────────────────────────────────────────┤
│ Pay runs: list, detail, items, payees      │ Sign-in only                                              │
├────────────────────────────────────────────┼───────────────────────────────────────────────────────────┤
│ Pay entries: create, edit, void            │ Sign-in only. A plain member can write pay entries today. │
├────────────────────────────────────────────┼───────────────────────────────────────────────────────────┤
│ Pay documents and load settlement: reads   │ Sign-in only                                              │
└────────────────────────────────────────────┴───────────────────────────────────────────────────────────┘
```

### People (30 bound, 9 unbound)

- Directory (14):
  - Admin-only through _require_admin, bound to people.directory, people.compensation, people.role_configuration and people.audit.
  - Gap: POST /people/{id}/suspend, /disable and /reactivate. These change a person's operational status, which is a different action from
    workspace-access suspend.
- Workspace account (8):
  - Bound: people.account/suspend, /remove and /reactivate, people.access_level/update_access_level, and people.signin_security/unlock_sign_in.
  - Protection: last-signing-admin guard.
- Documents (9): writes need FULL_ACCESS, reads are sign-in only. Bound.
- Roster and assignment hints: sign-in only. Bound to people.driver_roster.
- Gaps:
  - person-phones (4): create, deactivate and reactivate are tenant admin, the list is sign-in only.
  - person-work-details (2): tenant admin.

### Tolls (17 bound)

- Reads: sign-in only.
- Imports, manual entry, review, process: sign-in only too, bound to tolls.imports, tolls.manual and tolls.review.

### Tenant admin settings (5 bound)

- Routes: broker-intake settings, company profile, document-request-link expiry, and person-setup UI mode.
- Protection: tenant admin. Capabilities: tenant.broker_intake and tenant.company.

### Brokers (all 44 are gaps and sign-in only)

- brokers (33): broker CRUD, aliases, contacts, domains, known-senders, archive and unarchive. DELETE and archive are mixed in with ordinary edits.
- customs-brokers (11): the same shape, with hard DELETE on brokers and contacts.
- Terminals (5): create and edit terminals, no protection.

### Email intake (18 gaps, sign-in only)

- Read: list, detail, messages, QR extractions, intake-review.
- Intake review: claim, dismiss, resolve, reopen, duplicate confirm, dismiss-false-positive, link-prior, disregard.
- Load actions:
  - create-draft-load, link-load, recompute-intake and upload-pdf create or alter loads from email.
  - POST /email-threads/gmail/pull-delta is an operator sync.

### Email and mailbox configuration (18 gaps, tenant admin)

- Config: primary mailbox get and put, disconnect, test, test-inbound, test-outbound.
- Gmail: OAuth authorize and callback, register-watch, renew-watch, sync-now, ingestion-health.
- Microsoft and IMAP: authorize, callback, oauth-status, renew-subscription, microsoft sync-now, other/sync-now.

### Onboarding

- Admin application review (16 gaps): tenant admin. Covers list, detail, approve, reject, complete-onboarding, compensation-setup, DL capture link,
  document upload and accept, request-documents, review-fields, mark-admin-review-engaged, and materialize-person-for-combined-setup.
- Invites (4 gaps): invite-link, invite-check, resend-link and reject-again, tenant admin.
- Applicant routes (15 gaps):
  - These are the applicant's own flow, authorised by the invite token and tenant subscription, not by a user role.
  - Applicant routes: application get/put, intake, reset, events, file, DL capture link, DL upload and confirm, document upload.
  - Phone DL-capture session routes: dl-capture/{token} (get, upload, confirm, file).
- Related admin route (1 gap): POST /people/{id}/request-documents is bound to people.directory/manage.

### Access control (12 gaps, tenant admin)

- Routes: /admin/rbac/* (policy create, edit, delete, member policies and limits, seed, backfill, audit, matrix).
- Why it matters: these routes manage who can do what, so they should not stay unbound once enforcement is on.

### Admin settings (2 gaps, tenant admin)

- GET/PUT /admin/dispatch-numbering.

### Public (35): no authentication by design

- Infrastructure: health, /healthz, /.
- Sign-in: login, step-up, refresh, logout, forgot and reset password, accept-invite.
- Sign-up and intake (17): /public/* and /public/workspace-intake/*, each validating its own signup or intake token.
- Provider webhooks (3): Gmail pub/sub (push-auth verified) and Microsoft Graph (client state).
- Platform operator sign-in (3).

### Self-service (3)

- GET /me, PATCH /me/preferences, POST /auth/workspaces (owner only).
- Gaps in the same family (4): GET /auth/me, GET /me/owner-address, GET /meta/roles and GET /dashboard/summary.
- GET /dashboard: serves the dashboard HTML page.

### Platform (23 gaps): platform-admin session

- Not tenant users: these use a separate platform-admin session (require_platform_admin_session).
- Routes:
  - Tenants (list, create, provision, retry-provision).
  - Global booking brokers (10), extraction patterns (2) and login-failures.
  - Login-unlock tools (3).
  - Platform auth me and logout.
- Needed: its own gate, since the platform has no tenant.

### Developer (7, dev/test only, absent in prod)

- Routes: /tools/ping, /tools/unlock, /tools/send-test-email and 4 db/* inspectors.
- No tenant RBAC. I'd keep them out of the capability model entirely.

## 3. Proposed permission groups

I'm not proposing new policies or role grants. This is how the existing behavior groups:

- View / Add / Edit / Delete fits cleanly for:
  - Brokers, customs-brokers and terminals. Delete is a hard delete on customs-brokers.
  - Trucks, trailers, person phones and tolls manual entry.
  - Load drafts, pay profiles and pay entries.
  - Fuel manual entry and fuel import staging.
- Special actions to keep separate:
  - Process: every "process" route that posts staged data into the ledger (fuel ×4, tolls ×2).
  - Finalize: pay-run finalize and generate.
  - Approve and Reject: onboarding approve, reject and reject-again.
  - Suspend, Disable, Reactivate: person lifecycle and workspace access (two different things).
  - Cancel: load, trip and future movement plan.
  - Dispatch and Custody: trip custody transitions, trip membership, execution signal, complete trip.
  - Reconcile: fuel reconciliation run.
  - Sync and Test connection: fuel provider and mailbox sync tools.
  - Connect or disconnect mailbox: the OAuth flows and primary/disconnect.
  - Field actions (driver or receiver): stop arrival, departure and unloading, final delivery.
  - Grant access: the RBAC admin API and access_level change.

## Special business actions needing owner decisions

1. Pay entries: today any signed-in member can create, edit and void pay entries and edit pay periods. Is that intended, or should it be admin-only like
   profiles and runs?
2. The nine owner-required capabilities (payroll reads, people.documents, people.signin_security, people.driver_roster): a member can read these today,
   and the enforced defaults keep that. Confirm or restrict.
3. Load delete: it hard-deletes today for any signed-in user. Is that allowed, admin-only, or removed?
4. Brokers, customs-brokers, terminals and email threads: these have no authorization at all today, including hard deletes. They need real capabilities,
   and any member can use them today.
5. Field actions (stop arrival, departure, unloading, final delivery): who performs them: dispatcher, driver or receiver? If drivers, do they sign in as
   members?
6. Person lifecycle: suspend, disable and reactivate need a decision on who may do them and how they relate to workspace-access suspend.
7. Fuel Process, discard and classification: keep these inside fuel.review/manage or split them out? Today they are all tenant-admin only.
8. Fuel test_connection and sync: they reach the provider and can cost money.
9. Mailbox and email config: connecting a mailbox, sync-now and OAuth are tenant-admin only today. Keep as one admin capability?
10. Access-control admin (/admin/rbac/*) and access_level change: keep admin-only, or can an owner delegate it?
11. Applicant routes: they authenticate by token and subscription. They should be classified public-by-token, not given capabilities.
12. Platform console: it needs its own gate based on the platform-admin session.
13. vin-lookup and registration-read: these are bound as manage although they only suggest data.
14. Equipment confirmation: it needs FULL_ACCESS, a role concept that is not one of the Casbin roles. Decide how it maps.

Plain gaps with no evidence of a deliberate decision: PUT /trips/{id}/movement-plan is missing its binding, and the stale catalog row GET /api/v1/fleet is
bound to a route that doesn't exist.

Nothing has been changed. Tell me which modules to start on once you've reviewed this.
