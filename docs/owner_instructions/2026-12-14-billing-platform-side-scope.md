# Owner instruction 2026-12-14: billing is Platform-side (saved verbatim; owner says more to come)

just rember this is platform side only thing we do is show tenant billing and plans and payment method they pay through signup if not a trial then from theor own portal to upgrade subscription then they need all payment info along with history or we process it at platform save this more to come

## 2026-12-15 · mockup into docs (saved verbatim)

> you have the file why dont you put this HTML in docs

> ok one thing there is no gpt review new rule one branch it is main all all goes into main for now so carry on

Done: [Platform billing mockup v1](../mockups/Platform_Billing_Mockup_v1.html), a standalone click-through of the Platform billing screens with sample data, linked from [Platform MASTER C3](../platform/MASTER.md#c3-screens-and-actions). Placement settled below.

## 2026-12-15 · tenant vs billing, account number (saved verbatim)

> the problem is platfrm already has tenant menu and click on it open tenants and clicking the tenant DEMO open a something different then what you are showing in your html if thi is the case claude agent will replace what demo does in platform right now so check again both code and html

> ok this is the time to discuss on tenant we can click on demo and it shows the current screen in platform good but this screen is missing one thing Account Number Like T0001 we can have a main billing screen that you created is good and what underneath all good but if we click on account T0001 this takes us to that tenant in the billing where we see the billing details of the tenenat what we have on top Menu - tenants this has a technical use may be remote access to help teanat in the future any question

> yes on 1 and 2 yes this is platform config stay seprate  on 3 usually account number has fixed lenght 4 or 5 digits T01 will look ugly

> go with  5

Questions answered: (1) billing actions and the Subscription panel move to the Billing account page; (2) Prices and trial stays its own top-menu item; (3) account number is T + 5-digit company ID. Recorded in [Platform MASTER C3](../platform/MASTER.md#c3-screens-and-actions); mockup updated to the real screens.


## 2026-12-15 · task: account numbers + Billing menu (saved verbatim)

TASK: Platform billing account numbers + Billing menu (owner decisions 2026-12-15)

0. Pull and read first
   - git pull origin main
   - docs/owner_instructions/INDEX.md and the file 2026-12-14-billing-platform-side-scope.md
     (sections dated 2026-12-15).
   - docs/platform/MASTER.md, section C3, "Owner decisions 2026-12-15 · Platform layout and
     account numbers".
   - Open docs/mockups/Platform_Billing_Mockup_v1.html in a browser. It is the layout reference.
     Existing screens appear there as built; only the parts listed below are new.

1. Account number (backend, one helper used everywhere)
   - Add this helper and use it in every response that shows a company:
       def account_number(tenant_id: int) -> str:
           return f"T{int(tenant_id):05d}"      # company 1 -> T00001, 12 -> T00012
   - Do not store it in a new column. It is derived from the company id, which is never reused.
   - Add "account_no" to the Platform tenants list and tenant detail responses, and to
     GET /api/v1/platform/billing/tenants/{tenant_id}.

2. Tenants list (apps/web/src/pages/PlatformTenantsPage.tsx)
   - Add one column "Account" right after "ID", showing account_no.
   - Include account_no in the search filter.
   - Change nothing else on this page.

3. Tenant page (apps/web/src/pages/PlatformTenantDetailPage.tsx)
   - Remove <PlatformTenantBillingPanel tenantId={tenantId} /> from the bottom of the page.
   - Under the "Tenant {id}" heading add one line:
       Billing account T00001 · <billing state label> · Open billing account →
     The link opens the billing account page (step 5). Use the existing billing state labels
     (internal / trial / trial ended / paid).
   - Unlock sign-in, Tenant metadata and the provision buttons stay exactly as they are.

4. New top-menu item "Billing" (apps/web/src/components/PlatformShellLayout.tsx)
   - Final order: Home · Tenants · Prices and trial · Billing · Global booking brokers ·
     Login failures · Unlock login.
   - Route /platform/billing: heading "Billing" with one tab, "Overview".
   - Overview shows one table of companies with these columns: Account (link to step 5),
     Company, Package chosen at signup, Status (billing state label), Trial ends or Grant
     review date.
   - Backend: add GET /api/v1/platform/billing/accounts (Platform admin session, read-only),
     returning per company: tenant_id, account_no, name, slug and the existing subscription view.
   - Register the route in app/authz/routes.py like the other Platform billing routes.

5. Billing account page, new route /platform/billing/accounts/:tenantId
   - Header: "← Billing", then "Account T00001", then "<company name> · <slug> ·
     Tenant <id> technical page" (the last part links to the tenant page).
   - Body: the existing PlatformTenantBillingPanel, moved here unchanged (subscription, internal
     grant add/revoke, billing history). Super-admin-only actions stay super-admin-only.

6. Do NOT build in this task
   - Money figures, Finance queue, invoices, payments, Record payment, e-Transfer matching
     (they need the ledger from a later phase).
   - Any change to Prices and trial.
   - Any button, message or screen not listed above. If something seems missing, report it;
     don't add it.
   - No new .md files.

7. Verify end to end on Demo through the real screens (not only tests)
   - Tenants list shows T00001 for Demo, and searching "T00001" finds it.
   - Demo's tenant page shows the Billing account line; the Subscription panel is gone from
     the bottom.
   - "Open billing account" opens Account T00001, showing the internal grant
     (review by 2027-06-15) and the billing history.
   - Billing → Overview lists every company with its account number; clicking T00001 opens
     the same account page.
   - A Platform admin who is not super admin can view these pages but cannot add or revoke
     a grant.
   - Run the existing frontend and backend tests, plus new tests for: the account number
     format, the accounts list route requiring a session, and the panel being off the
     tenant page.

8. Commit and push
   - You are authorized to run git commit and git push. Commit and push to main and report
     the commit hash.
   - Update the INDEX row for this instruction in the same commit.

9. Final report: one short report only — what changed, how you verified it on Demo, what is
   not done, decisions needed.
