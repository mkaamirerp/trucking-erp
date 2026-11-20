# Report: company-setup page opened in incognito
- Cause: /company-setup and /account-setup were not in the app's protected-route list (apps/web/src/App.tsx), so the empty form rendered for anyone. The API already gave 401 (no data was shown or saved), but the page itself should not open.
- Fix: both paths are now protected routes: no session redirects to /login. Signed-in owners with setup pending are unaffected.
- Deployed: frontend built, nginx image rebuilt --no-cache, restarted, image prune run (9.7 GB free). Served bundle checked to contain the new rule; prefill API still 401.
- Not verified: an actual incognito browser load (no browser here). No frontend test suite for routing was run.
- Decision: 1) Please open /company-setup in incognito; expected: redirect to /login.
