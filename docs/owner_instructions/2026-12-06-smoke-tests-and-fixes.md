# Dispatch smoke tests on Demo, remove is_sample, fix two stale tests (2026-12-06)

Verbatim:

Regarding your consolidation report and the outstanding questions:

**1. Dispatch smoke tests**

Yes, run the targeted smoke tests covering:

- Load assignment.
- Multiple Loads per Trip.
- Multiple Trips per Load.
- Freight custody.
- Yard handoff.
- Future movement planning.
- Trip cancellation.
- Load cancellation.

Our global rule is that all application testing is performed against Demo. Demo was specifically created for this purpose. Do not create another test environment.

Read every test before running it. Do not delete or reset existing Demo records without approval.

**2. Sample-specific functionality**

Remove the is_sample flag and the Demo sample checkbox from the application. The required schema change is approved. Preserve transaction provenance, source information and existing business data.

Scenario-specific logic belongs in test tooling, not the application.

**3. Two stale tests**

Fix both foundation-only failing tests by updating their fixtures to match the current approved business rules.

Do not change or weaken business rules to make tests pass.

Do not attempt to repair the entire historical test suite. Record existing failures separately.

**4. Driver Work Details**

We deliberately removed Driver Work Details.

Do not restore the Driver Setup card, mandatory work-details record or any additional final-approval blocker for it.

Follow the existing approved hiring and compensation design.

**5. Preserve existing functionality**

- Preserve Combined and Segmented hiring authorities.
- Preserve the existing Dispatch logic.
- Preserve the centralized audit system.
- Preserve financial-history deletion restrictions.
- Follow all Six Golden Rules.

**6. Completion**

Save this instruction verbatim in docs/owner_instructions/ and update the INDEX before starting.

Complete the outstanding items, commit and push the foundation changes, and report the results.

If a deployment is required to perform the actual Demo tests, report its scope first.

Do not merge into main yet.

No unrelated changes, no redesign and no assumptions.
