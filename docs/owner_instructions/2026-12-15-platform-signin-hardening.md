# Owner instruction 2026-12-15: Platform sign-in hardening (saved verbatim)

Context: the owner pasted five findings about Platform sign-in and asked Claude to check them. Claude confirmed all five against code
and the live server: (1) per-IP login limit shared by everyone because the API sees only nginx's address (also records nginx's address
in sign-in history; customer workspace logins use the same limiter); (2) must_change_password is never enforced; (3) logout only
deletes the browser cookie, a copied cookie works up to 8 hours, and publishing prices/grants has no fresh sign-in step; (4) the
captcha needs TURNSTILE_SITE_KEY (missing, so Platform sign-in currently has no captcha); (5) any Platform admin can unlock any other
admin. Claude proposed: item 1 trust nginx's address header, item 2 (4) add the Turnstile site key (needs the owner's public key),
item 3 server-side logout + fresh sign-in before price/grant changes, item 4 enforce must-change-password + super-admin-only unlock.

just do any all in any order

Interpretation recorded by Claude: do every item that can be done now (findings 1, 2, 3, 5 and the fresh sign-in step); finding 4 stays
open until the owner provides the public Cloudflare Turnstile site key.

## 2026-12-15 · who unlocks sign-in (saved verbatim)

> no tenant is to unlock tenant admin only if account is completly locked read the docs there is a rule that tenant deal with their own lock unlock issues

> yes you can write it down but what i aasked you is can an tenant admin or authorized user can unlock the user account on tenant in our case demo

Done: the rule is written in docs/platform/MASTER.md (Platform scope, next to the centralized login-security paragraph). Answer to the question given in the terminal (2026-12-15).

## 2026-12-15 · forgot password has no limit (saved verbatim)

> ok one more ting forget password remove the limit because forget password send a link to reset it

Done 2026-12-15: forgot-password no longer has the 3-per-hour-per-email or 5-per-15-minutes-per-network caps, and it is no longer refused when the sign-in limit is full.

## 2026-12-15 · bot guard on forgot password + investigate the four failing tests (saved verbatim)

> ok add this just use your AI mind to block bots or human for that reason and what are those four affected test failed investigate and here is some instruction do it when you feel like it

Done 2026-12-15: silent bot guard on forgot-password (1 email per account per minute, 10 per hour, 30 per 15 min per network address; same generic 200, nothing sent, logged). The four failing tests were stale test stand-ins (three did not accept the `allow_restricted` argument; one mock database could not be awaited by the subscription lookup) and are fixed. The pasted Tenants-list task is saved above.

## 2026-12-15 · forgot password: send the reset email in the background (task summary, pasted by owner)

Pasted task: in `app/routers/auth.py` only: add `BackgroundTasks`; add `_send_reset_email_safely(to, reset_link)`; the route takes `background_tasks` and queues the send instead of awaiting it (same generic message, same bot guard, same token saving) so a real account answers as fast as an unknown one; tests (slow 2 s send returns well under 2 s and still sends once; unknown email 200, same message, no send; existing tests updated); verify on Demo by timing 3 requests for a made-up address and 3 for the dev admin's own address, and check the real address gets the email and the link works; commit and push to main, report hash, update INDEX row, no new .md files; one short report.
Done 2026-12-15 (see INDEX).
