# Dispatch investigation — 2026-12-04 (report only)

Instruction: `docs/owner_instructions/2026-12-04-dispatch-investigation.md`. Code at `main` = `ac0238c7`. No code, schema, data or UI changed.

**Method and limits**
- Findings come from reading the code. Sections 1–7 and 9 were not executed; section 8 ran tests on a disposable database only. No write calls to any real database. "From code" below means exactly that.
- **Not verified:** whether the permission switch (`casbin_enforcement`) is on in the running API. Reading the live environment was blocked and not retried.
- **No screenshots:** the dev admin account has no password (recorded 2026-12-03), so I could not sign in. Owner: no password and no screenshots for now.
- Sections 8–10 added from the second instruction (`2026-12-04-dispatch-investigation-part2.md`).
- Demo today: 3 ready loads, 0 trips, **0 trucks, 0 trailers, 0 people with an active DRIVER role**. No assignment can be tried on demo as it stands.

## Most important findings

1. **A delivered load returns to the Unassigned queue.** Final delivery changes custody and membership but not `Load.status` (stays `ready`). The queue (`app/services/loads.py:971`) does not look at custody.
2. **Cancel Trip and Remove Load ignore custody.** `trips.py:2103` and `:881` close memberships even for an in-progress trip holding freight. §12 says a trip must not close with undelivered freight.
3. **A truck or trailer is only checked for existence** (`trips.py:574`). Inactive or out-of-service equipment can be assigned.
4. **Trip assignment is allowed for a person without an approved application.** §10 says "approved DRIVER application if any"; `person_assignment_block_reason` (`trips.py:553`) checks only ACTIVE, DRIVER role, termination date.
5. **Several assignment paths skip conflict checks or audit** (section 2).
6. **Some trip routes have no permission binding:** I found none in `app/authz/` for final-delivery, movement-plan, or the four stop routes. With the switch on, the gate refuses unbound routes.
7. **Loads can be added to a movement trip** (empty trailer, yard move, reposition). The no-load rule is checked only at create (`trips.py:88`), not at `:659`.
8. **Part of the owner target already exists:** driver, truck and trailer can be chosen on the parser/draft screen, and Create load then creates the Trip and its number.
9. **With the permission switch on, future movement plans and yard-drop instruction are refused for every user:** their routes use `require_pilot_capability` for `trips.records` / `trips.custody` (`routers/future_movement_plans.py:29-134`, `routers/loads.py:488`), which only allows `loads.records` pairs and raises 403 `capability_not_in_pilot` (`app/authz/enforce.py:135`). From code; not executed.

## 1. Screens

| Route / page | Shows | Actions | API | Menu |
|---|---|---|---|---|
| `/trips/container` classic (`TripContainerLegacyView`) | Trip tabs, trip list, focused trip, driver cards, member loads, mock messages | New trip (movement or empty freight), edit assignment, add/remove load, start, cancel, complete, custody, stops, POD, equipment confirm/drop/release. **No unassigned loads.** | `/trips*`, `/loads/{id}`, `/people-roster`, `/trucks`, `/trailers`, assignment hints | Dispatch → "Dispatch" and "Trip Container" (same URL, listed twice) |
| `/trips/container?dispatch_v31=1` | Drivers, inbound, loads with status filters, trips without a load, focused trip | New trip, focused-trip actions; yard trailers list is a placeholder | `/loads` (legacy statuses), `/trips`, `/people-roster`, `/future-movement-plans` | No (URL only) |
| `/trips` (`TripsListPage`) | Trip table | Search, open | `GET /trips` | Dispatch → Trips |
| `/trips/:id` (`TripWorkspacePage`) | One trip | Assignment, add/remove load, cancel, start, equipment confirm/drop/release | `/trips/{id}*` | Via lists |
| `/dispatch` (`DeprecatedDispatchPage`) | Board by legacy `Load.status` | I found no write calls | `GET /dispatch/board`, `/people-roster` | No |
| `/dashboard` (`DispatchHomeDashboard`) | Drivers, inbound, **unassigned loads with assign row**, planned trips and plans, POD placeholder | Assign & create trip | `/loads?dispatch_unassigned`, `POST /trips`, `PUT …/assignment` | Dashboard |
| `/dispatch/future-plans[/:id]` | Future movement plans | Edit, convert, cancel | `/future-movement-plans*` | No; linked from Dashboard rows |
| `/loads`, `/loads/:id` | Load list and Load page | "Create Planned Trip" (no driver); "Follow-up dispatch" when a trip is active; link to trip | `/loads`, `POST /trips`, future plans | Dispatch → Loads |
| `/loads/new`, `/loads/draft/:id` (parser) | Draft form, parsed RC, **Driver / Truck / Trailer selects** | Create load (promote), which creates a Trip if a driver is chosen | `/load-workspace-drafts*`, assignment hints | Via Loads |
| `/inbox`, `/intake` | Email intake | No assignment; counts use `ready`/`unassigned`/`dispatched` | `/loads` | Dispatch → Email, Intake |

## 2. Assignment and Trip-creating paths

"Conflicts" = Decision 10, committed overlap, trailer-on-another-trip, physical-hook mismatch (`trips.py:1396`). RBAC column = binding in code; live state unverified.

| Path | Callers | Writes | Eligibility | Conflicts | Audit | RBAC dependency |
|---|---|---|---|---|---|---|
| `POST /trips` → `create_planned_trip` (`trips.py:779`) | Classic "empty freight", v31, Load page, assign row, movement dialog | Trip + number, optional person/truck/trailer, TripLoads | Yes if person sent | **None** | **None** for freight; movement-plan audit for movement trips | dispatch pilot `trips.records/create` |
| `PUT /trips/{id}/assignment` (`trips.py:1803`) | Trip page, trip panel, assign row, movement dialog | Trip person/truck/trailer/status | Only when person changes | Yes, override with reason | Override: strict. Normal: best-effort, only if something changed | pilot `trips.assignment/manage` |
| Draft promote (`load_workspace_draft_promotion.py:91,133`) | Parser/draft screen "Create load" | Load, then Trip + TripLoad + assignment | Yes | Yes, but I found no override dialog on this screen; a conflict fails the whole create | With **driver only**, values do not change on the second step, so **no assignment audit** | `loads.records/create` only; no trip capability |
| `POST/PUT /future-movement-plans` (`future_movement_plans.py:331,413`) | Follow-up dialog, plans page | Plan person/truck/trailer, load reservations | Yes | None | None | `trips.records/create` |
| `POST …/{plan}/convert` (`:504`) | Same | Trip + number, assignment, TripLoads | Yes | Decision 10 and committed overlap, hard stop with no override; **trailer-peer and physical-hook checks skipped**; none if truck or trailer missing | **None** | `trips.records/create` |
| `POST /trips/{id}/loads` (`trips.py:867`) | Trip page, trip panel | TripLoad `planned` | Load must be `ready` | Membership and reservation rules | None | gate only (`trips.membership/manage`) |
| `…/loads/{id}/remove` (`trips.py:881`) | Trip page, panel | TripLoad `removed` | none; **no custody check** | n/a | None | gate only |
| `POST /trips/{id}/cancel` (`:2103`) | Trip page, classic | Trip `cancelled`, memberships removed | **no custody check** | n/a | **None** | gate only |
| execution-signal (`:2280`), complete (`:2151`) | Trip page, classic, v31 | Trip status | status gates | in-progress exclusivity on start | best-effort | gate only |
| accept / take / yard-handoff / final-delivery custody (`load_custody_transitions.py:291,768,417,668`) | `TripCustodyPanel` | Custody event, Load custody fields, TripLoad status, `active_trip_id` | trip and custody gates | n/a | append-only custody events | gate only; final-delivery unbound |
| `PUT …/schedule`, `…/movement-plan` (`:1954,2009`) | **No UI caller** | Trip dates, origin/destination | n/a | Overlap, no override | schedule: none; movement plan: yes | pilot `trips.schedule/manage` |
| Commercial load cancel (`loads.py:1691`) | Load page | Closes TripLoads | custody and active-trip checks | n/a | Load audit | loads route |
| `dispatch_trips.py` `ensure_active_trip_for_freight_load` / `cancel_active_trip_for_load`; `trip_mirror_catchup.py` | **No app caller** (tests/support only) | `dispatch_trips`, Trip status `active`, copies `Load.person_id/truck_id/trailer_id` to Trip | none | none | none | none |

**Flags**
- Writes to `Load.person_id/truck_id/trailer_id`: none reachable. Create and PATCH reject them (`loads.py` `_reject_load_assignment_fields`).
- Writes to `dispatch_trips`: only the uncalled code above.
- `Load.status` writes outside draft/ready/cancelled: none found.
- Partial failure: the assign row and movement dialog call `POST /trips` (committed) then `PUT`. A refused `PUT` leaves a numbered trip behind; both screens offer retry.
- Conflict resource label: the Decision 10 conflict reports only "driver" or "truck", never "trailer", and the id may not match the resource (`trips.py:1740` onward).
- "Trip is the only assignment authority": holds for current assignment. Future plans also store person/truck/trailer before a Trip exists (approved by §9A).

## 3. Statuses

| Where | Legacy values read | Effect |
|---|---|---|
| `constants/trip_dispatch.py`, `loads.py` guards, `schemas/load.py:18` | all eight | Block writes; allow reads |
| `loads.py:743` unassigned queue | `ready`, `unassigned` | Dashboard queue |
| `routers/dashboard.py:47-75` | assigned, dispatched, arrived_*, in_transit, delivered | Counts that nothing new will ever fill. Its only frontend hook (`useDashboard.ts`) has no importer |
| `loads.py:1818` board | all, by bucket | `/dispatch` |
| `DeprecatedDispatchPage.tsx:31` | all | Board columns |
| `TripContainerV31Shell.tsx:50` | ready, unassigned, assigned, dispatched, arrived_pickup, in_transit, arrived_delivery, delivered, cancelled (**not** draft, issue_hold) | v31 load list |
| `loads/operatorLoadStatus.ts:28-68` | in_transit group, assigned, dispatched, delivered | Operator labels, incl. v31 filters. "Delivered" also from custody |
| `LoadsListPage.tsx:25`, `LoadInboxPage.tsx:228` | legacy list; `dispatched` weekly count | Filter; a KPI that stays 0 for new loads |
| `loads.py:1534` | `dispatched` audit branch | Unreachable |

Old Trip header statuses: written only by the uncalled mirror code (`active`, `cancelled`). Current screens use planned / assigned / in_progress / completed.

## 4. Equipment (EQ01 / EQ02)

| Piece | Wired today |
|---|---|
| `equipment_assignment_policy` | Yes, behind `/people/{id}/assignment-hints`, `/trucks/{id}/assignment-hints`, `/trucks/{id}/suggested-trailer` |
| `equipment_current_attachments` | Written by `confirm-current` and `equipment-state` (UI: confirm, drop trailer, release driver). FULL_ACCESS only |
| `driver_equipment_defaults` | Read by the policy; `set_driver_equipment_default` has **no caller**, so no default can be set |
| `confirm_trailer_terminal_placement` | **No caller**. The drop button sends no terminal |
| Off duty | Policy supports it; the context never fills it |
| `hook_trailer`, `confirm_driver` alone | API accepts them; no UI sends them |

Demo has 0 attachments and 0 defaults, so every suggestion is blank.

**Driver pick today** — Dashboard assign row, trip panel, Trip page, parser/draft screen: all call the hints and fill confirmed current truck and hooked trailer, else the default truck, else blank. Warnings are shown as raw codes on the assign row. The movement-trip dialog suggests **nothing**. Future plans page: no hints call.

**Truck swap (Penske) today**
1. Add the Penske unit in Fleet.
2. On a trip that carries the old truck and the same person: "Release driver". The button needs that person to match the confirmed one.
3. On a trip with the new truck **and a trailer**: "Confirm equipment in use".

A bobtail swap (no trailer) cannot be recorded in the UI: `confirm-current` requires `trailer_id` (`routers/trucks.py:47`). Completing the movement trip records nothing by itself.

## 5. Rules vs code

| Rule | Enforced | Gap or contradiction |
|---|---|---|
| 0.1 parse → create stores `ready` | draft promotion | — |
| 0.1 drafts have no `loads` row | draft tables | Email intake mints a load (`email_threads.py:216`); legacy draft path allowed by 0.1.5 |
| 0.1 manual required fields | **Not verified** | |
| 0.2 never show "Ready"/"workspace" | `operatorLoadStatus.ts` | Not checked screen by screen |
| 0.3 load number system-minted, not editable | `loads.py:197,563,1386` | — |
| 0.4 loads-first assign, trip auto-created | Dashboard assign row | No drag and drop; not on the Dispatch screen |
| 0.4 Dashboard view only | **NOT ENFORCED** | Dashboard assigns |
| 0.4 no new `dispatched` / `dispatch_trips` | `loads.py` guards | — |
| 0.5 broker rate changes only with new RC | **NOT ENFORCED** in `update_load` (no rate guard found) | |
| 0.5 customer rate required, > 0, not cleared | `loads.py` update/create (item 12) | Lock after payment: not built |
| 0.6 re-parse parked | `LoadWorkspacePage.tsx:435` | — |
| 0.7 conflicts: Cancel / Proceed anyway | Assign row only (`DispatcherOperationalConflictDialog` has one user) | Trip page, trip panel, movement dialog, promote, convert lack it |
| 0.7 audit of override | `trips.py` (strict) | — |
| 0.8 one suggestion policy | policy endpoints | Movement dialog and plans page do not use it |
| 0.9 reporting | process rule | — |
| 8 Load page owns no assignment | Edit view read-only | Draft form has selects and creates a Trip; "Create Planned Trip" and follow-up on Load page. §0.4 / §8 / §14 do not say whether parser-time assignment is allowed |
| 9 queue = `ready` with no open trip | `loads.py:971` | Includes delivered loads (finding 1) and `unassigned` |
| 9 Needs Next Trip / At Yard view | `terminal-pool-loads` endpoint only | No UI |
| 9A follow-up, FMP, reservation guard | `future_movement_plans.py`, `trips.py:195` | — |
| 9A yard-drop instruction | endpoint exists | No UI caller |
| 10 new assignment only on Trip | guards | — |
| 10 eligibility | `trips.py:553` | Approved application not checked |
| 10 Decision 10 for driver/truck/trailer | `trips.py:1740` | Only when `planned_start_at` set, and **no screen sets it** for freight trips; label bug |
| 10 assignment ≠ in_progress | yes | — |
| 10 equipment: planning never writes physical state | separate endpoints | — |
| 13B load cancel ≠ trip cancel; multi-load continues; empty planned trip stays | `loads.py:1769`, `trips.py:924` | — |
| 13B cancel after work began is allowed, history kept | **Blocked** while active on assigned/in-progress trip or custody held (`loads.py:1718,1729`) | Dispatcher must resolve custody first |
| 13B TONU / deadhead / pay review | **NOT ENFORCED** | |
| 13B manual trip cancel keeps number, does not cancel loads | `trips.py:2103` | No audit, no custody check |
| 13D City Pickup as separate trip | Generic trips + yard handoff | No "Send City Driver" action (UI not locked) |
| 14 parser never assigns, creates execution, or writes legacy | parser services have no such calls | Promote creates a Trip only when a **person** picked a driver in the draft |
| 14 duplicate PDF gate | `load_parser_duplicate_precheck.py` exists | Behaviour not verified |

## 6. Mockups and load-less trips

**v30 is not in the repository.** Only `docs/mockups/Dispatch_Mockup_v31.html`.

**v31 mockup:** drivers (left), inbound to yard, trailers at yards, loads in the middle with All / Unassigned / Assigned / In transit / Delivered / Cancelled, a separate "Operational Trips — no commercial Load" block, mock messages. "+ New trip" offers Freight Trip (with or without a load), Empty Trailer Movement, Yard Movement, Truck Repositioning; the form includes "No Load", origin, destination, planned start and expected completion.

**v31 shell:** has drivers, inbound, load filters, load rows with their trips, movement-trip block, focused trip, new-trip dialog, mock messages. Differs: yard trailers is a placeholder; dialog has no "Freight with a load" choice, no expected completion and no stops; queries legacy statuses; hidden behind the URL flag.

**Against the owner target**

| Target | Mockup v31 | Code today |
|---|---|---|
| Drivers left | Yes | Classic and v31 have driver cards |
| Unassigned loads in middle by default | Default is **All** | v31 default "all"; classic shows trips only |
| Buttons: assigned / moving / at dock / delivered | No "at dock" | None has "at dock" |
| Assign at parser | Not shown | **Exists** (draft screen) |
| Pick driver on an unassigned load | "Plan Trip" form | Dashboard only |
| Driver card: enter a load; drag and drop | Not shown | **None** (no drag-and-drop code in dispatch) |
| Trip and number at once, no Trip page step | n/a | Parser path yes; assign row creates then **opens the Trip page**; Load page button creates a trip with no driver |
| Load-less trip with pickup/drop stops | Single origin and destination | Free-text `movement_origin`/`movement_destination`; **no stops** |

**Exists for load-less trips:** job types `empty_trailer`, `yard_move`, `truck_reposition`; `NewOperationalTripDialog` (driver and truck required, trailer required except reposition, planned start required); start and complete without custody. "Drop one truck at Penske, pick up another" does not fit one trip: a trip holds one truck. Future movement plans require at least one load.

## 7. Dead, duplicate, naming

**Uncalled**
- `dispatch_trips.py` mint/cancel/mirror functions; `trip_mirror_catchup.py`.
- Frontend API functions with no screen: schedule, movement-plan, yard-drop instruction, suggested-trailer. `activate` / `complete` membership routes only return 409.
- `useDashboard.ts` (and so `/dashboard/summary` from the web app).
- `set_driver_equipment_default`, `confirm_trailer_terminal_placement`.

**Duplicates**
- Two Dispatch screens (classic, v31) plus the legacy board and the Dashboard.
- Three assignment forms (assign row, `SlimAssignmentPanel`, Trip page), plus the draft form, movement dialog and plans page.
- "Create then assign" written three times (`createTripForLoadAssignment`, `saveOperationalTripWithAssignment`, promote).
- Trip-membership "open" clauses defined in both `trips.py` and `dispatch_trips.py`.
- Two menu items to the same URL.
- Three screens create a freight trip with no driver (classic, v31, Load page).

**GR-6 naming** (not added to the rename sheet; see question 8): `DRIVER_NOT_ASSIGNABLE`, conflict resource `"driver"`, `getDriverAssignmentHints`, `driver_source`, `DriverCockpitPanel` / `driverRosterCode` ("DRV-"), `driver_equipment_defaults`, `app/services/operational_driver_display.py`, `TripDetail.operational_driver_id` named in §10, type `Driver` used for roster people, `driver_name` fields on load enrichment. "Driver" as the person assigned to a trip is allowed by GR-6.

## 8. Tests

Run on 2026-12-04 with `tools/run_tests.sh --throwaway` (empty disposable database) and `vitest`. Nothing ran on demo.

**Result**
- Backend, 42 dispatch files: **186 passed, 79 failed, 3 errors, 54 skipped.**
- Frontend, 24 dispatch test files: **120 of 120 passed.**

**Why the backend tests fail**

| Failures | Cause | Reading |
|---|---|---|
| 37 | Test setup posts to `/api/v1/drivers`, which was retired | Stale test |
| 14 | Test sends `load_number`, now refused | Stale test |
| 10 | Test cleanup writes `trips.driver_id`, renamed to `person_id` (all of `test_driver_assignment_eligibility`) | Stale test |
| 6 | Test sends no `customer_rate`, now required | Stale test |
| 2 | Test uses the dropped `drivers` table | Stale test |
| 2 | Unit tests send `driverId` / `driver_id`; the code reads `personId` | Stale test |
| 2 | Promote tests: cleanup hits a foreign key from `loads` to the draft | Looks like test cleanup; not proven |
| 3 | Setup call returns 400 or 422 instead of 201 (2 in trip numbers or legacy, 1 movement trip) | Most likely the same load rules; not proven |
| 1 | Expects `DUPLICATE_TRIP_LOAD_MEMBERSHIP`, gets `LOAD_PLANNED_ON_OTHER_TRIP` | Test or rule has drifted; needs a look |
| 1 | The "unknown trip" test uses an id too large for the column | Test bug; the API would also error on such an id |
| 1 | Legacy dispatch: setup load create returns 400 (sends `load_number`) | Stale test |
| 3 errors | Future-plan test cleanup cannot delete loads (foreign key). One plan test also fails because no trip prefix is locked | Test setup |

Because a test stops at its first error, a stale setup can hide a real bug behind it.

**Why 54 are skipped:** the empty database has no loads, drivers, trucks or trailers for them to pick up, or they require the demo database. They prove nothing in this run.

**Per file** (passed / failed / skipped / errors)

| File (`tests/test_…`) | Result | What it can prove today |
|---|---|---|
| `load_writer_freeze_issue0a` | 69/0/0/0 | Loads cannot be written with assignment fields or legacy statuses. Part is source inspection |
| `equipment_assignment_policy`, `_context`, `_attachment_schema`, `_state_service`, `_live_hints` | 37/0/0/0 | Suggestion rules and attachment commands, mostly with mocks or no database; some read source text |
| `trip_create_status_guard` | 10/0/2/0 | A trip cannot be created in a wrong status |
| `custody_f03_corrections_slice1` | 8/2/0/0 | Parts of custody correction |
| `future_movement_plan_integration` | 9/3/0/3 | Parts of future plans |
| `load_pod_evidence` | 6/0/1/0 | POD evidence rules |
| `trip_foundation`, `trip_read_detail` | 11/1/0/0 | Trip tables and read shape |
| `trip_load_membership_planned_with_active_slice` | 5/1/0/0 | Planned-with-active membership rules |
| `dispatch_trip_numbers` | 5/7/0/0 | Only part of numbering |
| `dispatch_cp3_empty_movement_trip` | 3/3/0/0 | Part of movement trips |
| `trip_phase3d_planned_actions`, `trip_schedule_bounds_slice4a` | 6/0/3/0 | Planned actions and some date bounds |
| `custody_foundation_slice1`, `custody_operational_slice2` | 2/0/24/0 | Almost nothing |
| `trip_complete_slice`, `trip_execution_signal_slice7`, `trip_assignment_slice14a`, `trip_load_membership_transitions_slice` | 5/0/22/0 | Almost nothing about start, complete or assignment |
| `trip_final_delivery_slice`, `trip_final_delivery_idempotency`, `custody_final_delivery` | 0/19/0/0 | **Nothing: final delivery is untested** |
| `driver_assignment_eligibility` | 0/10/0/0 | **Nothing: eligibility is untested** |
| `trip_assignment_issue15_issue16` | 0/5/0/0 | **Nothing: in-progress lock and overlap are untested** |
| `load_stop_execution` | 0/4/0/0 | Nothing |
| `dispatch_home_assign_trip`, `dispatch_unassigned_loads_list`, `dispatcher_operational_override` | 0/8/1/0 | **Nothing about the assign row, the queue or override** |
| `trip_load_readiness_gate_issue12` | 1/9/0/0 | Almost nothing |
| `load_workspace_draft_promote_movement` + `_unit` | 2/6/0/0 | Parser-time assignment is barely covered |
| `dispatch_cp4_operational_trip_execution` | 0/0/1/0 | Nothing (demo only) |
| `legacy_dispatch_slice1`, `trip_mirror_tenant_joins_issue0d`, `load_open_planned_trip_issue13`, `load_trip_directory_display`, `load_trip_visibility_read_model`, `trips_stop_route_summary` | 7/1/0/0 | Small read-model and legacy checks |

The 120 frontend tests check helper logic, filters, payload building and a few mocked components. None calls a real API, and none shows that assignment works end to end.

## 9. Dispatcher steps today: parse RC → create load → assign

From the code (`LoadsListPage.tsx`, `LoadWorkspacePage.tsx`, `LoadWorkspaceForm.tsx`).

**Path A — assign on the parser screen**
1. Menu: Dispatch → Loads.
2. Click **+ New load**.
3. Click **Upload & parse PDF**.
4. Choose the RC file; parsing starts.
5. Review the parsed fields and type the customer rate (required).
6. Choose **Driver**. Truck and trailer are filled in if equipment records allow.
7. Choose or correct **Truck**.
8. Choose or correct **Trailer**.
9. Click **Create load**. The load, the Trip and its number are created together, and the screen goes to the **Dashboard**.

Nine steps; seven when truck and trailer fill in by themselves. Extra steps appear for a duplicate warning or missing fields. A locked trip number prefix is needed. A scheduling conflict stops the whole create, and I found no override on this screen.

**Path B — create first, assign later**
1–5 as above, then:
6. Click **Create load** without a driver (lands on the Dashboard).
7. Find the load in Unassigned loads.
8. Choose driver.
9. Choose or confirm truck.
10. Choose or confirm trailer.
11. Click the assign button; the **Trip page** opens.

Eleven steps; nine when equipment fills in.

## 10. Owner questions

Q2–Q6 are waiting for your answers; Q7 is on hold.

| # | Question | Choices | What each changes |
|---|---|---|---|
| 1 | *(answered: rest of the brief received)* | | |
| 2 | Keep assigning on the parser screen? §8 says the Load page owns no assignment | **a)** Keep **b)** Remove | a: it is your way 1; §8 wording changes and the screen needs the override dialog and audit. b: only ways 2 and 3 remain |
| 3 | Drag and drop with no truck or trailer to suggest | **a)** Create with the person only **b)** Ask first | a: instant, Trip stays incomplete until equipment is added. b: one extra step, no incomplete Trips |
| 4 | Conflict at the moment of drop | **a)** Cancel / Proceed anyway **b)** Create unassigned | a: same as the Dashboard today, reason recorded. b: a numbered Trip with nobody on it to clean up |
| 5 | What means "at dock"? | **a)** Stop arrival **b)** Unloading started **c)** Arrival at pickup or delivery until departure | a: counts as soon as the truck arrives. b: only receivers, only once work starts. c: covers both ends |
| 6 | Truck swap such as Penske | **a)** One Trip **b)** Two Trips **c)** A separate equipment action | a: a Trip must hold two trucks, a data change. b: works with today's Trip, two numbers. c: no Trip number for the swap. Also: should completing it update the person's current truck? |
| 7 | *(on hold)* Where is mockup v30? | | |
| 8–9 | *(answered: names added to rename sheet; no password or screenshots)* | | |

**Still open from Loads MASTER §18** (item 8, blank customer rate, is decided)

| # | Question | Choices | What each changes |
|---|---|---|---|
| 10 | §18.1 Lock the driver package design (Decision 8 / Appendix I)? | **a)** Approve **b)** Revise **c)** Later | a: package can be built. b, c: Assign never sends a package |
| 11 | §18.2 Conflicts: warn or block? Who may override? Code today warns and lets anyone with assignment permission override with a reason | **a)** Keep **b)** Supervisor only **c)** Block | a: no change. b: needs a new permission. c: remove override |
| 12 | §18.3 Approve the old-status mapping before migration (0B)? | **a)** Approve a mapping **b)** Wait | a: old statuses and their screen code can go. b: they stay |
| 13 | §18.4 The old `/dispatch` board | **a)** Remove **b)** Rename and keep **c)** Wait | a: less dead code. b: maintain two boards. c: unchanged |
| 14 | §18.5 Sharing one Trip's cost across several LTL loads | **a)** By miles **b)** By revenue **c)** By weight or space **d)** Later | Decides per-load profit; nothing computes it today |
| 15 | §18.6 Can one load's freight be split across trucks at the same time? | **a)** Never **b)** Later **c)** Now | a, b: no change. c: Trip, load and custody records must change |
| 16 | §18.7 Where does "Assign & Send" live? | **a)** Trip only **b)** Also a shortcut on the Load | a: matches §8. b: a second place to assign from |
