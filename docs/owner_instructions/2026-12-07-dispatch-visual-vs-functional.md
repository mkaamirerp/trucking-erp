# Dispatch: visual design versus functional implementation (2026-12-06)

Verbatim:

**Important — Visual design versus functional implementation**

The V28 HTML is our visual design reference. Not every button, action, popup or component in the mockup is wired to a working backend.

At this stage:

- Preserve the approved layout and visual structure.
- Connect existing working functionality and live data.
- Keep unimplemented actions visible where appropriate, but disabled. Do not simulate successful operations.
- Do not remove existing working functionality.
- Do not implement new workflows simply because a button exists in the HTML.
- Do not copy the mockup's simulated JavaScript business logic into the application.

We will wire Reassign, Cancel, New Leg, Split Load, Add Another Load, yard handover and other operational actions one at a time.

For each action, we will consult the relevant sections of `docs/load_trip/MASTER.md`, agree on its behavior, implement it, and test the complete Dispatch-to-Payroll chain.

For now, focus on the Dispatch screen design, existing functionality, live data and Create Load → Dispatch → Unassigned navigation.

Do not go beyond this scope.
