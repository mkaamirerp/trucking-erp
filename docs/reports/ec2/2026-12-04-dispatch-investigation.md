# Dispatch investigation — 2026-12-04 (report only)

Instruction: `docs/owner_instructions/2026-12-04-dispatch-investigation.md`. Code at `main` = `ac0238c7`. No code, schema, data or UI changed.

**Method and limits**
- Findings come from reading the code. **Nothing was executed**: no tests, no write calls. "From code" below means exactly that.
- **Not verified:** whether the permission switch (`casbin_enforcement`) is on in the running API. Reading the live environment was blocked and not retried.
- **No screenshots:** the dev admin account has no password (recorded 2026-12-03), so I could not sign in.
- **Section 8 not done:** the instruction text ends at "Tests: which dispatch".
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

Not done: the instruction stops mid-sentence.

## Owner questions

1. What was the rest of section 8, and anything after it?
2. Should assigning at the parser screen stay, given §8 says the Load page owns no assignment?
3. Drag and drop creates the trip at once: what if truck or trailer cannot be suggested? Create with the person only, or ask?
4. And if there is an operational conflict at that moment: show Cancel / Proceed anyway, or create the trip unassigned?
5. "At dock": which recorded event means this (stop arrival, unloading started, yard custody)?
6. Truck swap such as Penske: one trip, two trips, or a separate equipment action? Should completing it update the current truck?
7. Where is mockup v30, if you still want it compared?
8. Should I add the GR-6 names above to the rename sheet?
9. May I get screenshots: set a password for the dev admin, or will you take them?
