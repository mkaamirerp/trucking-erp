# Dispatch V28 wiring investigation (report only) (2026-12-06)

Verbatim:

Before we start wiring the Dispatch screen, I need a complete investigation and report. No code changes at this stage.

**References:**
- `docs/load_trip/dispatch_mockup_v28_parser_fields.html`
- `docs/load_trip/MASTER.md` — including §0, §9A, §12, §12E, §13, §13A and §13B.
- `docs/architecture/GOLDEN_RULES.md`
- `docs/payroll_settlements/MASTER.md` — operational and compensation dependencies.

Open the V28 HTML and examine every component, button, link, dropdown, popup, shortcut and displayed data field.

Compare each one against the current frontend, backend, API endpoints, services and database models.

Classify everything into these categories:

**A. Wired and working**
The functionality exists and is connected to the Dispatch screen.

**B. Exists but not wired**
The functionality already exists elsewhere in the application or backend and only needs to be connected to Dispatch.

**C. Partially implemented**
Some code exists, but the functionality is incomplete or has known gaps.

**D. Does not exist**
The mockup contains the functionality, but no corresponding implementation exists in the application.

**E. Exists in the application but missing from V28**
Existing functionality that our mockup does not represent.

Investigate the entire screen, including:

- Driver cards and shortcuts.
- Load cards in every status.
- Assignment and drag-and-drop.
- Dispatch to driver.
- Reassign.
- Cancel.
- Split Load.
- New Leg and onward dispatch.
- Add another Load.
- Trip ends at.
- Pickup and delivery milestones.
- Yard arrivals and handovers.
- Freight custody.
- Equipment assignments.
- POD and documents.
- Mileage and location.
- Messaging.
- Search, filters and toolbar controls.

For every item, provide:

1. Functionality name.
2. Current classification (A–E).
3. Existing frontend file/component.
4. Existing backend service and API endpoint.
5. Database support.
6. Relevant MASTER file and section.
7. What is missing or needs correction.
8. Whether it affects Dispatch, Fleet, People, Payroll or another module.
9. Whether its business rules are already approved or a decision is still required.

Distinguish actual verified functionality from functionality that merely has code or an endpoint. Do not assume something works because a service exists.

Identify existing reusable functionality so we do not build duplicate systems.

At the end, recommend the implementation order based on dependencies so we can wire and test the Dispatch chain one action at a time.

Investigation and report only. No code changes, database changes, migrations or deployment.
