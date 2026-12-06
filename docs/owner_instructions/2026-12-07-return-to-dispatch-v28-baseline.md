# Return to Dispatch: V28 baseline, Create Load goes to Dispatch, Dashboard read-only (2026-12-06)

Verbatim:

We are now returning to Dispatch. Payroll is sufficient for our current purpose.

Use `dispatch_mockup_v28_parser_fields.html` as our Dispatch design baseline.

**Required references:**

- `docs/load_trip/MASTER.md`
  - §0.1 — Load creation workflow.
  - §0.2 — Load status and operator terminology.
  - §0.3 — Load identifiers.
  - §0.4 — Dispatch, assignment and Dashboard separation.
  - §0.5 — Rates and currency.
- `docs/owner_instructions/2026-12-04-load-entry-and-rate-decisions.md`.
- `docs/architecture/GOLDEN_RULES.md`.

**1. Dispatch screen design**

Follow the V28 HTML faithfully:

- Compact driver cards on the left.
- Load accordion cards in the middle.
- Messages on the right.
- Original spacing, colours, typography and layout.
- Pickup and delivery information side by side.
- Pickup and delivery reference numbers.
- Required trailer type, size and temperature.
- Consistent commercial Load information regardless of its operational status.

Connect the existing live data. Do not display hardcoded mockup data or invent missing information.

**2. Correct Load creation behavior**

When I click Create Load from the Parser, whether the information was parsed by AI or entered manually:

- Create the Load using the existing workflow.
- Navigate directly to Dispatch.
- Show the newly created Load under Unassigned immediately.
- Do not navigate to Dashboard or require another Mark Ready action.
- Do not automatically create a Trip or assign a driver.

This supersedes the older post-creation navigation instruction in MASTER §0.1. Update that documentation accordingly.

**3. Dashboard is read-only**

Follow MASTER §0.4.

Dashboard is a monitoring screen. Dispatch is the operational working screen. Move the operational functionality to Dispatch without creating duplicate logic.

Do not revive the deprecated Dispatch implementation.

**4. Scope**

For now, concentrate on the Dispatch screen foundation and the corrected Load creation behavior.

Do not implement new Reassign, Cancel, New Leg, Split Load, Add Another Load or recovery workflows yet. We will work on these individually after I approve the Dispatch screen.

Preserve existing working functionality and backend business rules.

Deploy to Demo and let me review the actual screen. Test through the application, not just unit tests.

Save this instruction verbatim and update the INDEX. Do not mark the visual design approved until I personally review it.
