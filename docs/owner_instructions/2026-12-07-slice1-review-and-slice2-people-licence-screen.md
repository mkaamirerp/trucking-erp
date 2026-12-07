# Owner instruction 2026-12-07 — review of commit e9755d1e and slice 2 (People licence screen)

Reviewed commit e9755d1e.

The licence backend has substantially improved. Proceed to slice 2, the People-side licence screen, subject to the following remaining corrections.

1. Temporary licence evidence

The authorization service must verify the exact evidence version that was reviewed, not merely the existence of any active file under the same document.

Replacing or removing verified evidence must invalidate its verification until reviewed again.

Investigate how to achieve this using existing document-version and audit infrastructure. Do not introduce another table without approval.

2. Shared validation

Complete country and jurisdiction validation. A nonempty unrecognized region or an arbitrary two-letter country code must not automatically be considered valid.

Keep licence class versus equipment, restrictions, conditions and jurisdiction-specific operational policies recorded as outstanding Safety requirements.

Do not invent those policies.

3. Dispatch functional testing

Your explanation that an assigned trip with a lapsed licence cannot be produced through the API is not accepted.

Use a controlled Demo fixture:

- Assign a driver with a valid licence.
- Change the licence expiry through the authorized People correction API.
- Attempt to start the assigned trip.
- Verify refusal and unchanged assignment and freight custody.
- Restore the original licence information.
- Verify successful execution start.

No direct database inserts or updates.

Complete the outstanding Dispatch enforcement path inventory without starting D01.1.

4. Regression failures

Record the 11 baseline failures in TODO.md with the affected test names and comparison evidence.

Investigate whether the removed /drivers create route predates your changes.

Do not restore obsolete Driver creation functionality merely to satisfy outdated tests.

5. Proceed with slice 2 — People licence screen

Use the existing People profile.

Provide:

- Current driving licence information.
- Current licence images.
- Edit/correct existing licence information.
- Renew/replace licence.
- Upload front and back images.
- Existing DL parser with hydrated fields.
- Manual correction of extracted values.
- Review and save.
- Temporary licence upload and verification.
- Derived driving authorization status.
- Licence history using existing historical credential and document records.

Clearly distinguish correction from renewal.

Do not redesign the People profile or create a separate licence management module.

Complete frontend integration and deploy to Demo for owner visual acceptance.

6. Scope

Do not start agreement migrations or slice 3 yet.

Fleet audit, New Assets and Dispatch D01.1 remain deferred.

Maintain disk hygiene, existing RBAC, tenant isolation and all six Golden Rules.

Update the MASTER documents and INDEX accurately.

Report actual terminal and frontend verification results, changed files and commit hashes.

Do not mark the complete licence workflow DONE until the People screen has been visually accepted by the owner.

END OF INSTRUCTION.
