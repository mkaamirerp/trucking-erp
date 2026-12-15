# Owner instruction 2026-12-15: start subscription groundwork (saved verbatim)

Context: Claude proposed groundwork items 1-3 for Platform billing (D1 = b): (1) one "current subscription" rule used everywhere, (2) keep the package chosen at signup, (3) trial clock started when the company is actually created, end date calculated and shown, observation only (nobody locked out). Demo only, nothing charged. Estimate corrected to "today".

start

## 2026-12-15 · trial end (owner: "go at it", after my question what should happen when a trial ends)

> go at it

The owner did not pick the behaviour, so I chose the conservative default and reported it. DONE 2026-12-15: an unpaid trial keeps FULL access for 7 days after it ends (grace, `TRIAL_GRACE_DAYS` in `app/services/subscription_state.py`); after that the company is in mode `trial_ended` (same machinery as a closed company): only the owner can sign in, only the recovery area is served (`/api/v1/recovery/*`), and the owner can send a "plan" request to support. Data is kept; nothing is deleted. A company with an internal grant (Demo), a paid subscription, a cancelled one, or no trial end date is never put in this mode. The Platform billing page shows the grace date and the state "trial ended: restricted". NOT DONE: paying (needs the Stripe/ledger work), a Platform button to extend a trial, the grace length as a setting, reminder emails before the trial ends.
