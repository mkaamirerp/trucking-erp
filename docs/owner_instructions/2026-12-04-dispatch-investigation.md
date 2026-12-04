# Owner instruction 2026-12-04 — Dispatch investigation (report only)

NOTE (Claude): the text received ends mid-sentence in section 8 ("Tests: which dispatch"). Saved as received; nothing reconstructed.

Verbatim (owner, chat with Claude):

TASK: Dispatch investigation — REPORT ONLY. No code, schema, data or UI changes.
Read first: CLAUDE.md, AGENTS.md, GOLDEN_RULES.md, docs/owner_instructions/INDEX.md,
docs/load_trip/MASTER.md in full (esp. §0.1-0.9, §8-10, §13B, §13D, §14, §18, Appendices B, G, I, J, O),
TODO.md (dispatch lines), docs/mockups/Dispatch_Mockup_v31.html (and any v30). Save this instruction verbatim
in docs/owner_instructions/ with an INDEX row. Most dispatch code was written by GPT and Cursor: verify every
claim against the code itself, never against comments or old reports. No assumptions: anything unclear is an
owner question. Make sure item 17 in the work order says PAUSED.

OWNER TARGET (for comparison only — do not build):
- Dispatch screen = drivers on the left, unassigned loads in the middle by default, buttons to switch the middle
  to assigned / moving / at dock / delivered (details later).
- Three ways to assign, all creating the Trip the same way: (1) at the Parser screen when the RC is parsed,
  (2) from an unassigned load: pick driver (+ trailer if needed), (3) from a driver card: enter a load, or drag
  and drop either way. Drag and drop creates the Trip and its number immediately — no Trip-page step.
- Trips WITHOUT a load, created from the Trip screen with a load-like form (pickup / drop stops), e.g. a city
  driver drops a truck at Penske and picks up another.

REPORT SECTIONS
1. Screens: every dispatch-related route/page (/trips/container classic + v31 shell, /trips/:id, /dispatch legacy,
   /dashboard, Load page, Parser/workspace). For each: what it shows, its actions, the API it calls, whether the
   menu reaches it. Screenshots on demo (read-only browsing).
2. Assignment paths: EVERY code path that assigns a driver/truck/trailer or creates a Trip or TripLoad (backend
   services + routes + frontend callers). For each: file:line, what it writes, which checks run (eligibility,
   Decision 10 conflicts, RBAC, audit), and whether it matches "Trip is the only assignment authority". Flag any
   path writing Load.driver_id/truck_id/trailer_id/person_id, dispatch_trips, or Load.status values outside §2.
3. Statuses: every read/write of legacy Load.status values (dispatched, assigned, in_transit, ...) or old Trip
   header statuses; which screens depend on them (incl. the v31 shell).
4. Equipment: what EQ01/EQ02 (equipment_assignment_policy, equipment_state, driver_equipment_defaults,
   equipment_current_attachments) is actually wired to today vs the doc; what a driver pick suggests today on each
   screen; how a truck swap (e.g. Penske) would record the driver's new truck today.
5. Rules vs code: table of every owner rule in Loads MASTER §0, §8-10, §13B, §13D, §14: rule, where enforced
   (file:line) or NOT ENFORCED, and any code that contradicts it.
6. Mockups: what v30/v31 contain (incl. "No Load" / Yard Movement / Truck Repositioning / Empty Trailer Movement),
   how far the v31 shell implements them, where they differ from the owner target; what exists in code for
   load-less trips (§13D City Pickup, future_movement_plans).
7. Dead / duplicate code: dispatch code nothing calls, two implementations of the same thing, GR-6 "driver"
   naming in dispatch.
8. Tests: which dispatch
