# Owner instruction 2026-12-16: fleet add truck, registration upload fails (saved verbatim)

> ok i am doing fleet ad a truck uploaded a registration and i get this rror message
> "Start with your registration / Upload it and we'll fill in the truck for you. It only takes a few seconds. / Not authenticated"

1. Cause: the 30-minute access cookie had expired and this request did not renew it. Fix: every signed-in request renews once and retries. DONE 2026-12-16, not yet deployed.
