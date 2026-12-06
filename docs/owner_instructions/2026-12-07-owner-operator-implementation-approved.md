# Owner-Operator application: decisions approved, implementation authorized (2026-12-07)

Verbatim:

Mileage investigation and integration plan reviewed. The following decisions are approved.

**1. Odometer standard**

- Use kilometres as the canonical Fleet odometer storage unit.
- Applicant can enter KM or Miles.
- Preserve the original value and unit in the application snapshot.
- Convert to kilometres when prefilling the existing Assets form.
- Label the Fleet odometer fields clearly.
- Do not silently reinterpret existing non-null odometer values from other tenants.
- No new database column or migration is authorized. Report any unavoidable schema dependency before proceeding.
- Payroll mileage and rates remain unchanged.

**2. Owner-Operator classification**

For this implementation:

- Application type: `OWNER_OPERATOR`
- Requested occupational role: `DRIVER`
- Employment relationship: `owner_operator`
- Payee worker type: `OWNER_OPERATOR`

Reuse the existing driving application, DL parser, validation, documents and approval workflow.

Review DRIVER-only conditions individually. Do not blindly replace conditions or bypass existing checks.

Non-driving Owner-Operators are future work.

**3. Trailer ownership history**

Out of scope. Record the existing gap in Fleet documentation. Reuse current ownership and VIN validation. No new table.

**4. Proceed with the previously approved integration plan**

- Preserve the existing application layout and sequence.
- Add only the approved conditional company and equipment fields.
- Reuse existing corporation fields and extend their transfer into the existing Payee record for Owner-Operators.
- Capture trailer contribution once and prefill existing hiring terms.
- Reuse existing application document storage and Asset AI registration parser.
- Use controlled equipment document types and applicant-token security with application-level and tenant-level rate limiting.
- Retrieve approved equipment information through the existing Assets creation workflow.
- No automatic asset creation.
- No duplicate authoritative fields.
- No separate application engine.

**5. Golden Rules**

All six Golden Rules are mandatory. Read and reconcile the affected MASTER documents before implementation. Update the canonical documentation with these approved decisions.

Do not work in isolation. Preserve existing People, Fleet, Dispatch, Payroll, Fuel and Tolls functionality.

**6. Acceptance testing**

Enable controlled Owner-Operator invitations on Demo.

Perform real browser testing on the running containers, not just pytest:

- Company Driver application remains unchanged.
- Driver Inc. company information works.
- Owner-Operator invitation opens the existing application with the approved additional fields.
- Truck-only and truck-and-trailer scenarios.
- Manual entry and optional registration parsing.
- Save draft, reopen, submit and review.
- Corporation information reaches the existing Payee record at approval.
- Approved equipment information is available in Assets without retyping.
- No automatic asset creation or premature Dispatch assignment.
- Verify tenant isolation, permissions and existing functionality.

Use realistic Demo data.

Keep the existing signature-workflow gap visible; do not bypass it or claim that signed-agreement clearance has been implemented.

Implementation is authorized within this scope. No further investigation report is required unless a new blocker or conflicting requirement is discovered.

Report actual results, screenshots, changed files, tests, commit hashes and remaining gaps. Keep the owner instruction PARTIAL until owner acceptance.
