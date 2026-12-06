# Owner instruction 2026-12-07 — Owner-Operator remaining acceptance checks (verbatim)

Owner-Operator implementation review — remaining acceptance checks.

Keep the instruction PARTIAL.

**Testing method:** All functional and integration tests must be performed from the terminal against the actual running Demo containers, using real Demo accounts, authenticated APIs and database verification. No exhaustive browser testing. The owner will perform visual acceptance.

### 1. Establish the regression baseline
You modified app/authz/routes.py and introduced new endpoints, including /trucks/application-equipment.
- Identify the exact routes causing the route-inventory failure.
- Compare failures at baseline commit 509e91dd and implementation commit 0e04937d under equivalent test conditions.
- Do the same for test_applicant_file_access.py.
- Fix any regressions introduced by this implementation.
- The five hiring-edge-case failures have already been demonstrated as pre-existing.
Do not classify a failure as pre-existing without evidence. Do not revert or disrupt the running Demo deployment to establish the baseline.

### 2. Complete the missing Demo scenarios
- Company Driver regression.
- Driver Inc. regression.
- Owner-Operator with truck only, manual entry and no optional equipment documents.
- Required-field validation.
- Invalid odometer values, including NaN, Infinity and negative values.
- Verify equipment documents can be retrieved from the application and attached to the registered asset without re-uploading.
- Verify original application evidence remains intact.

### 3. Dispatch integration
Using existing Person 137, Truck 14 and Trailer 3:
- Verify Person 137 meets the relevant Dispatch driver-list criteria.
- Confirm whether the person appears in the Dispatch Drivers panel's underlying API response.
- Verify truck and trailer ownership are correctly recognized.
- Confirm no automatic operational equipment assignment was created during hiring or Fleet registration.
- Check actual load-assignment eligibility and report any blocker.
Do not bypass the signed-agreement requirement. Do not implement Dispatch D01.1 as part of this task. Ownership is not operational assignment.

### 4. Submitted application link
Reopen the original application link after submission. Report the actual HTTP response and the exact user-facing message. The intended meaning should be that the application has been successfully submitted and no further action is required from the applicant. It must not misleadingly tell an applicant whose application was already submitted to request a new invitation. Preserve the submitted application lock.

### 5. Authorization and tenant isolation
- Test lower-privilege permissions using an authorized Demo account, if available.
- Verify permissions for the new application-equipment endpoint and applicant document access.
- Distinguish invalid tenant-host rejection from actual cross-tenant record isolation.
- Report any tests that cannot be performed.

### 6. Fleet audit gap
Missing audit records for truck and trailer creation are an existing GR-5 compliance gap. Record this in the Fleet documentation as a separate open item. Identify the affected create endpoints and existing audit service. Do not implement the audit changes in this slice until the owner approves the scope.

### 7. Odometer and release controls
- Confirm existing odometer values with unknown units are not silently reinterpreted as kilometres.
- Confirm how the Owner-Operator invitation is restricted to controlled Demo testing before production acceptance.

### 8. Final report
Provide expected result, actual result, PASS/FAIL/BLOCKED, relevant record IDs and evidence. Use terminal-based testing against running Demo containers. Automated regression tests supplement this testing but do not replace it.

No new tables, columns, migrations, unrelated changes or duplicated authoritative fields. Keep the instruction PARTIAL until owner acceptance.
