# Owner instruction 2026-12-15: Turnstile sign-in dead end (saved verbatim)

Context: the owner could not sign in to Platform: "Complete the verification below, then sign in again." with no verification shown.
Cause found by Claude: TURNSTILE_SECRET_KEY is set but TURNSTILE_SITE_KEY is missing, so after 3 failures the server demands a
Turnstile check the browser cannot display. The owner's email had 3 failures from before the account existed.
Claude asked: clear the failed-attempts counter for the owner's email now, and which permanent fix: (a) add the site key to SSM
(owner copies it from Cloudflare) and restart the API, (b) code fix: demand the check only when both keys are present; recommended both.

both

Interpretation recorded by Claude: (1) clear the owner's Platform admin failed-attempts counter now; (2) code fix (b); (3) add the
Turnstile site key to SSM once the owner provides it (a).
