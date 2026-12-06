Owner decisions 2026-12-05 — Driver Inc. worker type, ID counter, test report

1. Worker type for Driver Inc./LLC is DRIVER_INC (screen label "Driver Inc.").
   Replace CONTRACTOR_COMPANY_DRIVER everywhere — that name was removed by the
   owner (People MASTER §1A item 9). Approved worker types are now: EMPLOYEE,
   DRIVER_INC, OWNER_OPERATOR.
2. E and O share ONE running counter (owner decision). Update People MASTER §1A
   item 4: remove the "O112" example and state one counter for all series.
   Update §1A item 9 with DRIVER_INC.
3. Report only, no fixes: for each of the 17 failing tests (test_approve_check.py,
   test_hiring_edge_cases.py, test_application_compensation_after_approval.py,
   test_audit_one_trail.py), run them on the commit before the hiring screen
   (before beae054a) and on a9fe0a06. Table per test: fails before? fails now?
   same cause? If any test fails now for a new reason, list it as caused by our change.
4. Report only: who are O304 and O307 (Sofia Marin), and when and how each was
   hired (which screen or script).

Rules:
- Save this instruction verbatim under docs/owner_instructions/ and add an INDEX row first.
- Work on foundation/scenario-01.
- Do not change Demo data directly.
- Data on Demo must look real: real-looking names and every field filled. No
  "TEST-" names (owner rule for the foundation run).
- Read every test file before running it; destructive tests only with --throwaway.
- Commit and push to foundation/scenario-01. You are authorized to run git commit
  and git push. Report the commit hash.
- End with one short report: items 1–4 as DONE / PARTIAL / NOT DONE.
