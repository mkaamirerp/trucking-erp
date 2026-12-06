TASK (foundation/scenario-01): Scenario 01 reset ("rewind") — Demo only, test tool.
Save this instruction verbatim in docs/owner_instructions/ with an INDEX row BEFORE starting. No assumptions.

OWNER GOAL: re-run the Dispatch -> delivery -> fuel/tolls -> payroll chain as often as needed, from the same start.
KEEP: company, users, people (Alex, Blair) with their approvals/roles/compensation, trucks 101/201, trailers, fuel
cards, yard, and the parsed loads (no re-parsing, no re-adding drivers or equipment).
REWIND: everything from dispatching on — trips, trip loads, assignments, stops/events, custody, final delivery, PODs,
imported fuel and toll batches/transactions (incl. manual samples), mileage/hours entries, POD reviews, pay runs.
After reset the loads are unassigned and show on the Dispatch screen.

HOW (snapshot, preferred):
1. Bring Demo to the start state once (if today's data can't be cleanly rewound to it, say how you will get there and
   wait for my OK). Save it as the baseline: pg_dump of tenant_demo (and any platform rows the tenant needs) to
   /home/admin/f01/scenario01_baseline.dump, plus a short manifest (date, alembic head, row counts per table).
2. tools/scenario01_reset.sh:
   - refuses unless the target is tenant_demo on this server; requires typing RESET-SCENARIO-01;
   - first saves the CURRENT state to /home/admin/f01/before_reset_<timestamp>.dump (so a reset can be undone);
   - restores the baseline, then runs tenant migrations to head (baseline may be older than the code);
   - prints the row counts and compares them with the manifest; stops loudly on any mismatch.
   - Header comment: test tool for Demo only, never for production.
3. Uploaded files (BVD samples, POD PDFs) live in storage, not only the DB: rewind the storage folders for the rewound
   records too, or list why not.

PROOF: run the reset twice in a row on Demo: after each, Dispatch shows the same unassigned loads, people/equipment
unchanged, no trips/fuel/tolls/pay runs. Then do one quick assign to prove the flow still works, and reset again.

DONE: commit and push the script and docs to foundation/scenario-01 (authorized). Report the hash, the baseline
manifest, and how long a reset takes. One short report, then stop.

## Owner answer (2026-12-05, verbatim)

> ok this is a dev box so there is no need to backup and next time run everything on Demo no through away at this time once we are in production we do all the carefull things use real user I am not worried about load or trip cointer at all my concern is logic is right

## Owner change (2026-12-05, verbatim)

> ok on rest tolls and fuel remain the same we dont have to reparse again and again I will give you a toll bill too on OO change the plate number to PB48591 all we are going to do is reset the database entries for fuel toll and other things so we can dispatch the same load again and again because this is foundation once it is done then we add different logics one by one reset test logic again reset and test i hope you got my point

## Owner follow-up (2026-12-05, verbatim; after the report that the toll bill could not be parsed)

> for that reason we have to hyderate the tolls
