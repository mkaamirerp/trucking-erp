# Owner instruction 2026-12-14 — returning owner recovery at signup (email checked on the first page)

Saved verbatim before work started (CLAUDE.md rule). Owner lead-in: "what doyou think f this this happen at signup frst page email must be checked before clicking any button". Scope answer (owner): "Recovery slice now". Owner clarification on what to tell the user: "as of today i get this message when i clicked the button This email already has a TruckERP workspace.Submit this form to receive your sign-in link by email. Company sign-in is not available on truckerp.me. all i want is tell user a staus company name of their and signin to resove the issue once they signin then it will guide them to resolution may be payment may be trial expired you have been given all the reason may possible"

Claude's reading (plan approved by the owner): company name and status are shown only AFTER the email is verified (emailed link), never to an anonymous visitor.

---

Imagine a trucking company that used TruckERP six months ago, stopped paying, and now wants to come back. Why should the owner start all over again?

I checked the existing code. It currently classifies workspaces into only four categories — active, suspended, closed and incomplete. We need a more intelligent approach.
1. Recognize the returning customer
When someone enters an existing email address, display:
Welcome back to TruckERP

You may already have a company workspace associated with this email.

Verify your email to access your existing company or resume your subscription.

[Email me a verification link]

Once ownership is verified, show the actual company information.

This is important because anyone could otherwise enter a competitor's email address and discover their financial or account status.
2. Show the company and account status
For example, after verification:
Welcome back, Mohammad
Company information    Details
Company    Zayan Logistics
Owner    Mohammad Khokhar
Workspace    zayanlogistics.truckerp.me
Subscription    Professional
Account status    🔴 Suspended
Reason    Outstanding payment
Outstanding balance    $149.00
Suspended since    November 15, 2026
Your workspace is suspended due to an outstanding payment. Settle your balance to restore access, subject to your account's eligibility.

[Pay & Reactivate]　 [View invoices]　 [Contact support]

Illustrative company and billing details.
3. All possible account scenarios
This is how I would design the decision-making logic.
Account status    Possible reason    Customer action
🟢 Active    Subscription in good standing    Sign in
🟢 Trial active    Free trial still running    Continue trial
🟡 Trial expired    Free trial ended without subscription    Choose plan & activate
🟡 Setup incomplete    Customer abandoned signup    Resume setup
🟡 Pending verification    Email or identity verification incomplete    Complete verification
🟡 Payment pending    Payment being processed    Check payment status
🟠 Payment overdue    Invoice unpaid, within grace period    Pay now
🔴 Payment failed    Expired card or declined payment    Update payment method
🔴 Suspended — non-payment    Grace period expired    Pay & reactivate
🟠 Subscription cancelled    Customer cancelled but paid period remains    Resume subscription
🔴 Subscription expired    Subscription ended    Renew subscription
🟠 Voluntarily paused    Customer temporarily stopped operations    Resume subscription
🔴 Administratively disabled    TruckERP administrator disabled account    Contact support
🔴 Security hold    Suspicious activity or compromised account    Verify identity / contact support
🔴 Policy violation    Breach of service agreement    Request review
⚫ Closed — recoverable    Customer previously closed the company account    Request reactivation
⚫ Archived    Historical company records retained    Request restoration
⚫ Permanently deleted    Data no longer recoverable    New signup if eligible
These are proposed scenarios. Several require future billing and Platform Admin functionality.
4. Account status and subscription status must be separate
This is an important architectural decision.

A company could have paid its subscription in full but still be suspended for security reasons.

We should maintain separate information for:
Category    Example
Company account status    Suspended
Subscription status    Active
Payment status    Paid
Suspension reason    Security review
Reactivation eligibility    Administrator approval required
Paying an invoice must never automatically remove a security or administrative suspension.
5. What if the owner has multiple companies?
Suppose Mohammad owns three trucking companies. After verification, TruckERP should present:
Company    Status    Action
Zayan Logistics    🟢 Active    Sign in
ABC Transport    🔴 Trial expired    Choose plan
XYZ Freight    🔴 Payment overdue    Pay & reactivate
Each company is handled independently.
6. Our golden rules for reactivation
- Never create a duplicate workspace during reactivation.
- Preserve the original company ID and workspace address wherever recoverable.
- Preserve existing business records according to retention policy.
- Never automatically grant another free trial simply because someone returns.
- Preserve outstanding invoices and payment history.
- Record every suspension and reactivation in the audit history.
- Automatically reactivate eligible payment-related suspensions once payment is confirmed and all other holds are cleared.
- Require administrative approval for security and policy-related suspensions.
- Keep employee login status independent of company ownership.
- Never expose company or billing information before ownership verification.
7. I also found a bug in the current screen
The message says:
Submit this form to receive your sign-in link by email.

But the current frontend code disables the submission button when an existing workspace is detected.

It tells the customer to perform an action that the screen prevents them from performing. We need a dedicated recovery action.
My recommendation
This functionality belongs across three areas:
Module    Responsibility
Signup    Identify returning owners and guide them to recovery
Platform Admin    Company lifecycle, suspension reasons and reactivation permissions
Subscription & Billing    Trials, payments, outstanding balances and renewals
The signup screen should consult these systems and display the appropriate action automatically.

We should make it as easy for a former paying customer to return as it is for a new customer to sign up. That is also an important revenue recovery feature for TruckERP.
