# 2026-12-07 — Expire the applicant invite link on submit (owner decision 2026-12-03), then finish terminal tests (saved summary of the pasted instruction)

Change only: app/routers/application_onboarding.py
1. Add APPLICATION_SUBMITTED_MESSAGE = "Your application was submitted. The company will contact you." next to APPLICATION_PROCESSED_MESSAGE.
2. _get_application_and_access_by_token: (2a) revoked-token branch: guard application_id not None; after the closed check, an invite-purpose token on a SUBMITTED application raises 410 with that message. (2b) live-token path: invite-purpose token + SUBMITTED application raises 410 with that message (also closes pre-existing submitted apps, e.g. 414).
3. Revoke invite tokens only (purpose=TOKEN_PURPOSE_INVITE) right after freeze_intake_submitted_snapshot(app) in update_applicant_application and in save_applicant_intake (DRAFT branch). document_resume and dl_capture untouched.
Frontend: no change.
4. Deploy (AGENTS.md rule), then Demo tests: d new invite→draft→submit→same link 410 with message, token revoked_at set; d2 application 414 old link 410; e request documents on submitted app: document link opens, accepts one upload, old invite link still 410; f pre-migration unused DRAFT invite still opens; g rolled-back bad inserts refused (agreement token w/o agreement_id, invite token w/o application_id, terms_snapshot update); h Onboarding and People open in browser, no API log errors.
5. Authorized to commit and push to main: code change + this file + INDEX row. End with one short report: commit hash, d–h table, test data IDs left on Demo, df -h /.
