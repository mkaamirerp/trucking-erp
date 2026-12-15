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

## 2026-12-15 · task: three small fixes to the billing screens (saved verbatim)

TASK: three small fixes to the Platform billing screens (follow-up to commit f91ed53)

Read first: git pull origin main. Change only what is listed below.

1. Account page loads the same data twice
   apps/web/src/components/PlatformTenantBillingPanel.tsx
   - Change the signature to:
       export default function PlatformTenantBillingPanel(
         { tenantId, onLoaded }: { tenantId: number; onLoaded?: (b: TenantBilling) => void }) {
   - In load(), replace the setB(...) line with:
       const d = await platformAdminJson<TenantBilling>(`/platform/billing/tenants/${tenantId}`);
       setB(d); onLoaded?.(d);
     and add onLoaded to the useCallback dependency list.
   apps/web/src/pages/PlatformBillingAccountPage.tsx
   - Delete its own useEffect fetch and the error state.
   - Render <PlatformTenantBillingPanel tenantId={tenantId} onLoaded={setHead} />
     (setHead is the useState setter, which is stable, so there is no reload loop).
   - The header still fills from head; the panel shows its own errors.

2. Billing Overview does two database lookups per company
   app/services/billing_catalogue.py, add:
       async def active_grants_by_tenant(db, tenant_ids, now=None) -> dict[int, SubscriptionGrant]:
           now = now or datetime.now(timezone.utc)
           rows = (await db.execute(
               select(SubscriptionGrant)
               .where(SubscriptionGrant.tenant_id.in_([int(t) for t in tenant_ids]),
                      SubscriptionGrant.revoked_at.is_(None), SubscriptionGrant.starts_at <= now)
               .order_by(SubscriptionGrant.tenant_id, SubscriptionGrant.starts_at.desc(),
                         SubscriptionGrant.id.desc()))).scalars().all()
           out = {}
           for g in rows:
               out.setdefault(g.tenant_id, g)   # same pick as active_grant()
           return out
   app/services/subscription_state.py, add:
       async def views_for_tenants(db, tenant_ids) -> dict[int, dict]:
           from app.services.billing_catalogue import active_grants_by_tenant
           subs = (await db.execute(
               select(PlatformSubscription)
               .where(PlatformSubscription.tenant_id.in_([int(t) for t in tenant_ids]))
               .order_by(PlatformSubscription.tenant_id, PlatformSubscription.created_at.desc(),
                         PlatformSubscription.id.desc()))).scalars().all()
           current = {}
           for s in subs:
               current.setdefault(s.tenant_id, s)   # same pick as current_subscription_query()
           grants = await active_grants_by_tenant(db, tenant_ids)
           return {t: view_dict(current.get(t), grant=grants.get(t)) for t in tenant_ids}
   app/routers/platform_billing.py, in list_accounts:
       views = await views_for_tenants(db, [t.id for t in tenants])
       return [{"tenant_id": t.id, "account_no": account_number(t.id), "name": t.name,
                "slug": t.slug, "subscription": views[t.id]} for t in tenants]
   Add a test: for every company, views_for_tenants() returns exactly what view_for_tenant()
   returns. The ordering must stay identical to the single-company functions; if either
   order ever changes, both must change together.

3. Prices and trial address sits under /billing/
   - apps/web/src/routes.ts: CATALOGUE: "/platform/prices"
   - apps/web/src/App.tsx: replace the "billing/catalogue" route with
       <Route path="prices" element={<PlatformCataloguePage />} />
       <Route path="billing/catalogue" element={<Navigate to="/platform/prices" replace />} />
   - apps/web/src/components/PlatformShellLayout.tsx: in the Billing NavLink remove
     `&& !pathname.startsWith(PLATFORM.CATALOGUE)` (no longer needed).
   - grep apps/web/src for "billing/catalogue" and update any test or link that uses it.

4. Verify
   - Frontend and backend tests pass, including the new equality test.
   - On Demo: /platform/prices opens Prices and trial with the Prices menu item highlighted;
     the old /platform/billing/catalogue redirects there; the Billing menu item is highlighted
     only on Billing pages; the account page loads once (one request to
     /platform/billing/tenants/1 in the API log when the page opens).

5. You are authorized to run git commit and git push. Commit and push to main and report the
   commit hash. Update the INDEX row in the same commit. No new .md files.

6. One short final report: what changed, how verified, anything not done.

## 2026-12-15 · TASK: Tenants list – remove ID column, make Account and Company the links (saved verbatim summary of the pasted task)

Pasted task: in `apps/web/src/pages/PlatformTenantsPage.tsx` only: (1) delete the ID column header; (2) Account cell becomes the link to `PLATFORM.BILLING_ACCOUNT(t.id)` showing `t.account_no`; Slug becomes plain text; Company (`t.name`) becomes the link to `PLATFORM.TENANT_DETAIL(t.id)`; final columns Account · Slug · Company · Owner email · Status · Created · DB · Sign-in; (3) nothing else changes (search, Refresh, Unlock sign-in link, "Tenant 1" heading); (4) verify on Demo through the real screen (ID column gone; T00001 opens Account T00001; the company name opens the Tenant 1 page; search "T00001" finds Demo) and update frontend tests; (5) commit and push to main, report the hash, update the INDEX row in the same commit, no new .md files; (6) one short final report.

## 2026-12-15 · manual payment first, Stripe after (saved verbatim)

> ok first of all you need to check the htmldesing and very first thing we will do is manual payment because i am starting a new company i may have clients that are with few truck very small so i am going to run manual payments they are going to sign up as a trial and then i need a function for me to turn there subscription manually and set there price beyond what is in my package after that we will bring strip in because manul will help us build the foundation for payment

Design reference: docs/mockups/Platform_Billing_Mockup_v1.html (account page actions: Record payment, Extend trial, Add hold; Record payment form: company, method, amount, date, payer, reference, proof, note, applied to invoices, confirm) and docs/platform/MASTER.md C5 (manual payment rules) and C8 (data contracts). Status: plan returned in terminal 2026-12-15, awaiting owner approval of the first slice before code.

## 2026-12-15 · complete manual flow (saved verbatim)

> make it a complete flow everythnig only thing is there is no strip only manual payment so far again owner can change price rates package discount and trial extention

Answer to my plan (terms, activate, record payment, grace; invoices and tax left out). DONE 2026-12-15 (commit see INDEX): Platform → Billing → account page now has: set or change package, billed monthly or yearly, trucks and seats, a CUSTOM price or the price-list price (extras beyond the package priced from the list), percent and fixed discount, tax percent (owner-entered, default 0), each saved as dated history with a reason; Activate subscription (trial → paid, first invoice issued); Extend trial (days + reason); Issue next invoice (credit pays it automatically); Record payment (method, amount, date, payer, reference, note; one-click duplicate protection; paid oldest invoice first; overpayment becomes credit); Reverse payment; Void invoice (only with no money on it); printable invoice page (browser Print / Save as PDF); Billing → Seller and payment details (printed on invoices). An unpaid active company keeps full access until its covered date + 7 days, then is restricted to the owner and the recovery area (mode payment_overdue) exactly like an ended trial; internal grants are never restricted. Only the Platform owner (super admin, sign-in under 15 minutes old) can change money; any admin can read. NOT DONE: Stripe, automatic monthly invoice issuing (the owner presses Issue next invoice), emailing invoices to the customer, a customer-facing billing screen in the company's own Settings, legal seller and tax rules (D3: the tax percent is whatever the owner types; confirm with the accountant before real invoices).

## 2026-12-15 · rebuild to the HTML design, complete product (saved verbatim)

> its ok not quite hppy what I want you to do is create few tenats and there packages and make it look like a real 10 tenant platform then see if you are following the HTML desing

> yes and use your AI mind what you build will it work in real world check the net go get some refference give me complete product without bypassing any issues I NEED A COMPLETE PRODUCT WHICH I CAN USE I AM GOING TO BE WONT ANSWERING YOUR QUESTION YOU NEED TO MAKE THE BEST DECISION CAN YOU DO IT

Owner will not answer questions on this work: decisions were made by me and are listed here. Research used: CRA GST/HST invoice rules (canada.ca "Charge and collect the tax - Receipts and invoices"; Memorandum 8.4) and SaaS dunning practice (Stripe, Maxio, Chargebee: reminders before due date, at due date, escalating during grace, warning before suspension).
Decisions: (1) Billing Overview, Finance queue, Account page and Record payment page rebuilt to docs/mockups/Platform_Billing_Mockup_v1.html using only real data. (2) Invoices are real PDFs (reportlab) and can be emailed with the PDF; the tax line shows the owner-entered name (for example "HST 13% (ON)"); seller legal name, address and tax number print on the invoice and the Finance queue flags them while empty. I did not invent a legal name or tax number. (3) Credit note (permanent, against one open invoice, numbered CN-) replaces "Apply credit"/"adjustment"; payments reversed with a linked row as before. (4) Cancel at period end with a daily job that closes the subscription on the date. (5) A daily job (hourly pass, safe to repeat) can issue the next invoice automatically and send reminder emails once each; both switches start OFF under Billing → Invoicing and emails; Resend invoice and the emailed receipt work by hand even with them off. Reminder schedule: invoice on issue, 3 days before due, due date, 1 day late, warning 2 days before access ends, notice when read-only; trial: 3 days before end, at end, warning 2 days before grace ends. (6) Grace stays 7 days (payment and trial).
NOT BUILT, on purpose: Stripe/card retries and "Send pay link" (no Stripe yet); "Add hold" and "Transfer billing authority" (no rule or data behind them yet); proof-of-payment file upload (needs a document store decision); bank-deposit import and the "unmatched deposit" queue item (no bank feed); tenant-side billing screen. D3 (legal seller, GST/HST registration, invoice numbering) must be confirmed with the accountant before real invoices; the numbering today is INV-YYYY-nnnnnn, one series.
Status: DONE 2026-12-15 (see INDEX row).
