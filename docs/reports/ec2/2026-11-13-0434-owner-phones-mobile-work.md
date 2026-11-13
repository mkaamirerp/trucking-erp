# Owner phones: Mobile + Work at signup, People sync (2026-11-13, branch people-slice-1)
Commit: see `git log -1` on people-slice-1.
- Signup (/create-workspace, /signup schema, draft cookie): mobile_phone + work_phone, each optional, at least one required; 7–15 digits, CA/US need 10 digits (or +country code); availability check runs per field; helper line added.
- /verify-otp: both normalised with to_e164 -> owner's people.mobile_phone / work_phone (both _seed_tenant_creator call sites; backfill site only knows the platform phone, so it writes it to mobile_phone); legacy people.phone untouched. Platform owner phone = work, else mobile.
- Sync: trigger = change to mobile_phone or work_phone (phone no longer syncs); same work-first rule; never blanks platform phone. Owner's People phones stored E.164 on save (others as typed). Company phone field on /account-setup: company's own, E.164, never synced.
- Tests (tools/run_tests.sh, owner-sync + signup files): 65 passed — mobile only/work only/both/neither, People PATCH with mobile/work (form shape), legacy phone no sync, non-owner nothing, company phone isolated.
- Live (lived39286, same patch_person_core as the form, run in api container; platform.phone before/after): 14165550142 -> mobile typed 4165550142 => +14165550142; + work (905) 555-0100 => +19055550100; work cleared => +14165550142; both cleared => stays +14165550142 (NOT NULL). People restored; platform phone left at E.164 form.
- Legacy people.phone still used by: People list/search (people_workspace.py ~301, ~1190), driver search (routers/drivers.py ~137), People form "whatsapp" row writes it, intake overlay (schemas/people_workspace.py ~101). Unchanged.
- api + nginx rebuilt, image prune run, df 11G free. Docs: TENANT_IDENTITY_MODEL.md, TODO.md phone section updated.
- Not done: no browser check of the new phone fields; existing owners (live/demo) not backfilled; the live check was in-process (no login credentials), not through HTTP.
Decisions: 1) Backfill site writes platform phone as mobile_phone: OK? 2) Migrate/drop legacy people.phone (TODO 2b)?
