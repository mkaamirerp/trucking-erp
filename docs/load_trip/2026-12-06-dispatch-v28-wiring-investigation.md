 Dispatch V28 wiring investigation (report only)

  I changed no code, database, migration or deployment. The only edits are the repo-rule bookkeeping: the instruction
  is saved verbatim as docs/owner_instructions/2026-12-07-dispatch-v28-wiring-investigation.md, with an INDEX row. Both
  are uncommitted. I wrote no report file, per the 2026-11-20 rule.

  How I judged "verified". I ran no tests and no browser, because that would write to Demo. "Verified" below means one
  of two things:
  - The 2026-12-06 terminal chain run: scenario/api_chain.py on Demo, 43/43 steps, API only.
  - The 2026-12-06 V28 browser comparison recorded in the INDEX.

  Everything else is "code exists", not "works". A test file existing is not proof either.

  Baseline. The live screen is apps/web/src/pages/DispatchPage.tsx, with dispatch-v28.css,
  hooks/useDispatchHomeDashboard.ts and components/dispatch/DispatchUnassignedLoadAssignRow.tsx. Frontend API calls
  live in apps/web/src/api.ts.

  Findings that change the plan

  1. No drag-and-drop exists. There are no onDrag or onDrop handlers anywhere in the frontend. V28 has only cursor:grab
     and no handlers. The Dispatch footer still says "Drag an available driver onto a load to assign", which is false.
  2. V28 has no keyboard shortcuts. Its only keys are the A−/A+ and Full-screen buttons.
  3. The assign form requires driver, truck and trailer (validateDispatchHomeAssignment). The owner rule of 2026-12-04
     says a trailer can be assigned later. The backend accepts nulls, but the Trip only becomes assigned when all three
     are set (update_trip_assignment).
  4. Trip miles contradict MASTER §0.8A. MASTER says Geoapify, a company method setting, and miles saved on the Trip.
     In code:
     - There is no Geoapify code anywhere.
     - trip_miles allows source google or manual only.
     - Miles are typed by hand through POST /pay/trips/{id}/miles.
  5. Trip cancel and remove-from-trip make no custody check (cancel_trip_manual). MASTER §12 and the owner rule of
     2026-12-04 require one after pickup. Load cancel does check (cancel_load).
  6. Only one open planned reservation per Load is allowed (assert_load_reservation_clear: one future movement plan or
     one planned TripLoad, not both). The owner rule of 2026-12-04 says several planned legs are valid, and MASTER §4
     admits "code today: one planned Trip". This blocks Split Load and New Leg.
  7. A Load with an open future movement plan shows "Assigned" (operatorLoadStatus.ts). V28 and MASTER §12 leave open
     where freight awaiting a driver should show.
  8. Four V28 items are not on the live cards at all, not even disabled:
     - "Dispatch to driver" (on the Assigned cards)
     - "Assign driver…" (on Unassigned)
     - "Trip ends at" (on Unassigned)
     - Record arrival and "+ Plan onward" (Inbound panel)

     This breaks the "keep visible but disabled" instruction of 2026-12-06.
  9. V28's assign list and trip box show each driver's pay type, for example "per mile: paid on trip miles". That is
     compensation data owned by People and Payroll (GR-2, GR-3). It needs an RBAC decision before it appears on
     Dispatch.
  10. The Load list is limited to 200 (listLoads({size:200})). Search is client-side over those 200. Draft loads are
      hidden.

  A. Wired and working (as far as verified)

  Only the 2026-12-06 browser comparison covers these (design fidelity). Unit tests exist for the assign row. A live
  in-browser assign on the new Dispatch screen is not recorded.

  Item: Create Load → Dispatch → Unassigned
  Code → API: LoadWorkspacePage.tsx:2125 → POST /loads, mark-ready
  DB: loads
  MASTER: §0.1, §0.4
  Gap: None found. The chain test covers create and mark-ready by API.
  Rules: Approved
  ────────────────────────────────────────
  Item: Load cards, commercial section
  Code → API: DispatchPage LoadCard → GET /loads
  DB: loads, load_stops
  MASTER: §0.2–0.3
  Gap: Pickup and delivery references, trailer, temperature, rate and currency come from live fields.
  Rules: Approved
  ────────────────────────────────────────
  Item: Status filter chips
  Code → API: FilterKey, deriveOperatorLoadStatus (frontend only)
  DB: derived
  MASTER: §0.2
  Gap: See finding 7
  Rules: Approved
  ────────────────────────────────────────
  Item: Search
  Code → API: client-side over 200 loads
  DB: none
  MASTER: —
  Gap: No server search (finding 10). V28 also searches messages.
  Rules: Approved
  ────────────────────────────────────────
  Item: Assign driver, truck and trailer
  Code → API: DispatchUnassignedLoadAssignRow → createTripForLoadAssignment, PUT /trips/{id}/assignment
    (update_trip_assignment)
  DB: trips, trip_loads, audit_events
  MASTER: §0.4, §4, App. B
  Gap: Findings 1 and 3. The override dialog and partial-trip recovery are reused. Chain test: assign by API, yes.
  Rules: Approved
  ────────────────────────────────────────
  Item: Driver phone and email shortcuts
  Code → API: tel: and mailto: links on DriverCard
  DB: people / person_phones
  MASTER: —
  Gap: Works only if the data is filled.
  Rules: OK
  ────────────────────────────────────────
  Item: A−/A+, Full screen, New load
  Code → API: local zoom, requestFullscreen, OPS.LOAD_NEW
  DB: none
  MASTER: —
  Gap: Zoom uses CSS zoom.
  Rules: OK
  ────────────────────────────────────────
  Item: Edit load
  Code → API: link to the Load page
  DB: loads
  MASTER: §8
  Gap: V28 shows it as an in-card action.
  Rules: Approved

  B. Exists but not wired to Dispatch

  Item: Reassign (before start)
  Existing code: PUT /trips/{id}/assignment (blocked once in progress with TRIP_ASSIGNMENT_LOCKED_IN_PROGRESS); Trip
    Container tripContainerLoadPanels.tsx
  DB: trips
  MASTER: §0.4, §13A
  What's needed: Enable the button. Chain-test coverage of reassign is unconfirmed.
  Modules / rules: Dispatch. Approved before pickup.
  ────────────────────────────────────────
  Item: Unassign
  Existing code: Same PUT with nulls. The Trip drops back to planned; the Load becomes Unassigned only via
    open_planned_trip_id.
  DB: trips
  MASTER: §12 point 1
  What's needed: V28 has "Unassign" only on split Trips. Needs a decision: does it keep the empty planned Trip or
    remove the membership?
  Modules / rules: Approved before pickup
  ────────────────────────────────────────
  Item: Cancel load
  Existing code: POST /loads/{id}/cancel with reason and expected_concurrency_version. It is blocked by active
    execution (LOAD_CANCEL_ACTIVE_TRIP_EXECUTION), an open future plan, or unresolved custody. UI only on
    LoadWorkspacePage, which then navigates away.
  DB: loads, trip_loads
  MASTER: §13B
  What's needed: Reason dialog and error display on Dispatch. Chain test: cancel load 4, yes.
  Modules / rules: Approved (§13B locked)
  ────────────────────────────────────────
  Item: Cancel trip
  Existing code: POST /trips/{id}/cancel, in TripContainerFocusedExecution
  DB: trips
  MASTER: §13B, §12
  What's needed: Not in V28. Finding 5: custody check needed.
  Modules / rules: Decision: what Dispatch does after pickup
  ────────────────────────────────────────
  Item: Start trip
  Existing code: POST /trips/{id}/execution-signal. Chain-test verified by API.
  DB: trips
  MASTER: App. C
  What's needed: Not in V28 as a standalone button. In V28 it is "Start trip" inside the split card.
  Modules / rules: Approved
  ────────────────────────────────────────
  Item: Confirm pickup
  Existing code: POST …/loads/{id}/accept-custody (verified by API)
  DB: load_custody_events, loads.custody_owner
  MASTER: §12, App. E
  What's needed: Button on the In-transit card. V28 calls it "Confirm pickup".
  Modules / rules: Approved
  ────────────────────────────────────────
  Item: Record arrival / confirm yard drop
  Existing code: POST …/yard-handoff (verified by API). UI in TripCustodyPanel.
  DB: custody events, terminals
  MASTER: §9A, §12
  What's needed: In V28 it is "Record arrival and confirm yard drop" and the Inbound "Record arrival".
  Modules / rules: Approved
  ────────────────────────────────────────
  Item: Start Trip B and take custody from yard
  Existing code: POST …/take-custody (verified by API)
  DB: same
  MASTER: §12
  What's needed: "Trip B never starts on its own" is already enforced.
  Modules / rules: Approved
  ────────────────────────────────────────
  Item: Confirm final delivery
  Existing code: POST …/final-delivery (verified by API)
  DB: custody, loads
  MASTER: §11
  What's needed:
  Modules / rules: Approved
  ────────────────────────────────────────
  Item: Complete trip
  Existing code: POST /trips/{id}/complete (verified by API)
  DB: trips
  MASTER: App. D
  What's needed: Completion is separate from delivery, as in MASTER.
  Modules / rules: Approved
  ────────────────────────────────────────
  Item: Stop arrived / departed (milestones)
  Existing code: recordStopArrival/Departure, StopExecutionActions.tsx → …/stops/{id}/arrival|departure
  DB: load_stops
  MASTER: §11
  What's needed: Not in V28. The server accepts occurred_at but no screen sends it, and a second entry is ignored
    (MASTER §11 "code today").
  Modules / rules: Approved. Gap: correction path
  ────────────────────────────────────────
  Item: POD view and upload
  Existing code: GET/POST /loads/{id}/pod, LoadPodEvidencePanel, load_pod_evidence.py
  DB: load_pod_evidence
  MASTER: §11
  What's needed: The card shows only a link.
  Modules / rules: Approved
  ────────────────────────────────────────
  Item: POD review/approve
  Existing code: GET/POST /pay/loads/{id}/pod-reviews, …/pod/{pod}/review
  DB: pay POD review table
  MASTER: §11, Payroll MASTER
  What's needed: Which screen reviews it is not confirmed. Dispatch owns "review and approve" per MASTER.
  Modules / rules: Dispatch → Payroll. Approved.
  ────────────────────────────────────────
  Item: Rate-con PDF
  Existing code: GET /loads/{id}/rate-confirmation-pdf
  DB: load_commercial_evidence
  MASTER: §0.6
  What's needed: The card shows text only.
  Modules / rules: Approved
  ────────────────────────────────────────
  Item: Inbound-to-yard panel
  Existing code: The panel exists with live data and an Open link
  DB: trips, future movement plans
  MASTER: §9A
  What's needed: Add "+ Plan onward" (FollowUpDispatchDialog, POST /future-movement-plans, …/convert) and "Record
    arrival".
  Modules / rules: Approved (§9A)
  ────────────────────────────────────────
  Item: Driver card: Trip shortcut
  Existing code: The trip number renders but is not clickable. The Trip Container route exists.
  DB:
  MASTER:
  What's needed: V28 opens a quick-edit modal. Link to the Trip Container instead.
  Modules / rules: Dispatch
  ────────────────────────────────────────
  Item: Driver card: Driver profile
  Existing code: People route exists. The drill-down button is disabled.
  DB: people
  MASTER: GR-6
  What's needed: Link only.
  Modules / rules: People
  Item: Equipment (truck and trailer)
  Existing code: GET /trucks/{id}/assignment-hints, /suggested-trailer, …/equipment-state, POST …/confirm-current
  DB: trucks, trailers, equipment attachments
  MASTER: §0.8, §10, §0.7
  What's needed: The assign row already uses hints. Physical hook and drop are not on Dispatch.
  Modules / rules: Fleet + Dispatch. Approved.
  ────────────────────────────────────────
  Item: Freight custody display
  Existing code: GET /loads/{id}/custody, …/custody-events
  DB: custody tables
  MASTER: §12, §12E
  What's needed: Not shown on the card. V28 shows a "Physical custody" chain.
  Modules / rules: Approved
  ────────────────────────────────────────
  Item: Add another Load to a Trip
  Existing code: POST /trips/{id}/loads, addLoadToTrip in the Trip Container
  DB: trip_loads
  MASTER: §4
  What's needed: V28 has no "Add another Load" button.
  Modules / rules: Approved (cardinality V1)

  C. Partially implemented

  Item: Assignment form
  What exists: Works when all three are set.
  What's missing: Findings 1 and 3. V28's "Assign driver…" needs only a driver.
  Rules: Decision: trailer-later (owner rule exists; UI needs the change)
  ────────────────────────────────────────
  Item: Onward / follow-up dispatch
  What exists: Future movement plan create, convert and cancel (verified by API). POST
    …/loads/{id}/yard-drop-instruction records load_dispatch_instructions.
  What's missing: The Dispatch card has no entry. Records an instruction only; it creates no Trip B.
  Rules: §9A approved. Open: unattended-yard auto-complete.
  ────────────────────────────────────────
  Item: Driver card status and location
  What exists: Status derives from open Trips and licence expiry. The card shows the truck as "Trk N" only.
  What's missing: The trailer is missing from "Truck / Trailer". "Available after", Location and HOS show "—".
    "LICENCE" and "UNVERIFIED" pills are not in V28.
  Rules: Approved for trip-based statuses. Pills: decision.
  ────────────────────────────────────────
  Item: Load custody-based "In transit"
  What exists: Status uses active_trip_id, set when custody is accepted.
  What's missing: The label does not distinguish "at yard" or "needs Trip B" (V28's AT YARD and NEEDS TRIP B tags).
  Rules: Decision (finding 7)
  ────────────────────────────────────────
  Item: Trip miles
  What exists: The trip_miles table and manual entry (TripWorkPanel) exist.
  What's missing: Finding 4. Not shown on Dispatch.
  Rules: Approved (§0.8A)
  ────────────────────────────────────────
  Item: Search and filters
  What exists: See A.
  What's missing: Server-side search; message search.
  Rules: OK

  D. Does not exist

  Item: Split Load (Trip A to yard, Trip B yard to final)
  Evidence: No split code in app/. Findings 6 and 8.
  MASTER: §4 add-leg, §13A/§13C
  Rules: Business rule approved on 2026-12-04 ("each leg is a Trip"). Schema/model decision needed: per-leg pickup
    and drop, since trips has only movement_origin/destination text.
  ────────────────────────────────────────
  Item: New Leg / Undo split
  Evidence: Same
  MASTER: §4
  Rules: Same. V28's "Undo split only while no driver" is a Claude-proposed rule, accepted with the owner's answer.
  ────────────────────────────────────────
  Item: "Trip ends at" (final / yard / address)
  Evidence: No per-Load-leg field. Yard-drop instruction is the nearest.
  MASTER: §4, §9A
  Rules: Rule approved. Model decision as above.
  ────────────────────────────────────────
  Item: "Dispatch to driver" (driver package)
  Evidence: No code. MASTER App. I is DRAFT.
  MASTER: App. I
  Rules: Decision: what it sends and by what channel
  ────────────────────────────────────────
  Item: Messaging (messages panel, quick replies, email and message modals, unread dots)
  Evidence: No messaging provider or table. The Dashboard says "Send disabled until a provider is configured". The
    email_threads code is broker/load intake, not driver messaging.
  MASTER: §0.4, §11 ("driver app… later")
  Rules: Decision: provider and channel. The owner said messaging comes later.
  ────────────────────────────────────────
  Item: Location / Map / GPS and HOS Drive
  Evidence: No latitude, GPS or HOS fields in the models. No telematics integration.
  MASTER: §12E ("known gaps")
  Rules: Owner: GPS comes later.
  ────────────────────────────────────────
  Item: Geoapify miles and the method setting
  Evidence: Finding 4
  MASTER: §0.8A
  Rules: Approved. Not built.
  ────────────────────────────────────────
  Item: Drag a driver onto a load
  Evidence: Finding 1
  MASTER: §0.4 ("e.g. drag")
  Rules: Approved as an example only. Decide whether to build it.
  ────────────────────────────────────────
  Item: Trip quick-edit modal
  Evidence: Edit-in-place of status and ETA is not wired. The Trip Container does it with different semantics.
  MASTER: §0.4
  Rules: The modal conflicts with the rule that the Trip is the authority, and with lifecycle guards. Replace with a
    link.
  ────────────────────────────────────────
  Item: Empty-miles and loaded-miles per Trip
  Evidence: "Code today: none stored per Trip" (§4)
  MASTER: §4, Payroll §3E
  Rules: Approved

  E. In the app but missing from V28

  - Trip Container execution and custody panels, and stop arrive/depart/unloading actions.
  - Future movement plans list page (/dispatch/future-plans) and terminal pool loads.
  - Operational trips without a Load (empty trailer, yard move, truck reposition) via NewOperationalTripDialog.
  - Dispatcher operational override dialog, with audit (§0.7).
  - Custody event corrections (…/custody-events/{id}/correct).
  - Load notes, audit history, revised rate-con upload.
  - Trip schedule and movement-plan edits (PUT /trips/{id}/schedule, /movement-plan).
  - Dispatch numbering admin.
  - Dashboard monitoring view.
  - Trip miles and hours entry for payroll.

  Reusable pieces, so we don't duplicate

  - Authority for assignment, start and completion: app/services/trips.py. Custody rules are in
    load_custody_transitions.py. Stop events are in load_stop_execution.py.
  - Yard and onward planning: future_movement_plans.py.
  - Cancel guards: loads.cancel_load.
  - Equipment suggestions: equipment_assignment_policy.py.
  - Frontend: DispatcherOperationalConflictDialog, TripCustodyPanel, StopExecutionActions, LoadPodEvidencePanel,
    FollowUpDispatchDialog, plus the existing api.ts functions.
  - Chain proof: scenario/api_chain.py and scenario/dispatch_pay_chain.py. They can be extended per action instead of
    writing new tests.

  Recommended order (one action at a time, each ending with a Dispatch → Payroll check)

  1. Baseline fixes, no new workflow.
     - Correct the false drag text.
     - Add server-side search and paging.
     - Show disabled placeholders for the missing V28 buttons.
     - Show disabled placeholders for the missing V28 buttons.
     - Run one live assign in the browser.
  2. Assign and unassign. Decide trailer-later, then wire the rest.
  3. Reassign (before start) and Cancel load. Backend guards exist. Needs a reason dialog and a decision on how "after
     pickup" is shown.
  4. Start trip → Confirm pickup. Both exist by API. Add arrived/departed with occurred_at.
  5. Final delivery, Complete trip, POD (view, upload, review). This closes the basic chain, and Payroll can then be
     re-run.
  6. Driver card shortcuts: Trip link, Driver profile link, trailer in the quick facts.
  7. Yard chain: Record arrival and handoff, Inbound "+ Plan onward", Trip B take-custody. Resolve the "Assigned"
     versus "Unassigned" label first.
  8. Split Load, New Leg and "Trip ends at". This is the first item that needs a model change (per-leg pickup and drop,
     multiple planned legs). It needs your approval before any schema work.
  9. Geoapify miles. Build before Payroll relies on leg miles.
  10. Messaging, "Dispatch to driver", GPS, HOS. Deferred until providers are chosen.

  Decisions needed from you

  1. Allow a Trip with a driver and truck but no trailer to count as Assigned (finding 3)?
  2. Should Dispatch be allowed to cancel a Trip after pickup, and under what custody check (finding 5)?
  3. Where does freight awaiting a driver at a yard show: under Unassigned or in a separate view (finding 7)?
  4. Approve the leg model, and allow several planned legs per Load, before Split, New Leg and Trip ends at.
  5. Should Dispatch show each person's pay type (finding 9)?
  6. Keep or drop drag-and-drop as a feature.
  7. Messaging provider and the "Dispatch to driver" package.
  8. Should "LICENCE" and "UNVERIFIED" driver pills stay, though they are not in V28?

  Not run: no tests, so none of the "Rules / Gap" notes above were re-verified. Test group: none run, so there is no
  throwaway-only group to report this time.
