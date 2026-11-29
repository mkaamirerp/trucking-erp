# Demo write-flow check (API as dev admin, no browser, background) — 22/22 passed

- Branch `people-slice-1`; no code changed. Script and log are in the session scratchpad (not in the repo).
- Reads on the split People modules (person detail, compensation setup with payroll not wired, driver-role configuration, hire packets, people documents, audit log): all 200.
- Core PATCH of person 3 `emergency_contact_name` then restored to the original: changed, restored, audit log grew (6 entries).
- Lifecycle: suspend removed person 3 from `/people-roster`; reactivate put them back (row 1 roster rule works live).
- Access Policies (row 17): created a temporary policy copied from an existing one, deleted it, confirmed gone.
- Trip 1 assignment re-sent unchanged (`PUT /trips/1/assignment`): 200 (person-based eligibility path).
- Left behind on demo: audit rows for the patch, suspend and reactivate (audit is append-only). Person 3 is ACTIVE with the original field value; no policy remains.
- Not covered: UI rendering, new-person creation (frozen), document upload, onboarding approval writes, pay runs (payroll not wired).
