# Owner instructions — index and live status

Every instruction the owner gives is saved here verbatim, one file per instruction, BEFORE work starts.
A new session reads this index first. The final report must account for every numbered item of every OPEN instruction here
(DONE / PARTIAL / NOT DONE, with file + test + commit).

| Instruction file | Rows | Status |
|---|---|---|
| 2026-11-18-rows19-20-fail-closed-gate.md | 19, 20 | PARTIAL 2026-11-19 (e51365f6). Items 1-6 DONE (gate fail-closed, PUBLIC_ROUTES, unbound method, unresolved tenant, coverage guard, owner_required report, demo checks 22/22). Item 7 NOT DONE: stopped, see report 2026-11-19-1740. Switch is OFF again. Open owner decisions are in that report. |
| 2026-11-20-company-setup-public.md | - | DONE in code 2026-11-20 (not deployed to demo; live check pending a rebuild you approve). |
| 2026-11-20-company-setup-finish-and-public-followups.md | - | PARTIAL 2026-11-20: A, B, C1-C2 and 2 of 3 live checks DONE; live check "Owner opens /company-setup and Saves" NOT DONE (needs the owner's browser). |
| 2026-11-20-company-setup-page-opens-incognito.md | - | DONE in code and deployed 2026-11-20 (follow-up: "Loading session" stuck fixed in useMe.tsx); browser check by owner pending |
| 2026-11-20-company-setup-loading-session.md | - | DONE in code and deployed 2026-11-20; owner to confirm in browser |
| 2026-11-20-rbac-wiring-pod-hire-audit.md | RBAC | DONE 2026-11-20 except: hire_packets prospective rows (none exist, see commit message); route kind for hire packets is admin, not read. UI checks not done (no browser). |
| 2026-11-20-onboarding-people-hard-rule.md | people, onboarding | PARTIAL 2026-11-20: docs DONE; code (a) no early Person + role_required, (b) Combined one-click, (c) Segmented screening + People New hire + HR approve + Onboarding History tab DONE and deployed. NOT DONE: compensation display (bug), deductions and assets at the HR step, demo Person 5 correction (owner: not yet). |
| 2026-11-21-database-architecture-cleanup.md | db architecture | PARTIAL 2026-11-21: phases 1, 2, 3, 5 (items 2-7, 9) DONE in code; phase 4 provisioning unified + tested; BLOCKED on Platform from-empty (needs owner decision: baseline); main integration is a fast-forward awaiting approval. See terminal report. |
| 2026-11-21-platform-foundation-finish.md | db architecture | SUPERSEDED by 2026-11-21-database-alignment-revised.md (same day) |
| 2026-11-21-database-alignment-revised.md | db architecture | SUPERSEDED in direction by 2026-11-21-db-clean-rebuild-plan-approval.md (was: supersedes the two earlier 2026-11-21 database instructions where they differ: no rewriting applied history, no stamp for fresh installs) |
| 2026-11-21-db-clean-rebuild-plan-approval.md | db architecture | PARTIAL 2026-11-21 on db-alignment: baseline, models=migrations, broker seed, per-company policy seeding, provisioning retry, first-signup E2E, backups DONE and tested on disposable DBs. NOT DONE: step 6 (reset real DBs + rebuild API), by owner rule only after review of the proof. |
| 2026-11-21-tenant-baseline-and-payroll-removal.md | db architecture | DONE in code 2026-11-21 on db-alignment (items 1-4, tested on disposable DBs); step 6 (reset real DBs + API rebuild) still NOT approved and NOT done |
| 2026-11-21-payroll-finish-director-quick-proof.md | db architecture, people | DONE in code 2026-11-21 on db-alignment (items 1-3; quick proof passed on disposable DBs); step 6 NOT approved, NOT done |
| 2026-11-21-merge-db-alignment-mainline.md | db architecture | DONE 2026-11-21: db-alignment merged with origin/people-slice-1; people-slice-1 and main fast-forwarded to 3eb2fce5 (owner 'go') |
| 2026-12-01-driver-is-a-role-and-no-branches.md | rules | DONE 2026-12-01: GR-6 added to GOLDEN_RULES.md, GPTMASTER.md, AGENTS.md, CLAUDE.md, every module MASTER and the docs index; branch rule changed to main-only in AGENTS.md, CLAUDE.md and .cursor/rules. Renaming existing `driver…` names in code: NOT started (report-only, rename sheet). |
| 2026-12-01-gr6-driver-role-plan.md | people, payroll, onboarding, hr | DONE 2026-12-02 (investigation + plan only; no code/schema/data changes). Items 1-5 DONE in docs/reports/ec2/2026-12-01-gr6-driver-role-plan.md. Open: owner questions Q1-Q9 in that report; no fix slice started. |
| 2026-12-02-gr6-plan-owner-answers.md | people/HR, GR-6 | DECIDED 2026-12-02: answers to GR-6 plan Q1-Q8 recorded in docs/people/MASTER.md §1A and GR-2. Implementation NOT started (order: AGY fixes + GR-6 names, then tables, then Payroll). |
| 2026-12-02-good-base-work-order.md | AGY P1 + GR-6 | OPEN 2026-12-02: 11-item Step 1 list, one item at a time, basic tests only; status per item inside the file. |
| 2026-12-03-item1-audit-writer.md | AGY P1-09 | DONE 2026-12-03 (9df3e4fa): changes 1-2 and both new tests pass on demo. Issue 26 file: 1 updated test passes; the other updated one is NOT verified (9 tests in that file fail at create_load). |
| 2026-12-03-item1b-audit-flush-issue26.md | AGY P1-09 follow-up | DONE 2026-12-03 (859ca2b3, d235a4ac): Parts A and B; 22 pass, 1 xfail per owner decision. |
| 2026-12-03-item1b-customer-rate-decision.md | 1b, loads | DONE 2026-12-03 (d235a4ac): xfail added, 1b closed, work-order item 12 added (OPEN, app code not changed). |
| 2026-12-03-item2-one-audit-trail.md | AGY P1-10 | DONE 2026-12-03 (1e9ba658, f7276c03): au01 applied on demo; see follow-up row. |
| 2026-12-03-item2-follow-up.md | AGY P1-10 | DONE 2026-12-03 (f7276c03): (1) preflight fixed, au01 applied, refused test passes; (2) amounts no longer stored by the compensation correction, work-order item 14 added; (a) cause reported (f8341211, not this item); (b) approval test added. |
| 2026-12-03-item2-fuel-option-audit.md | AGY P1-10 | DONE 2026-12-03 (dca55d90): discount values not recorded; item 14 scope extended; item 15 added. |
| 2026-12-03-item3-database-safety.md | AGY P1-11, P1-12 | DONE 2026-12-03 (2780a4c5): Parts A-D and basic tests; applied on demo. 19 failures + 1 error in the wider demo run are in files this item did not change. |
| 2026-12-03-item3-answers.md | item 3 Q1-Q4 | DONE 2026-12-03 (2780a4c5). |
| 2026-12-03-item3-accepted-repair-tests.md | work-order item 15 | DONE 2026-12-03: item 15 renamed and files listed; standing rules: do not run those files on demo until item 15 is done; basic tests only; never change demo data directly without asking. |
| 2026-12-02-compensation-modes-and-effective-date.md | compensation, people/HR | DONE 2026-12-02 (docs only): items 1-3 in Payroll MASTER §3A, People MASTER, compensation mockup decision log; items 4-8 (three driver types) in People MASTER §1A item 2, Onboarding MASTER §1.9, Payroll MASTER §3A, mockup decision log. Items 9-12: Payroll MASTER §3E/§3G, compensation mockup rebuilt to three pay setups, no duplicate application fields. Items 13-17: hiring stages in Onboarding MASTER §1.0, Payroll MASTER §3E/§3F, mockup updated. Approve check conflict decided 2026-12-03 (b9c8f6e). Items 18-19 (GPT review, owner agreed): Onboarding MASTER §1.0, Payroll MASTER §3A/§3B/§3F, mockup. Code NOT changed. |
| 2026-12-03-item4-approved-compensation.md | AGY P1-04 | DONE 2026-12-03 (e60f24ee): route guarded; UI already hid Save after approval; two new tests pass. |
| 2026-12-03-item5-no-default-pay-frequency.md | AGY P1-06 | DONE 2026-12-03 (7015f0a7): changes 1-5, new tests and migration test pass; pf01 on demo. test_people_workspace_compensation.py updated but not run. |
| 2026-12-03-item6-hiring-edge-cases.md | AGY P1-07 | DONE 2026-12-03 (50744d40): Parts A-C, owner rules in Onboarding MASTER; see answers row. |
| 2026-12-03-item6-answers.md | item 6; test safety on demo | DONE 2026-12-03 (50744d40). Standing rule: read a test file before running it on demo; if it commits and deletes real rows, ask. |
| 2026-12-03-item6-accepted-test-rows.md | test safety on demo | DONE 2026-12-03: test_audit_one_trail.py passed. Standing rule: test-marked audit rows on demo are fine; deletes or lasting real data need the owner first. |
| 2026-12-03-test-marked-audit-rows.md | test safety on demo | DONE 2026-12-03: test_audit_one_trail.py rows are TEST-marked (5 pass). Standing rule: every audit row a test leaves on demo is visibly test-marked. |
| 2026-12-03-item7-close-work-details-route.md | AGY P1-02 | DONE 2026-12-03 (20c72a02). |
| 2026-12-03-item7-followup-readonly-panel.md | item 7 follow-up | DONE 2026-12-03. |
| 2026-12-03-item8a-approve-check-backend.md | GR-6 A10, A11 | PARTIAL 2026-12-03 (015ac5a3): built and live; owner questions in the work order. |
| 2026-12-03-item8a-compensation-must-fix.md | item 8a | DONE 2026-12-03 (b9c8f6e7). |
| 2026-12-03-item9-truck-owner-is-owner-operator.md | GR-6 A13 | DONE 2026-12-03 (22f07ad3). Owner answered: keep 422, change only the message. |
| 2026-12-03-item10-fuel-owner-person-and-names.md | GR-6 A5-A7, C1, C5 | DONE 2026-12-03 (a162a2ee). |
| 2026-12-03-item16-lock-and-truncate.md | P1-04, P1-10 | DONE 2026-12-03 (73179c7b). |
| 2026-12-03-item12-customer-rate-required.md | Item 12; owner rule 2026-12-02 | DONE 2026-12-03 (ce735e57, 985919fd); Load Inbox path excluded by owner. |
| 2026-12-03-item13-login-guard-audit.md | Item 13 | DONE 2026-12-03 (1b9eac40). |
| 2026-12-04-dispatch-investigation.md | dispatch (report only) | PARTIAL 2026-12-04: sections 1-7 reported; screenshots NOT DONE (owner: none for now); rest in part2. |
| 2026-12-04-dispatch-investigation-part2.md | dispatch (report only) | DONE 2026-12-04: sections 8-10 and rename-sheet rows (docs/reports/ec2/2026-12-04-dispatch-investigation.md). Q2-Q6 await owner; Q7 on hold. |
| 2026-12-04-agy-dispatch-ecosystem-investigation.md | dispatch ecosystem (report only) | DONE 2026-12-04 (report only): all 30 report sections written (AGY Phase 1, Claude the rest). Static only; instruction sections 4, 6, 18, 20, 23-26 PARTIAL (report §30). Owner decisions in report §28. |
| 2026-12-04-load-entry-and-rate-decisions.md | loads (business discussion) | DONE 2026-12-04 (docs only): recorded in Loads MASTER §0.5, TODO and the dispatch ecosystem report. Code NOT changed. |
| 2026-12-04-highway-and-city-driver-trucks.md | dispatch, equipment (business rule) | DONE 2026-12-04 (docs only): recorded in Loads MASTER §10. Code NOT changed. |
| 2026-12-04-truck-at-onboarding-and-city-check-out.md | dispatch, equipment, onboarding (business rule) | DONE 2026-12-04 (docs only): recorded in Loads MASTER §10. Code NOT changed. |
| 2026-12-04-trailer-assigned-later.md | dispatch (business rule) | DONE 2026-12-04 (docs only): recorded in Loads MASTER §10. Code NOT changed. |
| 2026-12-04-friday-city-pickup-then-highway.md | dispatch (business scenario) | RECORDED 2026-12-04 (docs only): noted in Loads MASTER §4. The §4 rule itself is NOT changed; awaiting owner approval. |
| 2026-12-04-planning-ahead-unlock-and-trip-legs.md | dispatch (business rule) | DONE 2026-12-04 (docs only): Loads MASTER §4 unlocked and Trip legs rule added. Code NOT changed (still allows one planned Trip). |
| 2026-12-04-each-leg-is-a-trip.md | dispatch (business rule) | DONE 2026-12-04 (docs only): Add-leg rules in Loads MASTER §4. Code NOT changed. |
| 2026-12-04-empty-miles-example.md | dispatch, payroll (business example) | DONE 2026-12-04: answered, see next row. |
| 2026-12-04-empty-miles-on-next-trip.md | dispatch, payroll (business rule) | DONE 2026-12-04 (docs only): Loads MASTER §4. Code NOT changed. |
| 2026-12-04-dispatch-clock-eld-for-audit.md | dispatch, payroll (business rule) | DONE 2026-12-04 (docs only): Payroll MASTER hours source and Loads MASTER §10. Code NOT changed. |
| 2026-12-04-dispatch-sorts-out-and-overrides.md | dispatch (business rule) | DONE 2026-12-04 (docs only): added to Loads MASTER §0.7. Code NOT changed. |
| 2026-12-04-arrived-departed-at-dock.md | dispatch (business rule) | DONE 2026-12-04 (docs only): Loads MASTER §11. Code NOT changed (owner: no code changes yet). |
| 2026-12-04-pod-and-pay.md | payroll (business rule) | DONE 2026-12-04 (docs only): Payroll MASTER. Code NOT changed (Payroll not built). |
| 2026-12-04-pay-rules-and-dispatch-focus.md | payroll (business rule); discussion scope | DONE 2026-12-04 (docs only): Payroll MASTER. Current subject: Dispatch (freight movement, logic, custody), not compensation or HR. |
| 2026-12-04-freight-after-pickup.md | dispatch, custody (business rule) | DONE 2026-12-04 (docs only): Loads MASTER §12. Open: where freight awaiting another driver appears. Code NOT changed. |
| 2026-12-04-basic-load-chain.md | loads, dispatch (business foundation) | DONE 2026-12-04 (docs only): Loads MASTER §1. UI questions parked (Unassigned/Onward display). Code NOT changed. |
| 2026-12-04-pod-and-downstream.md | loads, dispatch, downstream (business rule) | DONE 2026-12-04 (docs only): Loads MASTER §11. Code NOT changed. |
| 2026-12-04-foundation-scenario-01.md | foundation scenario: onboarding to payroll | OPEN 2026-12-04: work on branch `foundation/scenario-01` (not merged to main without owner approval). Progress: docs/load_trip/FOUNDATION_SCENARIO_01.md on that branch. |
| 2026-12-04-payroll-validates-scenario-01.md | foundation scenario (acceptance rule) | OPEN 2026-12-04: recorded in FOUNDATION_SCENARIO_01.md on branch `foundation/scenario-01`. |
| 2026-12-04-scenario-01-real-end-to-end.md | foundation scenario (how it must be run) | OPEN 2026-12-04: see FOUNDATION_SCENARIO_01.md on branch `foundation/scenario-01`. |
| 2026-12-04-scenario-01-on-demo.md | foundation scenario (where it runs) | OPEN 2026-12-04: waiting for the demo admin login. |
| 2026-12-04-demo-is-the-scenario-account.md | foundation scenario (demo rules) | OPEN 2026-12-04: waiting for the demo admin login in ~/f01/demo_admin.json. |
| 2026-12-04-scenario-01-samples-approved.md | foundation scenario (samples) | OPEN 2026-12-04. |
| 2026-12-04-scenario-01-deployment-approved.md | foundation scenario (deploy + items 1-7) | OPEN 2026-12-04. |
| 2026-12-04-scenario-01-standing-deploy-and-pay-basis.md | foundation scenario (standing deploy approval, pay basis) | PARTIAL 2026-12-04: deployed, four Trips, PODs, sample fuel and tolls done; mileage and Payroll await schema approval (FOUNDATION_SCENARIO_01.md on the branch). |
| 2026-12-04-scenario-01-schema-approved.md | foundation scenario (migrations approved: miles, hours, POD review, pay runs) | PARTIAL 2026-12-04: built, deployed (branch 1729c551), draft pay run 1 on Demo; open: actual pay terms, currency, toll payer, company-payment record. |
| 2026-12-04-scenario-01-realistic-records-and-demo-user.md | foundation scenario (fill all fields, realistic values; run as the named Demo user) | PARTIAL 2026-12-04: new miles, hours, POD review entered as that user, kept marked as Demo samples; earlier sample fuel/toll rows with blank fields not changed. |
| 2026-12-04-scenario-01-currency-per-currency.md | foundation scenario (currency per currency: BVD, manual toll/fuel, totals, OO discount report) | PARTIAL 2026-12-04: items 2-4 done and on Demo (branch 7504ed61, image b8e20ee4); item 1 (mixed-currency BVD) closed by the owner: BVD issues one invoice per currency, no mixed-file work. |
| 2026-12-04-scenario-01-bvd-upload-mini-payroll.md | foundation scenario (uploaded BVD invoice into Payroll; mini payroll view) | DONE 2026-12-04 (branch dfbabeb6): both invoices processed, trucks renamed, mini payroll and inline Fleet edit on Demo; open points in FOUNDATION_SCENARIO_01.md. |
| 2026-12-05-fuel-parser-currency-contracts.md | fuel parser contracts (item 5 + BVD units) | DONE 2026-12-05 (branch foundation/scenario-01, release ea062594, with the next row). |
| 2026-12-05-currency-iso-everywhere.md | currency ISO everywhere (items 1-4, proof, release) | PARTIAL 2026-12-05 (ea062594, cur01 on Demo): item 1 toll PDF stopped (file shows no currency); proof upload refused as duplicate; items 2-4 done. |
| 2026-12-05-hiring-stages-and-compensation-screen.md | onboarding hiring stages + Compensation step (mockup) | PARTIAL 2026-12-05 (foundation, on Demo): items 1, 2, 3, 5 done; 4 not built (owner: ignore for now); 6 done except signed PDF. Open: Mechanic application form not built, so no Mechanic run on Demo; Driver Inc./LLC final approval blocked (ID series, payday) |
| 2026-12-05-demo-data-looks-real.md | Demo data looks real, no TEST- names (CLAUDE.md, conftest, run_tests.sh) | DONE 2026-12-05 (main; same change on foundation/scenario-01) |
| 2026-12-05-real-reference-design.md | Compensation step reference design (pixel by pixel) | PARTIAL 2026-12-05 (foundation `2580bef0`, on Demo): owner "yes" to renumber 4/5/6 and match the look and layout of the paste, keeping current content. Not matched: NEW badge, "+ Add expense line" (not built), app top navigation, sidebar extras. Owner browser check pending. |
| 2026-12-06-owner-operator-pay-currency.md | payroll (business rule): owner-operator pay currency, conversion at payroll, driver pay in company currency | DONE 2026-12-06 (docs only): owner answered the questions (see 2026-12-06-owner-operator-pay-currency-answers.md); recorded in Payroll MASTER §3H. Code NOT changed. |
| 2026-12-06-owner-operator-pay-currency-answers.md | payroll, loads, tolls, fuel (business rules) | DONE 2026-12-06 (docs only): items 1-10 and gaps 1-2 in Payroll MASTER §3H (plus §1, §2, §3B, §3C, §3G), Load MASTER §0.5, Load Parser MASTER, Tolls MASTER §2, Fuel MASTER §3.C, TODO. Code NOT changed. |
| 2026-12-06-load-parser-currency-first.md | loads, load parser | OPEN 2026-12-06: plan given to the owner; code NOT changed. |
| 2026-12-06-consolidation-report-before-merge.md | repo, db, currency design | DONE 2026-12-06: report given; owner approved steps 1-4 (see 2026-12-06-consolidation-approved.md). |
| 2026-12-06-consolidation-approved.md | repo consolidation, tests | OPEN 2026-12-06: in progress. |
| 2026-12-06-functional-preservation-report.md | repo consolidation (functional review) | OPEN 2026-12-06: merge on hold; read-only functional comparison of base 3700edfa vs foundation. Supersedes the go-ahead in 2026-12-06-consolidation-approved.md for the merge until the owner reviews. |
| 2026-12-06-pre-merge-audit-stepfive-regression.md | repo consolidation (pre-merge checks) | PARTIAL 2026-12-06: 1 DONE on foundation (8905af41, not pushed); 2, 3, 4 verified (report); 5, 6 run on throwaway (2 foundation-only failures are stale tests); 7 kept. Findings in docs/reports/ec2/2026-12-06-consolidation-functional-preservation.md. Merge and deployment on hold. |
| 2026-12-06-smoke-tests-and-fixes.md | repo consolidation (smoke tests, is_sample removal, stale tests) | PARTIAL 2026-12-06: item 2 DONE (tl08 drops is_sample, foundation f128ac4a, pushed; not yet on Demo); item 3 DONE (both stale tests pass on a throwaway database); item 4 respected (nothing restored); item 5 kept. Item 1 (Demo smoke tests) NOT DONE: waiting for the owner on how test records are left on Demo. Not merged to main. Deployment scope reported separately. |
| 2026-12-06-merge-approved.md | repo consolidation | OPEN 2026-12-06: merge of foundation/scenario-01 into main in progress. |
