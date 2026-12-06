# Foundation Scenario 01 — one working chain, Onboarding to Payroll

Branch `foundation/scenario-01`, folder `/home/admin/trucking_erp_foundation`. Start commit `cfd92bb460e25ef1393c0cdf72a23d2bdeb6071a`. **Not to be merged into `main` without owner approval.**
Owner's instruction (verbatim copy at the end). **State 2026-12-04: phase 0 done (branch, isolated environment, gap check). No application code changed. Waiting for owner go-ahead and inputs.**

## 0. Acceptance principle (owner 2026-12-04, [words](../owner_instructions/2026-12-04-payroll-validates-scenario-01.md))

- **Payroll is the end-to-end financial validation point.** The scenario passes only if both statements (company driver, owner-operator) are **correct** and **every amount traces to its authoritative source**.
- Later scenarios come one at a time, **extend** this foundation (no redesign) and must keep everything already working.
- **Scenario 01 becomes a permanent regression acceptance test.**

**What this requires of the build (proposal):**
- The scenario is a script that runs the whole chain through the application's own interfaces, from an empty database in the isolated environment, and can be run again at any time. No rows inserted behind the application's back.
- Expected statement amounts are worked out by hand from the owner's rates and approved by the owner; the test compares against them to the cent.
- Each statement line names its source record (Trip and miles or hours, fuel transaction, toll transaction, agreed term).
- Inputs that come from outside services (parser output, trip miles from Geoapify) are captured once, labelled, and replayed, so a rerun gives the same result.
- `CLAUDE.md` says tests run on the demo company; this one runs only in the isolated environment, as the scenario instruction requires.

## Progress on Demo (owner 2026-12-04: the scenario runs on demo.truckerp.me; replaces section 1)

Done through the real screens by `scenario/ui_*.py` driving a headless browser. Demo runs the `main` build; nothing from this branch is deployed. Database rows not checked directly (screens only).

| Stage | Result |
|---|---|
| Driver A TEST-Alex CityDriver | application 128, approved, person 130, company driver, city/local, hourly $25 **placeholder**, weekly |
| Driver B TEST-Blair OwnerOperator | application 129, approved, person 131, owner operator, long haul, truck only, pump price and $1.50 / $1.20 per mile **placeholders**, weekly |
| Trucks / trailers | TEST-101 (company), TEST-201 (owner: Driver B); TEST-T01, TEST-T02 |
| Yard | **blocked**: no screen creates a terminal |

Findings: invite link is `http://`; People page shows fuel card and E-ZPass "Not assigned · not available yet"; "+ Add person" frozen (invite works from Review).

## Deployment 1 (owner approved 2026-12-04)

- Deployed commit `5a93665ede730e5db189c11d01314c4e6504c965`; `truckerp-api` and `truckerp-nginx` recreated. No schema change (platform migration step at start-up had nothing new). Not merged into `main`.
- Rollback images: `trucking_erp-truckerp-api:rollback-20261204` (5a6cc1e933b1), `trucking_erp-truckerp-nginx:rollback-20261204` (be4b19bc3ce2). Rollback: tag each as `:latest`, then `docker compose up -d --no-deps --no-build truckerp-api truckerp-nginx` in `/home/admin/trucking_erp`.
- Existing Fleet type errors (present on `main`, left alone): `FleetPage.tsx(155,3)` `onLoadHistory` not on the prop type; `FleetPage.tsx(195,11)` `{}` not a ReactNode.
- Checked after: API healthy, site 200, Demo login. Isolated f01 containers stopped (kept, with volumes and `~/f01`).

## Run on Demo after deployment 1

| Step | Result | Evidence in `~/f01/demo_evidence/` |
|---|---|---|
| Load 1 from saved draft | `Dec-26-0004`, countries not hand-corrected; customer rate typed $2,700 **placeholder** (required by rule) | `draft_created.png` |
| Load 2 parse + create | `Dec-26-0005`, Albany → Markham; customer rate $2,000 **placeholder** | `created_RC_TEST_Albany_Markham.png` |
| Yard | TEST Toronto Yard added on Fleet | `yard.png` |
| Trip 1 | `DM10023`: Alex, TEST-101, TEST-T01; started; pickup custody accepted | `trip23_*.png` |

### Problems found

| # | Problem | Root cause | State |
|---|---|---|---|
| 1 | Create load = server error 500 | parser writes `Canada`/`USA`; stop holds 2 letters; error not handled | fixed, deployed |
| 2 | No way to create a yard | no screen | fixed, deployed |
| 3 | Dispatch screen crashes when a Load is expanded (`docsIndicator is not defined`) | `TripContainerLegacyView.tsx` uses it without import | fixed, deployed (deployment 2) |
| 4 | Arrived/Departed only on Dispatch screen; Trip screen lets custody be accepted first | design gap | open |
| 5 | Other names undefined in `tripContainerLoadPanels.tsx` (unused-looking code) | — | recorded, not changed |

## Run on Demo, 2026-12-04 (second session): Trips, PODs, fuel, tolls

Owner instruction: [standing deploy approval and pay basis](../owner_instructions/2026-12-04-scenario-01-standing-deploy-and-pay-basis.md) (saved on `main`). Customer rates $2,700 (L1) and $2,000 (L2) are **scenario test values**. All through the screens; evidence in `~/f01/demo_evidence/`.

| Step | Result |
|---|---|
| Trip 1 `DM10023` Alex, TEST-101 + T01 | arrive/depart Toronto, handoff to TEST Toronto Yard (on trailer), trailer dropped, driver released, completed |
| Trip 2 `DM10024` Blair, TEST-201 + T01 | took custody at yard, Boston arrive/unload/depart, final delivery, completed |
| POD L1 `Dec-26-0004` | `POD_TEST_RC_1001.pdf` attached on Load Workspace; download is byte-identical |
| Trip 3 `DM10025` Blair | Albany pickup, handoff to yard, completed (the empty Boston to Albany run has **no record** of miles) |
| Trip 4 `DM10026` Alex | from yard, Markham arrive/unload/depart, final delivery, completed |
| POD L2 `Dec-26-0005` | `POD_TEST_RC_1002.pdf` attached and verified |
| Fuel (SAMPLE, manual entry) | 2026-12-04 TEST-201 Diesel USD 600.00; TEST-101 Diesel CAD 200.00; processed |
| Tolls (SAMPLE, manual entry) | 2026-12-04 plate TEST201: NYS Thruway I-90 40.00; Peace Bridge 30.00; processed |

Stop events carry the time the button was pressed (4 Dec), not the Load's appointment dates, and are minutes apart. They cannot be used as worked hours.

### Deployments (rollback: tag the rollback image as `:latest`, then `docker compose up -d --no-deps --no-build <service>` in `/home/admin/trucking_erp`)

| # | Commit | Service | Rollback image | Health after |
|---|---|---|---|---|
| 1 | `5a93665e` | api + nginx | `*:rollback-20261204` | OK |
| 2 | `6de698fb` | nginx | `trucking_erp-truckerp-nginx:rollback-foundation-5a93665e` | OK, login OK, Load expands |
| 3 | `3c13abe5` | nginx | `trucking_erp-truckerp-nginx:rollback-foundation-6de698fb` | OK |
| 4 | `72588d3f` | api | `trucking_erp-truckerp-api:rollback-foundation-5a93665e` | healthy, login OK |

No migration or schema change. No Demo data reset or deleted. `main` has no application code from this branch.

### Problems found (continues the table above)

| # | Problem | Root cause | State |
|---|---|---|---|
| 3 | Dispatch crash on Load expand | missing import | **fixed, deployed** (2) |
| 6 | No screen to attach a POD after final delivery | POD panel only in the Dispatch member panel, which empties on delivery | **fixed, deployed** (3): panel on Load Workspace |
| 7 | Manual toll Process = server error 500 | `None` written to JSONB columns as JSON null, refused by `ck_toll_source_batches_csv_column_keys_array` | **fixed, deployed** (4); 43 toll tests pass |
| 8 | Pickup: Arrive appears only after custody is accepted | stop events need an active membership | open |
| 9 | "Drop trailer" says "Current trailer differs" when equipment was never confirmed | wrong wording | open |
| 10 | Delivered Loads stay in Dashboard "Unassigned" and can be assigned again (`DISP-INV-002`); a Load waiting at the yard looks the same | known | open |
| 11 | Loads list shows no Trip or driver for delivered Loads | only the active Trip is shown | open |
| 12 | POD has no review/approval: nothing records that it was cleared | no columns | open, **schema** |
| 13 | Fuel and toll rows have no truck, Person or payee (`truck_id` empty) although unit/plate were typed | manual entry does not resolve equipment | open |
| 14 | Manual toll has no currency (stored empty) | no field on the form | open |
| 15 | Owner-operator toll payer was never captured at onboarding | deduction agreement (Payroll MASTER 3B) not built | owner decision |
| 16 | **Payroll does not exist**: no pay run or statement tables, routes or screens (only `payees`, `compensation_profiles`) | removed/not built; Payroll MASTER section 4 is out of date | **schema** |
| 17 | No record of loaded/empty miles per Trip; no Google integration | not built | **schema** + key |
| 18 | No record of worked hours (dispatch clock) for Alex's hourly pay | not built | **schema** |

### Terms recorded at onboarding (read back from Demo)

Alex (Person 130): hourly 25.00, weekly. Blair (Person 131): per mile 1.50 loaded / 1.20 empty, weekly, pump price. Effective 2026-12-04. No currency is stored. These values were typed by the agent as placeholders; **owner to confirm**.

### Proposed schema (NOT applied; needs owner approval)

1. Trip miles: trip, load (empty runs allowed), loaded/empty, miles, from, to, source (Google or manual), who and when.
2. Work hours: person, trip, start, end, source (dispatch clock), who.
3. POD review: status, reviewed by, reviewed at.
4. Pay run, pay statement, statement line (kind, source module and record id, quantity, rate, amount, currency); one source record can be applied only once; finalized statements are not edited.

Plus application code only: link fuel and toll rows to truck and responsible payee; miles and hours entry; pay run screen and statement.

## Miles, hours, POD review and draft pay runs: written 2026-12-04

Verified before commit (2026-12-04): pay, migration-graph, authz and toll tests passed except `test_authz_route_inventory.py::test_unmapped_routes_are_explicit_and_new_writes_fail`, which also fails without these changes; throwaway migration tests passed; 201 web tests and the web build passed; `tsc` errors exist but none in files changed here.

Owner approved the additive migrations (instruction file `2026-12-04-scenario-01-schema-approved.md`, uncommitted on `main`). The proposals above are superseded where this section differs.

**Built:** migration `py01_scenario_pay` (six new tables, nothing existing changed); `app/models/pay.py`; `app/services/pay_calc.py` and `pay_runs.py`; `app/routers/pay.py` (tenant admin only); route bindings; migration pins; `tests/test_pay_calc.py`; web: miles/hours on the Trip screen, POD review on the Load Workspace, `/payroll` draft runs.

**Rules the pay run applies** (Payroll MASTER; a missing term is reported on the statement, never defaulted):

- Pays only by the agreement's method (per mile or hourly). Customer rate is not used for either.
- Source of a line: `trip_miles`, `work_hours` or `fuel_transaction` id. One source can be on only one run that is not voided.
- Owner-operator loaded and Load-linked empty miles wait for a cleared POD.
- Fuel is deducted only from the owner-operator, only with the Pump price option, only when dated Fleet history links unit to owner. Fuel rows are read, not changed.
- Tolls are listed as open items and not deducted (payer never recorded).
- Currencies are never netted; pay currency is not recorded.
- Every statement is a draft marked not for payment. There is no finalize and no payment.
- The agreement is chosen by work date (UTC): each Trip's assignment and completion dates and each hours entry's start and end dates. Miles have no date of their own, so the Trip's dates bound them. If a date has no agreement, the dates fall under more than one, a Trip has no assignment time, or a Person has no agreement, **the whole draft run is refused** with the reason. Splitting pay across agreements is not built.
- The fuel option is the one in force on each fuel transaction's date (end of day, UTC).
- Settlement: every owner-operator statement is stored `blocked`; a cleared POD does not change it, and nothing can lift it until an authoritative company-payment record is built. Employee drafts are `not_evaluated`. There is no `eligible` value and no simulated broker payment. Totals are calculated, not payable.

**Not built:** finalize; commission (%) method; overtime, source deductions, vacation; toll deduction; trip miles from Geoapify (MASTER §0.8A); dispatch clock; broker-payment record. Fuel/toll rows still carry no `truck_id`; the link is resolved at pay time.

**Demo sample inputs to type after deployment** (tick "Demo sample"; provenance `Scenario 01 synthetic value, not measured`):

| Trip | Entry | Sample |
|---|---|---|
| DM10023 | hours | 2026-12-04 08:00 to 11:00 |
| DM10024 | loaded miles, Dec-26-0004, Toronto Yard to Boston | 550 |
| DM10025 | empty miles, Dec-26-0005, Boston to Albany | 170 |
| DM10025 | loaded miles, Dec-26-0005, Albany to Toronto Yard | 290 |
| DM10026 | hours | 2026-12-04 12:00 to 14:00 |

Then clear both PODs and create a run for 2026-12-04 to 2026-12-04. The $25 / $1.50 / $1.20 rates on file are placeholders, **not approved pay terms**.

### Review, test, release (from `/home/admin/trucking_erp_foundation`)

```bash
git status && git diff
tools/run_tests.sh tests/test_pay_calc.py tests/test_tenant_single_line_migration_graph.py tests/test_authz_route_coverage_guard.py tests/test_authz_route_inventory.py tests/test_authz_route_gate.py tests/test_authz_matrix.py tests/test_toll_process.py -q
tools/run_tests.sh --throwaway tests/test_audit_no_truncate_migration.py -q   # builds the schema from empty, includes py01
ln -s /home/admin/trucking_erp/apps/web/node_modules apps/web/node_modules
(cd apps/web && npx tsc --noEmit -p . && npx vitest run TopNav LoadWorkspace LoadPodEvidence TripWorkspace && npm run build)
rm apps/web/node_modules
```

Not covered by any test yet: `pay_runs.py` database queries, the routes, the three screens, and migration downgrade.

Release only after the above passes and the changes are committed:

```bash
SHA=$(git rev-parse --short=8 HEAD); df -h /
docker exec truckerp-postgres pg_dump -U postgres -Fc tenant_demo > ~/f01/tenant_demo_before_py01.dump
docker tag trucking_erp-truckerp-api:latest trucking_erp-truckerp-api:rollback-before-py01
docker tag trucking_erp-truckerp-nginx:latest trucking_erp-truckerp-nginx:rollback-before-py01
docker build --target prod --build-arg TRUCKERP_APP_GIT_SHA=$SHA -t trucking_erp-truckerp-api:foundation-$SHA .
docker build -f infra/nginx/Dockerfile -t trucking_erp-truckerp-nginx:foundation-$SHA .   # needs apps/web/dist from the build above
docker tag trucking_erp-truckerp-api:foundation-$SHA trucking_erp-truckerp-api:latest
docker tag trucking_erp-truckerp-nginx:foundation-$SHA trucking_erp-truckerp-nginx:latest
(cd /home/admin/trucking_erp && docker compose up -d --no-deps --no-build truckerp-api truckerp-nginx)
# confirm the URL is tenant_demo (database name only), then migrate
docker exec truckerp-api bash -c 'set -a; . /run/secrets/truckerp.env; set +a; echo "${ALEMBIC_TENANT_DATABASE_URL##*/}"'
docker exec truckerp-api bash -c 'set -a; . /run/secrets/truckerp.env; set +a; cd /app && bash scripts/tenant_upgrade_revision.sh py01_scenario_pay'
docker image prune -f
curl -sk --resolve demo.truckerp.me:443:127.0.0.1 https://demo.truckerp.me/api/v1/health
```

Rollback: tag the `rollback-before-py01` images as `:latest` and run the same `docker compose up`. Leave the new tables in place (the old code ignores them); a downgrade drops data and needs the owner.

## Deployment of py01 and Demo run (2026-12-04)

Released commit `1729c551` (API and nginx images `foundation-1729c551`); `tenant_demo` upgraded to `py01_scenario_pay`; health `ok`. Rollback images `rollback-before-py01`; database dump `~/f01/tenant_demo_before_py01.dump`.

Entered through the screens as the Demo owner login: 3 miles rows, 2 hours entries (all marked Demo sample), both PODs cleared, draft pay run 1. Alex: 125.00 earnings. Blair: 1464.00 earnings (currency not recorded), 600.00 USD fuel deduction, tolls 40.00 and 30.00 open; settlement blocked.

Seen: the DM10026 sample hours (12:00 to 14:00) are earlier than that Trip's recorded assignment (20:07 UTC); the hours form accepts this. The earlier sample fuel rows 55 and 56 have no quantity, unit price or site. The POD review screen has no note field.

## Currency per currency (owner 2026-12-04, [words](../owner_instructions/2026-12-04-scenario-01-currency-per-currency.md))

| # | Problem | State |
|---|---|---|
| 14 | Manual toll stored no currency: the draft had a column, Process did not copy it, the form had no field | **fixed, deployed**: CAD/USD required to validate and Process; stored on the transaction. Rows 1 and 2 (earlier samples) still have none |
| 19 | Classification group totals, toll processed total and the processed-statement fallback total added currencies together | **fixed, deployed**: totals per currency |
| 20 | BVD file holding USD and CAD is refused (`CURRENCY_MULTIPLE_WITHOUT_SPLIT`); Grand Total checks are single-currency | **open, needs a real file**: 972201 is all CN, 838710 all US; each has one Grand Total row with a CUR column, so neither shows how a mixed file prints totals |
| 21 | Owner-operator fixed discount has no currency and no unit | reported below, **not changed** (owner decides) |
| 22 | Toll PDF statements store no currency on transactions | open |
| 23 | `fuel_reconciliation.sum_transaction_totals` adds all currencies when a provider control declares none | open |

Manual fuel already required and stored a currency; no change. Draft pay-run toll notes now show the currency.

Finding 21: with `FIXED_DISCOUNT` 0.05, the same number is subtracted per CAD litre and per USD gallon. CAD: 310.50 L at 1.689 charges 1.639/L = 508.9095 (pump 524.43). USD: 92.40 gal at 4.199 charges 4.149/gal = 383.3676 (pump 387.99). 0.05 per litre is about 0.19 per US gallon, so per volume the USD fill gets roughly a quarter of the discount, in a different currency. The draft pay run does not use it: it deducts pump price and refuses other options.

Demo (release `b8e20ee4` = branch commit `7504ed61` after rebasing onto `9a0a87fe`, same app code; rollback images `rollback-before-currency`, no migration): sample fuel 57 (USD 387.99) and 58 (CAD 524.43) on TEST-201; tolls 3 (USD 18.75) and 4 (CAD 42.60) on TEST201; draft run 1 voided and a new draft created. Blair: fuel deductions USD 987.99 and CAD 524.43, not netted; four tolls listed, not deducted.

Tests: 145 backend tests in the first run plus 53 after fixes (throwaway not needed: no database rows written by them); web build passed. `FuelRecentActivityInvoiceRow` test fails with and without these changes. Not proven: the mixed BVD file; a Fuel classification group with two currencies on Demo.

## BVD invoices into Payroll, mini payroll, inline Fleet edit (owner 2026-12-04)

Release `dfbabeb6` (rollback images `rollback-before-minipay`, no migration). Owner: BVD issues one invoice per currency (finding 20 closed, no mixed-file work).

- Trucks renamed on Fleet: `TEST-201` to `201`, `TEST-101` to `101` (history kept).
- Samples 990101 (USD) and 990102 (CAD) regenerated so the text reads line by line like a real invoice; values unchanged except city "Niagara on the Lake" to "Niagara". Both processed (6 rows).
- Pay: BVD fuel codes TA, TF, DF; pump price is retail x quantity; a unit number counts if one truck held it that day.
- `/payroll` shows Trip numbers, miles, hours, POD PDFs, fuel with invoice PDF, tolls, and a Print button (printing itself not tested).
- Fleet: opening a row shows the full edit form inline.
- Draft run 3, 2026-12-03 to 12-07. Blair deductions USD 2172.29, CAD 524.43.

Open: earlier manual fuel samples (55, 57, 58) are deducted alongside the invoice lines; CAD line 2026-12-03 (401.32) matches no truck because Demo's truck record starts 12-04; scale charge 14.75 is shown, not deducted.

## 1. Isolated environment

`tools/foundation_env.sh up` / `down`. Containers `f01-db` (volume `f01-pgdata`) and `f01-api` (this folder, read-only) on network `f01-net`; API on `127.0.0.1:8100` only; company slug `pytest` (request with `Host: pytest.truckerp.me`). Schema built from empty: tenant revision `au02_audit_no_truncate`, 94 tables. Secrets are newly generated in `~/f01/` (not in Git). Owner login: `~/f01/admin.env`, created by `tools/foundation_admin.py`. The demo company, running app and production data were not touched. The server has 1.9 GB RAM, so builds and heavy runs need care.

**Checked by running:** login; list loads, trips, trucks, people roster, terminals (all empty). Nothing else has been exercised.

## 2. The scenario

| Participant | Role |
|---|---|
| Driver A | company employee, city driver |
| Driver B | incorporated owner-operator, long haul |
| Truck 1 / Truck 2 | company / Driver B |
| Trailer 1, Trailer 2 | — |
| Dispatch | assigns, records, reviews POD |

| Trip (order) | Load | Driver | Movement |
|---|---|---|---|
| 1 | L1 Toronto → Boston | A | Toronto pickup → yard, drop |
| 2 | L1 | B | yard → Boston, deliver, POD |
| 3 | L2 Albany → Toronto | B | empty Boston → Albany (on this Trip), pickup, → yard, drop |
| 4 | L2 | A | next morning: yard → final delivery, POD |

Trip numbers are issued by the system. Assignments happen one after another, so this scenario does not need the several-planned-legs change (Loads MASTER §4).

## 3. What exists (from code and docs; not yet exercised)

| Link | Exists | Missing or weak |
|---|---|---|
| Onboarding → People | invite link (returned even without email), applicant form, approve / HR approve, compensation setup | offer, signed agreement and tax-form stages; owner-operator deduction agreement; approve check screen |
| Pay terms | `payees` (with `incorporation_name`), `compensation_profiles` (per mile loaded/empty, hourly, percent) | deduction terms; detention and stop pay; third driver type |
| Fleet | trucks, trailers, ownership with owner-operator check | permanent truck for highway driver (no screen) |
| Fuel cards | assignment table | **no code found that creates an assignment** |
| Load Parser | draft, parse, review, create | **needs an AI parser key in this environment** |
| Dispatch → Trips | assign driver, truck, trailer; Trip numbers | queue is on Dashboard, not Dispatch screen |
| Custody, yard | accept, handoff, take, final delivery | **no screen creates a yard**; trailer required |
| Arrived / Departed | stop events; server accepts actual time | no screen sends the time; no correction |
| POD | upload, review | approval does not release anything |
| Mileage | typed `loads.miles` only | **no per-Trip loaded/empty miles; no Google integration** |
| Fuel | BVD / Nationwide import, manual entry, owner responsibility | link to Trip |
| Tolls | CSV / PDF upload, manual entry | toll processing leaves truck empty; no Payroll handoff |
| Payroll | nothing beyond the two pay-term tables | **pay run, statements, deductions: all to build** |
| Permissions | switch off by default | not part of this scenario |

Known issues that will show in the walk-through: a delivered Load returns to the Unassigned list (`DISP-INV-002`).

## 4. Proposed implementation scope (needs approval)

1. Run the existing chain as it is, from Onboarding to POD, and record every break.
2. Small gaps for the chain: create the yard; fuel card assignment; enter actual event time; keep delivered Loads out of Unassigned; one simple Dispatch screen over the existing services.
3. Mileage per Trip, loaded and empty, with its source marked (Google, or manually supplied).
4. Fuel and toll transactions linked to truck, owner and Trip.
5. Basic pay run: pay lines that point to Trip, miles or hours, fuel, toll and agreed deductions; two statements. No payment is made.
6. Walk the scenario end to end in the browser and save evidence.

Out of scope: owner's section 12 list.

## 5. Needed from the owner

| # | Need | Why |
|---|---|---|
| 1 | Driver A pay: **hourly (dispatch clock) or per mile?** (earlier: city drivers work on hours; later: company drivers work on miles) | decides pay terms and whether a clock is built |
| 2 | Rates: A's rate; B's per-mile loaded/empty or commission %; pay frequency and hold; which deductions B pays (fuel discount option, tolls, others) | Payroll may not invent them |
| 3 | AI key for the Load Parser in this environment (to be placed in `~/f01/env` by the owner) | real parsing; production secrets are not copied |
| 4 | Geoapify key (MASTER §0.8A), or approval to use clearly marked typed miles | mileage |
| 5 | Two rate confirmations, a fuel statement and toll statement (real or approved samples); the final delivery address of L2 | realistic input |
| 6 | Owner-operator is paid after the company is paid: may the scenario record a **simulated** broker payment so B's statement can be produced? | Billing is not built |

## 6. Limits

No screenshots yet: the web app is not yet served from this environment. The demo admin password is not available to this session, so a new login was made in the isolated environment.

## 7. Owner's original instruction
Owner's own line, verbatim:

> use your admin cred for this make it as real as posible

Pasted instruction, verbatim:

````markdown
# TruckERP — Foundation Scenario 01: Complete Operational Chain

We are changing our approach.

Instead of trying to solve every possible Dispatch scenario at once, we will establish one complete, working, realistic trucking business scenario from Onboarding through Payroll.

## Original owner instruction

> i have an idea make it very simple add two truck two trailers two drivers one company one OO we set the rules on real onboarding for those two drivers and the we we parse a load and make sure it lands on dispatch screen disoatch assign a load to both driver one goes pickup from toronto to yard and OO takes it to boston then boston driver picks up a load in Albany NY and brings it to yard in the orning city driver delivers the load POD is envolved it it
> and on the way OO fills the tank with company fuel card so as company driver get some fuel we also parse Tolls on 1 90 and bridge crossing once all is done then we run a very basic payrun our system assumes it did a mile calculation based on google miles it lands at payroll payroll runs it and we see the statment how this was done once this is esatblised i think we have our foundation he can creat a UI on didpatch side which ever way it thinks fit this is the foundation and chain then we can build on it like driver breakdown how we split how we ad a second loasd then keep going one senerio from our book one at a time for this we can have a seprate branch reason i am asking second branch because we have so much logic already in dispatch we dont want to loose that

## 1. Preserve existing TruckERP

Create a separate Git branch for this work.

Suggested branch:

`foundation/scenario-01`

Record the exact starting commit.

Do not overwrite, delete or replace the existing Dispatch implementation unnecessarily.

Read and reuse existing working services, tables, relationships, business rules and UI components wherever possible.

The objective is integration and a working foundation, not another rewrite.

Do not merge this branch into main without owner approval.

Use an isolated development database and environment. Do not modify production data or interfere with the existing running application.

## 2. Read the business definition and existing investigation

Read:

- `docs/load_trip/Loaddefination.md`
- `docs/load_trip/MASTER.md`
- `docs/reports/ec2/2026-12-04-agy-dispatch-ecosystem-investigation.md`
- The relevant People, Onboarding, Fleet, Load Parser, Fuel, Tolls, Payroll and RBAC documentation.
- The Six Golden Rules.

The investigation findings remain valuable. Do not discard them, but do not attempt to remediate every finding in this scenario.

## 3. Create realistic company resources

Create two drivers:

- Driver A: company employee and city driver.
- Driver B: incorporated owner-operator and long-haul driver.

Create:

- Two trucks: one company-owned and one owner-operator-owned.
- Two trailers.
- Company fuel card arrangements for the applicable drivers.

Use the actual onboarding workflow to establish both drivers, their employment arrangements, compensation terms, applicable deductions and final approval.

Do not bypass onboarding by inserting artificial payroll profiles or hard-coded driver rates.

The owner will establish the actual compensation terms. Do not invent binding compensation or deduction policies.

## 4. Outbound Load — Toronto to Boston

1. Receive a rate confirmation.
2. Parse it through the actual Load Parser.
3. Review and create the Load.
4. Confirm that it appears on the Dispatch screen.
5. Assign Driver A to pick up the freight in Toronto.
6. Driver A picks up the freight and brings it to the company yard.
7. Driver A drops the loaded trailer at the yard.
8. Driver A completes his operational work.
9. Dispatch assigns Driver B to transport the freight to Boston.
10. Driver B collects the freight from the yard.
11. Driver B transports the freight to Boston.
12. Driver B delivers the freight.
13. Receive, attach and review the POD.

Throughout the journey, there is one original commercial Load.

Preserve the operational history and responsibility of each driver.

## 5. Return Load — Albany, NY to Toronto

1. Receive and parse the return rate confirmation.
2. Create the second commercial Load.
3. Dispatch assigns Driver B.
4. Account for Driver B's movement from Boston to Albany.
5. Driver B picks up the return freight in Albany.
6. Driver B transports it to the Toronto company yard.
7. Driver B drops the loaded trailer and completes his work.
8. The following morning, Dispatch assigns Driver A.
9. Driver A collects the freight from the yard.
10. Driver A completes the final delivery.
11. Receive, attach and review the second POD.

The commercial Load identity must remain unchanged through both operational movements.

## 6. Dispatch UI

You may create or adapt a simple Dispatch UI that supports this complete scenario.

The owner is giving flexibility over the UI arrangement for this foundation exercise.

Do not spend excessive time on visual design or implementing every future Dispatch feature.

Dispatch must be able to:

- See the Loads.
- Assign drivers and applicable equipment.
- Record arrival, pickup and departure.
- Track freight movement.
- Record yard handoffs.
- Assign onward transportation.
- Record final delivery.
- Attach and review PODs.

Keep the workflow simple.

Arrived and Departed are sufficient for the initial facility monitoring workflow.

## 7. Mileage

Establish mileage for the operational work performed by each driver.

Use Google route mileage as the intended source for this scenario.

If the integration is unavailable, clearly identify any demonstration mileage as simulated or manually supplied. Never represent fabricated mileage as actual Google API results.

Distinguish loaded and applicable empty movements.

Mileage must be traceable to operational records and available to Payroll.

## 8. Fuel

During this scenario:

- The owner-operator purchases fuel using a company-issued fuel card.
- The company driver also purchases fuel.

Use the actual Fuel module and its existing ingestion or parsing workflow.

Establish how each fuel transaction is associated with the correct truck, applicable owner and operational context.

Payroll must consume eligible approved transactions according to the applicable compensation and deduction terms.

Do not automatically deduct company fuel from the company driver's compensation.

Do not duplicate Fuel records in Payroll.

## 9. Tolls and bridge crossings

Include realistic toll transactions for Interstate 90 and applicable international bridge crossings.

Use the existing Toll module and parsing workflow.

Preserve original transaction information, applicable equipment associations and approval records.

Any Payroll deductions must follow the approved terms.

Do not create hard-coded toll deduction rules simply to make the demonstration succeed.

## 10. Basic Payroll run

Once the operational work and applicable approvals are complete, run one basic pay run in the isolated environment.

Produce:

- A company-driver pay statement.
- An owner-operator settlement statement.

Show how every amount was calculated.

The statements must trace applicable compensation, mileage, fuel, tolls, deductions and adjustments to their authoritative source records.

Payroll executes the approved compensation arrangements. It does not invent employment terms or operational data.

No actual payment or external financial transaction is authorized.

## 11. Foundation acceptance

This scenario is successful when we can follow the entire business chain:

Onboarding → People → Fleet → Load Parser → Dispatch → Trips → Freight custody → Yard handoff → Onward transportation → Delivery → POD → Mileage → Fuel and Tolls → Payroll → Pay statements.

We must be able to inspect both original Loads and understand their complete operational history.

We must be able to inspect each driver's statement and understand exactly how it was produced.

The workflow must be demonstrated through the application, not merely declared working because code exists.

Save evidence, screenshots where available, calculations and identified limitations.

## 12. Scope control

Do not attempt to solve every trucking scenario now.

Leave the following for subsequent foundation scenarios:

- Truck breakdown.
- Driver replacement during transportation.
- Complex freight splitting.
- Multiple Loads on one Trip.
- Team-driver compensation.
- Rejected deliveries.
- Advanced Dispatch features.

Once Scenario 01 works, we will introduce one additional real trucking scenario at a time and build on the established foundation.

Each new scenario must preserve the functionality established by previous scenarios.

## 13. Documentation and progress

Create a scenario document:

`docs/load_trip/FOUNDATION_SCENARIO_01.md`

Preserve the owner's original instruction, the scenario, business participants, dependencies, approved compensation terms, required implementation work, actual results and outstanding limitations.

Maintain progress in Git so another agent can continue if necessary.

Keep the existing investigation report unchanged.

First establish the branch, isolated environment, existing functionality and missing dependencies. Present the initial scenario setup and implementation scope before making broad application changes.

The goal is a working trucking business chain, not another enormous collection of theoretical rules.
````

## Currency is ISO everywhere (owner 2026-12-05; instruction files on `main`)

Release `ea062594` (api and nginx). Rollback images `rollback-before-cur01`; dump `~/f01/tenant_demo_before_cur01.dump`. Tenant revision `cur01_currency_iso` applied to `tenant_demo` (downgrade drops the five checks only).

- One mapping: `fuel_provider_profiles.json` (profile version 2026-12-05). BVD units: CN litres, US gallons.
- Rows changed by `cur01`: 46 fuel controls US to USD; 35 fuel controls with no raw value flagged for review; BVD quantity unit set on 2 CAD and 35 USD transactions. Toll, manual-stage and pay-line currencies: 0 changed.
- Raw source columns (`currency_raw`, `fuel_bvd.cur`, `fuel_nationwide.currency`, stage rows) are unchanged and have no check.
- **Open (finding 22):** toll PDF import still stores no currency. WVPA statement `359238_AccountMonthlyStatement_20230403165823557.PDF` prints `$` only: no `USD`, `CAD` or "currency" text. Owner decides.
- Open: toll samples 1 and 2 have no currency and nothing to backfill from.
- Demo screens: both BVD samples re-uploaded and refused as already processed (409); Fuel list, processed statements and draft run 3 show CAD / USD. The full-detail statement table shows QTY without a unit.

## Scenario 01 reset (rewind): plan awaiting owner OK (2026-12-05)

No dump exists from before dispatching, so the start state must be made once with `tools/scenario01_rewind_to_start.sql`. Rehearsed on a throwaway copy of `tenant_demo`; **not run on Demo**.

- Removed: 4 trips, 4 trip loads, 4 stop actions, 8 custody events, 2 attachments, 2 PODs, 2 POD reviews, 3 miles, 2 hours, 3 pay runs (6 statements, 25 lines), all fuel (7 batches incl. invoice 838710, 52 transactions, 92 controls, 169 BVD rows, 6 manual stages), all tolls (4 batches, 4 transactions, 4 manual stages).
- Changed: custody fields on loads and arrived/departed on stops cleared.
- Kept: 5 loads (3 never dispatched), people, compensation, trucks, trailers, terminal, `audit_events` (append-only), counters.
- Demo has no fuel card records (`fuel_card_account_assignments` is empty).
- Files: POD files of loads 132, 133 and the BVD PDFs of 990101, 990102, 838710 go with their records.

### Done on Demo (2026-12-05, owner OK)

- Rewind run once (invoice 838710 removed too); five POD/BVD files deleted. No backups kept (owner: dev box).
- Baseline: `/home/admin/f01/scenario01_baseline.dump`, `.manifest`, `.files`; head `cur01_currency_iso`.
- Reset: `tools/scenario01_reset.sh` (type `RESET-SCENARIO-01`), about 57 s. New baseline: `--save-baseline`.
- It keeps no copy of the current state (replaces item "saves the CURRENT state first").
- Proof: reset twice, 5 loads unassigned and counts equal the manifest; assigned Dec-26-0004 (DM10027); reset again.
- Not exercised: a baseline older than the code (migration step) and removal of files uploaded after the baseline.

## Reset changed: keep fuel and tolls (owner 2026-12-05). Replaces the snapshot restore above

- `tools/scenario01_reset.sh` now only deletes dispatch and pay entries (`tools/scenario01_reset.sql`), about 5 s. No dump, no restore; the old `~/f01/scenario01_baseline.*` files are no longer used.
- Fuel and toll imports are kept and the script fails if their row counts change.
- Truck 201 plate changed on Fleet to `PB48591` (Payroll matches tolls by current plate).
- BVD 990101 and 990102 parsed once on Demo and kept (all reconciliation checks PASS or INFO).
- Run twice on Demo after assigning `Dec-26-0004`: trips cleared, 6 fuel transactions kept.
- Waiting for the owner's toll bill. Truck ownership history starts 2026-12-04: earlier-dated rows are not linked.

## NY Tolls by Mail bill is read by the app (owner 2026-12-05, "hyderate the tolls")

- Parser `app/services/toll_ny_tolls_by_mail_pdf.py` (digital PDF only), tenant revision `tl01_ny_tolls_profile`, api release `e3cca293`, rollback images `rollback-before-tl01`.
- Uploaded on Tolls as E-ZPass and processed: `TOLLS_BY_MAIL_SCENARIO01_USD.pdf`, 28 rows, USD 187.65, 27 with plate PB48591. Kept by the reset.
- Not rows: $5.00 late fee and $192.65 past due (kept in metadata).
- Open (owner): the $2.00 admin surcharge row has no plate, so Payroll does not charge it to the owner operator.

## Full chain on Demo after the reset (2026-12-05)

- Repeat: `tools/scenario01_reset.sh`, then `scenario/run_chain.sh` (DM10034 to DM10037, draft pay run 4, 2026-12-04 to 12-14, left on Demo).
- Alex: 125.00. Blair: 1464.00 earnings (currency not recorded), USD 1184.30 fuel deductions, 27 tolls (USD 185.65) listed and not deducted: who pays tolls is not recorded at hiring. Settlement blocked.
- Found: a completed Trip offers no Drop trailer button, so a trailer left hooked blocks the next assignment (409; the Trip is still created as planned).

## Hiring review page follows the owner reference design (2026-12-05)

Released `2580bef0` (nginx only, no migration), rollback image `trucking_erp-truckerp-nginx:rollback-before-design`; health ok. Steps numbered 4 Documents, 5 Agreements, 6 Compensation.

## Segmented: draft-approved applications go to HR (2026-12-05)

Gill (#131) and Carter (#130) were application-approved in Combined, then the company was Segmented: not in People -> New hire and no compensation screen. Released `be9f21ff` (api only, no migration), rollback image `trucking_erp-truckerp-api:rollback-before-newhire`. The applications list moves such rows to the HR queue when it is next loaded.

## Segmented New hire uses the Combined hiring screen (2026-12-05)

Released `804d0223` (nginx only), rollback image `trucking_erp-truckerp-nginx:rollback-before-newhire-screen`. New hire has one Open button; the three old setup panels and the list Approve are removed there.
