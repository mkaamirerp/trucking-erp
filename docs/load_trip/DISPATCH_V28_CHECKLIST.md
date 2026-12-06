# Dispatch V28 — wiring and acceptance checklist
Date: 2026-12-06. Owner requested preservation of the investigation and a one-item-at-a-time work order.
Authority: [MASTER.md](MASTER.md). This is a work tracker, not a competing product specification or permission to change code. Visual reference: [V28 HTML](dispatch_mockup_v28_parser_fields.html). Source: [original investigation](2026-12-06-dispatch-v28-wiring-investigation.md). Cross-module authority: [Golden Rules](../architecture/GOLDEN_RULES.md), [Payroll MASTER](../payroll_settlements/MASTER.md).

## Review of the investigation
- Original A–E inventory and evidence preserved in the linked report. Its 43/43 API chain and browser comparison are reported evidence, not a new test run. Assignment on the new screen is not yet demonstrated by a recorded browser run. Do not count existing endpoints or test files as acceptance.
- Confirmed against current MASTER: §10 trailer may be assigned later; no departure on a haul requiring a trailer without the trailer. Exact assignment-state transition must be confirmed in Item 01; do not reopen the trailer-later rule.
- §12 and §13B require freight custody resolution before removal/cancellation after pickup. Reported missing guard is a safety/integrity gap, not a new owner decision. Specific recovery actions and cancellation acceptance remain to be tested.
- §4 already permits several planned movements, one active membership, separate Trip number for each assigned leg, no parallel Leg authority, commercial Load unchanged. Existing reservation guard and structured leg endpoints need code review and technical approval before schema work.
- §12 explicitly leaves yard queue naming open; §13C includes the verified yard-drop/no-plan Unassigned rule. Reconcile these with prior owner instructions before changing status filters. Do not mark this resolved or infer that a planned movement is assigned just because it exists.
- §0.8A already approves Geoapify and saved Trip miles. Report's manual trip_miles finding and §4's historical “none stored” note must be reconciled with actual model/API/pay-run evidence; prior Payroll statements reportedly show loaded and empty miles. No new storage design until inspected.
- §0.4 identifies current Dispatch route and reusable assignment; report says some mock controls are absent rather than disabled. Preserve visual reference; do not enable simulated actions. Dashboard remains monitoring only.
- GR-2/3/6: compensation is People/HR-owned, Payroll consumes it; Dispatch visibility requires permission decision. Licence/unverified indicators and drag-and-drop product decision remain open. Messaging/driver package provider and channel deferred.
- Report's suggested Trip quick-edit link instead of modal is a proposal, not approval to change mockup.
- Review scope: MASTER/document reconciliation only. No independent verification of every source file, endpoint, database model, test result or deployed screen. All reported gaps remain open until verified. No runtime changes authorized by this checklist.

## Status key
OPEN = not accepted; NEXT = discussion/inspection only; BLOCKED = dependency or decision; DEFERRED = outside first chain; DONE = owner-reviewed evidence after agreed implementation. Each row starts unaccepted, including items with existing backend.

## Ordered work queue
| ID | Item | Reported starting point | MASTER / dependency | State |
|---|---|---|---|---|
| D01 | Assign driver and truck, trailer later; equipment hints, eligibility and conflict override | A/C: existing assign row and trips assignment API; all-three gate | §0.4, §0.7–0.8, §4, §10, App B | NEXT |
| D02 | Unassign before pickup; membership and empty planned Trip handling | B: existing null assignment | §12, §4, §13B; D01 | OPEN |
| D03 | Reassign before execution; preserve original history and audit | B: existing assignment API | §0.7, §12, §13A; D01 | OPEN |
| D04 | Start Trip; distinguish assignment from execution and physical custody | B: execution signal | App C, §12E, §10 | OPEN |
| D05 | Arrived and Departed; explicit pickup/accept custody; occurrence time and correction | B: stop and custody APIs | §11, §12, App E | OPEN |
| D06 | Final delivery then separate Trip completion; block unresolved freight | B: existing APIs | §11–12, App D | OPEN |
| D07 | POD view/upload/review; rate-con PDF, revisions and documents | B/E: existing panels and APIs | §0.6, §11, Payroll MASTER; D06 | OPEN |
| D08 | Normal Dispatch → Payroll chain; controlled manual miles/hours; source responsibility | existing mini-payroll, reported API proof | §15, App L, Payroll MASTER | OPEN |
| D09 | Cancel Load before pickup; cancel Trip separately; reasons/audit | B: existing services | §12, §13B | OPEN |
| D10 | Post-pickup cancellation/removal/hold: custody guard; no lost freight; test rejection before allowing action | B/C: missing protection reported | §12, §13B; do not expose unsafe actions | OPEN — safety gate |
| D11 | Add another Load to Trip; multi-load membership, cancel one not others | B/E: existing addLoadToTrip | §4, §13B–C | OPEN |
| D12 | Inbound yard arrival, yard handoff, trailer custody; queue classification and visible hold | B/C: existing custody, yard panel | §9A, §12, §13C; D10 | OPEN |
| D13 | Plan onward, assigned/unassigned next movement, take custody; future plan convert/cancel | B/C: existing future plans | §9A, §4, §12; D12 | OPEN |
| D14 | Split Load / New Leg / Undo split / Trip ends at; multiple planned legs, per-leg endpoints, no duplicate Trip numbering | D: missing full workflow | §4, §13A; technical model approval required | BLOCKED |
| D15 | Roadside breakdown/repower, continuation and pay responsibility | partial existing custody/Trip services | §13, §13A; D10/D14 | BLOCKED |
| D16 | Multi-load consolidation/deconsolidation, partial delivery/rejection/yard return, city pickup | existing pieces, complete chain unverified | §11A, §13C–D | OPEN |
| D17 | Bobtail, empty trailer, yard moves, reposition without a commercial Load; trailer gates by movement type | E: NewOperationalTripDialog | §10, §4; no fake Load | OPEN |
| D18 | Geoapify, company method setting, saved loaded/empty miles, manual override and Payroll reconciliation | C/D: manual miles reported, integration absent | §0.8A, §4, §15; before automatic-mile reliance | OPEN |
| D19 | Driver shortcuts: Trip/profile, truck/trailer quick facts, availability, licence indicators | B/C: existing routes, incomplete facts | §10, GR-3/6; permission/product review | OPEN |
| D20 | Visual inventory gaps: disabled Assign driver, Dispatch to driver, Trip ends at, Record arrival, Plan onward, drop target; false drag instruction; long names | A/C/D: report and browser review | §0.4, V28; no fake behavior | OPEN |
| D21 | Search, pagination, filter counts, draft visibility, truncation; zoom/fullscreen/new Load regression | A/C: client search limited to 200 | §0.1–0.4 | DEFERRED |
| D22 | Drag-and-drop; decide keep/drop; reuse D01 if approved | D: absent | §0.4; owner decision | DEFERRED |
| D23 | Dispatch compensation visibility | unresolved RBAC decision | GR-2/3/6; People/Payroll | DEFERRED |
| D24 | Dispatch to driver package | D: absent | App I draft; channel/content decision | DEFERRED |
| D25 | Messaging, quick replies, unread, email/message modal | D: absent | §0.4, §11; provider decision | DEFERRED |
| D26 | GPS/map/HOS and live location/ETA/available-after | D/C: no feed reported | §12E; provider decision | DEFERRED |
| D27 | Remaining E inventory: audit/notes, custody corrections, schedule/movement-plan editing, future-plan/terminal views, numbering admin, Trip Container and Dashboard authority | E: exists outside V28 | §7–9A, §12, GR-5 | OPEN — review, not blanket port |

Order is proposed by ChatGPT from owner's one-item-at-a-time direction; no later row is authorized now. D10 is a blocking safety gate for any operation touching freight after pickup, regardless of numerical order. D18 must precede any test relying on automatically calculated miles. D20 may be addressed only as expressly agreed; disabled controls need not block D01 discussion.

## D01 — first item for owner review

**Current sub-item D01.1 — Dispatch dedicated equipment allocation (NEXT).** Owner correction: [signed agreement and final hire first, then Dispatch allocates equipment](../owner_instructions/2026-12-06-dispatch-dedicated-equipment-after-hire.md); HR truck selector proposal superseded. No runtime work yet. Keep D01 open until all sub-items accepted.

| Sub-item | Scope | State |
|---|---|---|
| D01.1 | Dedicated truck allocation/management on Dispatch driver card; use existing default equipment service; eligibility and signature evidence check; no Load/Trip required | NEXT |
| D01.2 | Confirmed current truck/trailer association; display dedicated and current facts without open Trip, distinguish physical and planned equipment | OPEN |
| D01.3 | Explicit release/replacement, retained associations across duty/Trip completion; owner-bound equipment; city shift allocation separate | OPEN |
| D01.4 | Populate existing equipment hints during Load assignment | OPEN |
| D01.5 | Trailer later, same Trip; settle driver-only/truck-required question; movement-type execution gate | OPEN |
| D01.6 | Browser acceptance of assignment and downstream checks | OPEN |

D01.1 evidence: `buildDriverRows` in `apps/web/src/hooks/useDispatchHomeDashboard.ts` derives truckLabel only from an open Trip; `DispatchPage.tsx` renders NO UNIT otherwise. Existing `app/services/equipment_state.py:set_driver_equipment_default` writes `driver_equipment_defaults` with tenant scope, expected-before checks and audit, but no public writer confirmed. `equipment_assignment_context.py` reads confirmed EQ01 state, not open Trips. Review existing models/routes, active-driver and signature evidence, duplicate allocations, RBAC and audit before implementation. Do not create another table or silently confirm a physical attachment. If signature workflow absent, report dependency and obtain explicit test/implementation decision; do not invent signed evidence. Acceptance: eligible hired person with signed agreement; allocate valid Fleet truck without Load/Trip; display number even when no open Trip; retain across reload and Trip lifecycle; reject unauthorized/cross-tenant/stale writes; explicit change audited. No HR UI, signature build, trailer rent/payroll changes or later D01 actions in this slice.

Read §0.4, §0.7–0.8, §4, §10, App B and the owner trailer-later record. Inspect current DispatchUnassignedLoadAssignRow, validateDispatchHomeAssignment, createTripForLoadAssignment, PUT /trips/{id}/assignment, update_trip_assignment, eligibility, tenant permissions, equipment hints and partial-create recovery. Verify what happens with driver only, driver + truck, and driver + truck + trailer; establish when Trip number, assignment status, Load filter and custody change. Driver-only behavior and exact status transition are not inferred from the mockup. Preserve existing approved override rules and audit.
Acceptance after separate approval: create ready Load on Demo through screen; assign eligible driver/truck with no trailer; confirm correct single Trip and status, no pickup/custody assertion; add trailer later without duplicate Trip; prevent departure of loaded haul without required trailer; test normal full assignment, conflict/override, permission and tenant isolation, retry/partial failure; verify Dashboard read-only and Payroll does not pay unperformed work. Record actual results and before/after step counts, screenshots and commit/deploy evidence. No code change yet.

## Working method / per-item evidence
1. Read current canonical sections and exact owner records; inspect actual code, API, models and related modules. Classify wired / reusable / partial / absent / outside mock.
2. Discuss only the current item; owner agrees behavior before edits. Save new owner instructions verbatim and index. Never re-ask locked rules; report conflicts.
3. Reuse authoritative service, no duplicate writers. Review RBAC, tenant isolation, eligibility, concurrency, rollback and immutable history. Separate schema/deploy authorization.
4. Test real Demo browser journey and negative cases; use scenario/api_chain.py and scenario/dispatch_pay_chain.py where useful, not as substitutes for screen acceptance. Record operator step counts, screenshots, actual observed results and downstream effect on Payroll. Controlled manual miles until D18. No unsafe mutation to prove a known guard gap.
5. Update this row with commit, actual test evidence, remaining blockers and owner acceptance. Only then proceed to next item.
