# Review findings checked and fixed (2026-11-13, branch people-slice-1)
Commit: see `git log -1` on people-slice-1.
- Finding 1 REAL: fetch_company_profile swallowed every error -> a company-DB outage looked like "no profile"; the load-parser exclusion built a name-only list and cached it for 30 min (DEFAULT_TTL 1800 s). Fix: `strict=True` mode raises; load-parser exclusion and company_contact use it, so a failed read raises before anything is cached (existing callers already turn that into "exclusion unavailable"). /me and /auth/me stay soft (login must not break), logged.
- Finding 2 REAL: company phone/email could not be cleared (`value or old`). Fix: an explicitly sent blank clears, an omitted field is kept (model_fields_set); the setup page now sends "" for a cleared phone. Email has no field on the page (never sent, never cleared by it).
- Finding 3 (W9 saves into the company table) was already fixed; nothing to do.
- Tests (tools/run_tests.sh): signup + load-parser cache/exclusion/handoff files 53 passed; new: failed read raises and is not cached (then a good read is not stale), phone/email clear + omitted-kept.
- Live: api healthy, no errors; api + nginx rebuilt, image prune run, df 11G free.
- Not done: no browser check; the rate-con parse path still degrades to "exclusion unavailable" (flagged in the parse response) on a failed read, by design; step 4 (platform_users duplicates) still open.
