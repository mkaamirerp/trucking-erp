# Fleet registration upload — branch people-slice-1, commits 7f79c5d + 0fe1c73 (pushed). NOT LIVE ON DEMO: migration blocked, see below.
- Built: migration `fr01_registration_owner_names` (2 text cols on trucks+trailers; up/down tested); `POST /trucks|trailers/registration-read` and `/{id}/registration-document` (authz manage); Claude read, high-confidence only, VIN check digit + local second opinion + NHTSA, cross-checks; sideways scans straightened and re-read; web upload box, accordions, no outside-click close, Save top+bottom, owner fields, VIN button removed.
- Claude call is Fleet's own (`call_claude`): the shared helper forces `tool_choice`, which claude-sonnet-5-5 rejects (400). Load parser untouched. Key present in container (boolean checked).
- Tests (tools/run_tests.sh): fleet registration 55 + owner-name migration 3 pass; web Fleet 60 pass; broad backend run: only old failures (driver person_id 61, load_number 21, stale pin 5, authz 2). Full web: 5 old fails (Signup, Fuel).
- Live read of the sample, 3 runs, 30-37 s: VIN 1XKYD49X9FJ973044 filled and correct 3/3; year, make, colour, fuel, model/engine (NHTSA) correct; axles blank always; plate, plate region, owners filled in some runs, blank in others (confidence varies). Without straightening only 3 fields.
- DEPLOY STOPPED: rebuilt, then `tenant_upgrade_head.sh` preflight on tenant_demo FAILED: FK `tenant_users.person_id -> people` lacks tenant_id (People/auth table, pre-existing, not mine). I did not bypass it. Because the new code needs the columns, I rebuilt demo from 95a8bf2 (pre-feature): healthy, tenant_demo untouched at cp01. Backup: /home/admin/backups/tenant_demo_20261115-0858_pre_fr01.sql.gz.
Decisions: 1) Clear the preflight how: (a) People change to make that FK tenant-scoped (STOP rule, your approval), or (b) one-time exception for tenant_demo? 2) Then I run: git switch people-slice-1; scripts/rebuild.sh; docker image prune -f; the documented demo upgrade command (Fleet pages error in the gap between rebuild and migration).
MORNING CHECKLIST (after step 2 above is done):
1. Demo > Fleet > Add Truck: the form opens with "Required details" open, other sections closed, Save at top and bottom.
2. Click "Upload registration", upload the sample, watch the three progress steps (about 30 s).
3. Check the filled fields and warnings against the registration; the VIN field is highlighted.
4. Click outside the panel (nothing closes), type something, click X (it asks first). "I don't have a registration" gives the manual form.
5. Fill the required fields by hand and save a truck; reopen it: the two owner names are on the edit form.
6. Repeat on Add Trailer (year, make, model, plate, owners only).
