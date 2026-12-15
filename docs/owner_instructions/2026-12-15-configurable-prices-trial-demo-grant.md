# Owner instruction 2026-12-15: configurable prices and trial, Demo grant (saved verbatim)

Context: Claude asked for D2 (plans, prices, per-seat or not, 14 or 30-day trial) to build the plan catalogue, and D6 (approve marking Demo as an internal non-billable company; Demo's own trial ended 2026-12-05).

yes do it all prices are configurable from platform and trial period

Interpretation recorded by Claude: D2 = no prices fixed in code; package prices and the trial length are set by the Platform operator in Platform Admin (versioned, audited). D6 = approved: Demo gets an explicit internal non-billable grant tied to its company id (no slug bypass).

## 2026-12-15 · fresh sign-in must not lose the work (saved verbatim)

> ok on platform timeout on login I was working on pacakge and i get this message which is good but you worked on something then this message then it is all lost tenenat is logged out and show you singn in screen but platform logged out at servr but screen remain the same For safety, sign out and sign in again (with the emailed code) before this change: your last sign-in was more than 15 minutes ago.

Done 2026-12-15: when a price or grant change is refused for an old sign-in, a dialog opens over the same page asking for password + emailed code; after confirming, the same request is repeated and the form is kept. Cancel keeps the form unsaved. Frontend only (platformAdminFetch.ts, PlatformShellLayout.tsx).

## 2026-12-15 · price list display fixes (saved verbatim)

> 1 i ws just testing it so it does not matter but go with rest of the fix

(Answer to my question about the yearly price being higher than 12 months of monthly: it was a test, no change. "Rest of the fix" = Enterprise shows "custom" instead of "0 trucks, 0 seats"; "1 seat" singular; thousands separator in prices.)

Done 2026-12-15: display only (PlatformCataloguePage.tsx), stored prices untouched.
