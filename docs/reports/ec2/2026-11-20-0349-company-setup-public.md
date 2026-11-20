# Report: company-setup open to the internet
- Branch people-slice-1; commit hash in git log (message "company-setup: require owner session").
- Cause: /api/v1/public/company-setup/{prefill,document,w9-upload} and POST company-setup trusted the Host subdomain only. Live check: prefill returned owner name, email and company address with no login. POST and W9 upload could also write.
- Fix: all four now require the signed-in workspace owner whose session tenant matches the Host (401 no session, 403 other user or other workspace). app/routers/public_signup.py; labels in app/authz/routes.py.
- Test: tests/test_signup_draft_until_otp.py now asserts 401 on all four routes without a session and 200 for the owner. Whole file: 37 passed with `--throwaway` (this file is in the throwaway group: it creates companies).
- Owner instruction item 1 (close the page): DONE in code. NOT DONE on demo: not rebuilt, since docker is off limits without your word.
- Decisions: 1) Rebuild and deploy the backend to demo now? 2) The signup flow also leaves the owner's info on any workspace page that is public; want an audit of every other /public route for the same host-only trust?
