# Report: company-setup stuck on "Loading session"
- Cause: my last fix made /company-setup a protected route, but MeProvider (apps/web/src/hooks/useMe.tsx) still listed both setup paths as public, so it never loaded the user and the app waited forever.
- Fix: removed /company-setup and /account-setup from that public list. Signed-in owner: session loads, page opens. No session: redirect to /login.
- Deployed: frontend build OK, nginx rebuilt --no-cache and restarted, prune run. Served bundle has the change.
- Not verified: no browser on this server, so neither the signed-in nor the incognito page was opened. `tsc` shows existing type errors (zxcvbn types and others), unrelated to this change.
- Decision: 1) Please reload both (signed in, and incognito) and tell me what you see.
