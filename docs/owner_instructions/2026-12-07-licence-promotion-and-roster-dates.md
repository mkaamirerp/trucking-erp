# Owner instruction 2026-12-07 — Licence promotion at final approval and roster date fix (verbatim)

Both bug fixes are approved.

**1. Licence promotion at final approval**
Reuse the existing `apply_credentials_from_intake` service.
- Promote verified licence information into the existing `person_credentials` table during final approval.
- Ensure it runs exactly once within the approval transaction.
- Preserve existing credential uniqueness and one-current-CDL rules.
- Verify issue and expiry date validation.
- Do not blindly change `promote_intake_on_approve` to True if that duplicates other promotion operations.
- No new fields, tables or duplicate licence storage.

**2. Roster date corruption**
Remove the future-date clamping in `app/schemas/driver.py`.
Separate input validation from output serialization.
The API must return the actual authoritative stored dates. Do not modify dates to satisfy legacy output validators.
Future licence expiry dates and approved future hire dates must be returned accurately.
Check all consumers of the affected schema.

**3. Existing Demo records**
Do not blindly backfill Person 137. The submitted licence dates are known to be incorrect.
Use the existing authorized credential correction workflow with verified fixture information, preserving the original application snapshot and audit history.
Identify other affected People records through a read-only query. No bulk backfill without approval.

**4. Testing**
Terminal-based testing against the actual running Demo containers, using real authenticated Demo accounts.
Verify:
- Company Driver final approval.
- Driver Inc. final approval.
- Owner-Operator final approval.
- Correct licence promotion into person_credentials.
- No duplicate credentials.
- Correct dates in People and the roster API.
- Future licence expiry dates remain unchanged.
- Invalid licence dates are handled correctly.
- Original application history remains intact.
Follow all six Golden Rules.
Commit and push to main, deploy to Demo and report actual results.

**5. Next task**
After completing these two fixes, continue with the previously requested investigation of the remaining Onboarding and HR workflow: offer generation, sending, digital signature, TD1, direct deposit, offer lifecycle and final approval enforcement.
Investigation only for the offer workflow until its integration plan is approved.
Do not start New Assets or Dispatch D01.1 yet.
