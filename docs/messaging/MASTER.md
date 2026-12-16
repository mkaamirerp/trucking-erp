# Messaging (driver WhatsApp / SMS) — MASTER

> **GR-6 — DRIVER IS A ROLE, NOT A PERSON.** Everyone is a Person (`people`); driver is only one role in `person_roles`. Hiring, applications, employment, compensation, deductions, payees, payroll, documents and access belong to the Person, never to "the driver". Use "driver" only for driver-only things (licence, hours of service, medical, trip assignment). Full rule: [GOLDEN_RULES.md GR-6](../architecture/GOLDEN_RULES.md).

> **TruckERP constitutional compliance:** This MASTER is governed by the [Six Golden Rules](../architecture/GOLDEN_RULES.md): Single Source of Truth, Domain Ownership, Centralized Authorization, Workflow Eligibility, Immutable History. The [DB integrity register](../reports/db-integrity/MASTER.md) is investigation evidence, **not fix authorization**. No module-specific rules may override the constitution.
>
> **Module-specific application:** Messaging owns message delivery attempts and communication logs, not People/HR/Load/Fuel authoritative business facts. Messages and automations use authorized references, verify workflow eligibility and scoped recipients, and preserve required event and delivery history.



**Status:** Design — **not built** (no WhatsApp, SMS or Twilio code exists; checked 2026-11-16). Agreed 2026-09-25; moved here from `docs/integrations/vendors/` as the messaging module MASTER (2026-11-16). Verify Meta pricing / policy again right before building.

## Readiness and test integration work order

**Meta setup checkpoint — owner browser session, December 15, 2026 (Toronto time).**

- TruckERP Business Portfolio and developer account exist. The TruckErp app was created with the WhatsApp messaging use case and remains unpublished.
- Tech Provider onboarding was initiated; business verification is pending because TruckERP is not yet a registered business. Do not use another company's identity or submit inaccurate verification information.
- Meta provisioned a test messaging account and test sender number. The owner generated a temporary token, added a personal test recipient and confirmed receipt of a test message sent from Meta's dashboard. This proves Meta test sending only, not a TruckERP integration.
- Do not save tokens, app secrets or actual recipient numbers in Git, reports or chat. A screenshot showed part of a temporary token; obtain a fresh token through a secure input and invalidate the exposed token if applicable.
- Production verification, App Review, customer onboarding, live sender registration and publication remain pending. Intended multi-tenant direction is Tech Provider / customer-owned accounts; production sender policy still needs explicit confirmation.

### Next work order for Claude: Demo WhatsApp transport proof

Owner asked to have Claude handle the next step after the successful Meta-to-phone test. Keep scope to the transport foundation and a single authorized test recipient; do not wait for production verification to investigate the test environment.

- Read this MASTER, repository rules, existing email delivery and tenant secret handling, and the current code. Confirm Meta's current test-token, webhook verification, signature, permissions and test-resource requirements from official documentation.
- Report the minimal implementation and any shared-contract or schema changes required under AGENTS.md. Reuse appropriate shared infrastructure without coupling WhatsApp credentials to email or changing email behavior.
- Prepare a Demo-only connection for the Meta test sender, a clearly marked test-send action, and an HTTPS webhook supporting verification and authenticated inbound events. Keep credentials in the approved secret store; provide exact parameter names and a safe input method. Do not invent a public callback URL before checking the route and environment.
- Verify sender/account-to-tenant mapping, signed event authenticity, duplicate/replay handling, delivery statuses and inbound replies. Unknown account or sender must not be attributed to another tenant. Keep operational domain changes out of this test.
- Test with isolated fixtures first. Provide the concrete change and any necessary secret/infrastructure/deployment approvals; arrange the owner's actual Demo click-through with a recipient they authorize. Report real outbound delivery and inbound receipt separately from simulated tests.
- No automatic Dispatch state transitions, load acceptance, payroll notifications, live customer messages, SMS fallback, production publishing or changes to existing business workflows in this slice. Follow the owner-approved implementation/deployment boundaries; this documentation update is not blanket permission for protected configuration or production actions.
- Acceptance: TruckERP itself sends a clearly marked test message to the owner-approved number, receives a reply via a verified webhook, records the appropriate tenant-scoped send/reply history and rejects bad signatures and duplicate effects. Record any actual test outcomes and remaining blockers here.

### Demo test transport: deployed to Demo 2026-12-16, real send and receive NOT yet tested

- **Open before replies can work:** nginx serves the certificate without the cross-signed Root YE link, so clients without the new root (likely Meta) reject it. Fix awaits owner approval.

- **Where:** `app/services/whatsapp/`, `app/routers/whatsapp.py`, migration `wa01_whatsapp_test` (tables `whatsapp_accounts`, `whatsapp_messages`), page `https://demo.truckerp.me/admin/settings/whatsapp` (Demo company admin; no menu entry).
- **Webhook:** `https://demo.truckerp.me/api/v1/webhooks/whatsapp`. Company comes from the web address; GET needs the verify token, POST needs a valid `X-Hub-Signature-256`; phone number ID, account ID and sender must match the saved ones.
- **Secrets:** AWS SSM SecureString `/truckerp/demo/tenants/1/whatsapp/<id>` holding access token, app secret, verify token. Database keeps name and version only.
- **Limits:** one test recipient; `hello_world` template unless they wrote within 24 hours, then text marked `[TruckERP TEST]`; no business workflow touched. Allowed companies: env `WHATSAPP_TEST_TENANTS` (default `demo`).
- **Unconfirmed:** whether an unpublished app receives real replies (Meta docs do not say; test live, do not publish without the owner). Whether the server's AWS role may write the new SSM path (first Save shows it).
- **Later:** one Meta app has one callback URL, so multi-company routing by phone number ID must replace routing by web address.

**Open owner decisions for the production/business-workflow build (test transport can be investigated separately):**
1. Sender number: each company its own number (TruckERP must be a Meta Tech Provider with business verification, app review and Embedded Signup), or one TruckERP number for all companies.
2. "Load acceptance": not defined anywhere. Proposed reading: the assigned person accepts or declines a Trip from WhatsApp buttons; acceptance is not execution or custody.
3. What the message shows: proposed trip number, pickup, delivery, appointments; never the broker rate. Depends on locking the dispatch package ([load_trip MASTER](../load_trip/MASTER.md), Appendix I, DRAFT).

**Needs the owner at Meta (lead time):** business registration, Meta business and access verification, App Review/Advanced Access, then production sender setup and template approvals. For direct Tech Provider onboarding (without a Solution Partner credit arrangement), each customer supplies its own Messaging-account payment method, as described below.

**Groundwork after the decisions:** message log, per-company WhatsApp settings, signed and duplicate-safe webhook, consent on the Person, send in test mode.

### Production multi-tenant onboarding — Meta requirements checked December 15, 2026

The owner supplied the Embedded Signup / BISU approach after creating the test app. These are verified provider requirements for the intended direct Tech Provider architecture; they do not expand the authorized Demo transport slice.

- [Embedded Signup](https://developers.facebook.com/documentation/business-messaging/whatsapp/embedded-signup/overview) is the customer onboarding mechanism. A future tenant Settings connection action launches Meta's own authorization flow. Customer assets remain customer-owned. The backend exchanges the returned authorization code for a customer-scoped Business Integration System User (BISU) token, associates approved account/sender IDs with the correct tenant and subscribes to the customer's webhooks. Register phone numbers as required by the specific flow; coexistence onboarding differs.
- [Meta access token guide](https://developers.facebook.com/documentation/business-messaging/whatsapp/access-tokens) specifies BISU tokens for Tech Providers. Store a separate connection credential for each onboarding grant in the approved tenant secret store, never use a shared permanent customer token, and validate tenant/account/phone mappings on every send and inbound event. Revocation or reconnect affects the relevant tenant's connection only. Backend authorization and tenant scoping are still required, regardless of Meta token scope.
- Under the direct Tech Provider model without a Solution Partner credit arrangement, the customer's Messaging account needs its own payment method before production sending. [Meta billing guidance](https://developers.facebook.com/documentation/business-messaging/whatsapp/embedded-signup/overview#billing). To achieve TruckERP-controlled billing, investigate an approved Solution Partner credit arrangement (direct eligibility or partnership with an existing Solution Partner). Do not assume eligibility or that TruckERP may charge its own payment card across customer accounts. Production commercial activation is blocked until the provider arrangement is confirmed.
- Meta's current documentation describes Embedded Signup v4 and an evolving account model: separate WhatsApp account (WAAC) for identity/phone assets and Messaging account for templates, billing and webhooks; the legacy returned waba_id denotes the Messaging account ID. Do not hardcode the old one-account-per-tenant model. Verify the current version and asset identifiers at implementation. See [account model evolution](https://developers.facebook.com/documentation/business-messaging/whatsapp/account-model-evolution/).
- Meta documents sandbox accounts for simulating a customer onboarding and exchanging a code for a sandbox business token. Evaluate this separately after the existing test-sender transport proof; the sandbox is not production approval. See the [Embedded Signup sandbox guidance](https://developers.facebook.com/documentation/business-messaging/whatsapp/embedded-signup/overview#sandbox-accounts).

### Commercial model — owner direction, December 15, 2026

WhatsApp is intended to be a separately purchasable TruckERP upsell with TruckERP controlling customer billing, rather than giving every tenant a separate Meta subscription/payment obligation. The preferred outcome is one TruckERP bill covering the add-on and agreed messaging charges, while each tenant retains ownership of its WhatsApp assets and isolation of credentials, usage and data.

- Platform owns package publication, prices, billing, payments, invoices and credits under [Platform MASTER](../platform/MASTER.md). TruckERP is the billing engine; Stripe processes card payments only. Do not create a second billing engine in Messaging.
- Proposed safeguards to finalize before paid launch: tenant-scoped metering of provider billable events and cost, reconciliation with provider statements, transparent allowances, spend limits and explicit approval of extra purchases. No surprise consumption charges or unlimited unpriced provider liability.
- Actual partner/credit arrangement, pricing, included allowance, extra usage purchase model, billing timing and cost recovery remain open. No automatic charges, new live billing or customer onboarding are authorized by this direction. Retain the direct Tech Provider/customer-paid model only as a possible fallback requiring owner approval; do not silently substitute it.
- Demo transport proof stays independent of billing and production onboarding.

Confirm current rates, template rules, and actual app/account eligibility through official Meta documentation before production. No real customer onboarding or publishing until business registration and all applicable verification/review steps are satisfied.

## Where messaging touches the app today

- **Manual ETA:** a dispatcher types in an ETA the driver sent on WhatsApp (`manual_from_whatsapp` source) — rules in [`../load_trip/MASTER.md`](../load_trip/MASTER.md). No automatic WhatsApp link is authorized there.
- **Dispatch screen** shows a placeholder: "Driver messaging (e.g. WhatsApp) is not integrated in TruckERP yet."
- **WhatsApp phone number:** the People / onboarding phone editor has a "WhatsApp" phone kind that is saved into the legacy `people.phone` column — open decision in `TODO.md` (Phone numbers 2b).

---

# 1. Core decision

TruckERP should **not build its own messaging system**.

WhatsApp already provides the transport layer:

```text
message delivery
phone / WhatsApp identity
inbound replies
outbound delivery
message status
read / delivered events
media
images
PDF / documents
location
buttons / interactive replies
templates
webhooks
```

TruckERP should only build the trucking/business integration around that existing platform.

Preferred production direction:

```text
TruckERP backend
    ↓
Meta WhatsApp Cloud API (direct)
    ↓
Driver WhatsApp
```

Inbound:

```text
Driver WhatsApp
    ↓
Meta webhook
    ↓
TruckERP backend
    ↓
validate driver + tenant + load/trip context
    ↓
store message / perform approved domain action
```

**TruckERP remains the authority. WhatsApp is only another input/output channel.**

---

# 2. Direct Cloud API vs intermediary

Current preference is **direct Meta WhatsApp Cloud API** rather than putting another provider between TruckERP and WhatsApp.

Reason:

- Meta already provides the actual WhatsApp messaging platform.
- Direct integration avoids an extra per-message intermediary fee.
- TruckERP only needs a thin API/webhook integration.
- We do not need to recreate chat transport, retry protocols, mobile messaging infrastructure, or another driver messenger.

An intermediary such as Twilio may still be useful later for SMS fallback or if operational simplicity outweighs cost, but it is not required for the primary WhatsApp path.

---

# 3. Channel strategy

Preferred hierarchy:

```text
PRIMARY
    WhatsApp

FALLBACK
    SMS
```

TruckERP should be channel-neutral at the business-event level:

```text
TruckERP event
    ↓
notification / messaging service
    ↓
channel
    ├── WhatsApp
    ├── SMS
    ├── Driver App push
    └── Email
```

Example fallback behavior:

```text
send through WhatsApp
    ↓
if driver has no usable WhatsApp destination
or delivery policy requires fallback
    ↓
send SMS
```

The same trucking rule must not be reimplemented separately for every channel.

---

# 4. Initial TruckERP use cases

WhatsApp can be used for operational driver communication such as:

```text
load assigned
pickup reminder
delivery reminder
pickup / delivery appointment
address / location instructions
load instructions
fuel authorization / fuel-related notice
document request
POD request
settlement ready
maintenance reminder
exception / delay communication
```

Driver responses can include:

```text
ARRIVED
LOADED
DEPARTED
DELIVERED
DELAYED
text reply
photo
PDF / document
current location
voice note (future)
```

---

# 5. Messaging is not business authority

A WhatsApp message must never directly bypass TruckERP rules.

Example:

```text
Driver sends:
ARRIVED

Meta webhook
    ↓
TruckERP identifies sender
    ↓
find active load / trip / expected stop
    ↓
validate ARRIVED is legal for that stop
    ↓
call existing TruckERP domain service
    ↓
update stop/trip state
    ↓
write audit record
```

Possible resulting domain state:

```text
trip_stop.status = ARRIVED
arrived_at = current timestamp
arrived_by = driver
source = WHATSAPP
```

The webhook handler should call existing domain/business services. It should not contain a parallel set of trucking rules and should not perform arbitrary direct database mutations.

---

# 6. Driver commands and safe interpretation

Initial operational commands discussed:

```text
ARRIVED
LOADED
DEPARTED
DELIVERED
DELAYED
```

Preferred safety policy:

```text
exact recognized command
    -> validate context
    -> execute allowed domain action

common misspelling / strong intent
    -> do not blindly change state
    -> confirm when needed

uncertain text
    -> ask driver for confirmation

random conversation
    -> save as message only
```

Examples of possible ARRIVED intent:

```text
arrived
arrive
arive
arived
arrvd
at pickup
at shipper
here
reached
```

These are only intent candidates. TruckERP still validates the active load/trip/stop.

Example confirmation:

```text
Did you mean ARRIVED at ABC Foods for Load 45821?

[ YES ] [ NO ]
```

If TruckERP cannot safely identify the load or stop, **no state change** should occur.

---

# 7. Interactive buttons are preferred over typed commands

Buttons remove spelling ambiguity and reduce driver effort.

Example load message:

```text
Load 45821
Pickup: ABC Foods
Appointment: 2:00 PM

[ ARRIVED ] [ DELAYED ] [ CALL DISPATCH ]
```

Later stages may present:

```text
[ LOADED ]
[ DEPARTED ]
[ DELIVERED ]
[ SEND POD ]
```

Button clicks still go through backend validation before TruckERP changes operational state.

---

# 8. Media, documents and location

WhatsApp should be treated as a useful document/input channel, not only text chat.

Supported future use cases:

```text
POD photo
BOL photo
signed document
seal photo
damage photo
trailer photo
lumper receipt
scale ticket
maintenance photo
PDF document
```

Example:

```text
Driver sends POD photo
    ↓
Meta webhook
    ↓
TruckERP identifies driver + active delivery context
    ↓
store media through TruckERP storage abstraction
    ↓
attach document to correct load/trip
    ↓
show in Dispatch / Load document history
```

## Location

Current/static location sharing is useful for:

- arrival confirmation;
- identifying a pickup/delivery location;
- exception reporting;
- assisting dispatch.

Continuous/live vehicle tracking should remain an ELD / telematics / Driver App responsibility rather than using WhatsApp as a tracking platform.

---

# 9. WhatsApp Flows — later phase

WhatsApp Flows can later provide mini forms inside WhatsApp.

Potential TruckERP flows:

```text
Report Delay
Report Damage
Submit Lumper
Submit Scale Ticket
Trailer Inspection
Load Problem
Detention Check-In
Document Missing
Maintenance Request
```

Example:

```text
Report Delay

Reason
○ Traffic
○ Shipper
○ Receiver
○ Mechanical
○ Weather
○ Other

Estimated delay
[ 30 min ]

Notes
[ ... ]

[ SUBMIT ]
```

Flows are not required for v1. First prove normal outbound messages, inbound webhook handling, buttons, media, and message persistence.

---

# 10. TruckERP message storage

TruckERP should keep its own business/audit record of relevant messages. Do not rely on Meta as TruckERP's permanent system of record.

Suggested message data:

```text
id
tenant_id
channel = WHATSAPP
direction = OUTBOUND | INBOUND
driver_id
phone_number / WhatsApp destination id
message_text
provider_message_id
template_name nullable
message_type
related_load_id nullable
related_trip_id nullable
related_stop_id nullable
sent_at
delivered_at
read_at
failed_at
status
error_code nullable
reply_to_message_id nullable
attachment references nullable
provider metadata / raw event reference where useful
created_at
```

Exact schema is not locked yet. Reuse existing TruckERP notification/audit/storage patterns where possible before creating new tables.

Important requirements:

- tenant-safe mapping;
- driver identity mapping;
- message idempotency;
- load/trip context;
- delivery/read/failure status;
- audit source;
- no duplicated business logic.

---

# 11. Webhook behavior

Inbound flow:

```text
Meta webhook
    ↓
verify webhook/authenticity
    ↓
deduplicate provider message/event id
    ↓
resolve tenant + WhatsApp number + driver
    ↓
save inbound message/event
    ↓
identify command/button/media/location intent
    ↓
validate business context
    ↓
call existing domain service if action is authorized
    ↓
write resulting audit trail
```

Webhook retries must be idempotent. The same Meta message/event must not cause duplicate ARRIVED, DELIVERED, document, or other operational actions.

---

# 12. Outbound template strategy

Because TruckERP will use the direct Cloud API, TruckERP creates and submits its own templates to Meta for review.

Templates may be created through:

```text
Meta API / message_templates endpoint
or
WhatsApp Manager manually
```

Preferred template category for normal TruckERP operational notifications:

```text
UTILITY
```

Wording should remain transactional/operational rather than promotional.

Good style:

```text
Load 45821 has been assigned to you.
Pickup: ABC Foods.
Appointment: 2:00 PM.
```

Avoid marketing-style wording such as:

```text
Great loads available today!
Reply now to make more money!
```

Meta may reclassify a template if the content is promotional.

Template names should use lowercase letters/numbers/underscores, for example:

```text
load_assignment_v1
pickup_reminder_v1
document_request_v1
settlement_ready_v1
```

Dynamic values use numbered variables such as:

```text
{{1}}
{{2}}
{{3}}
```

Provide valid sample/example values when submitting templates for approval.

---

# 13. Initial template set

Keep v1 small.

## load_assignment_v1

```text
Load {{1}} has been assigned to you.
Pickup: {{2}}
Appointment: {{3}}
Delivery: {{4}}
```

## pickup_reminder_v1

```text
Reminder for Load {{1}}.
Pickup appointment: {{2}}
Location: {{3}}
```

## document_request_v1

```text
Please send the {{1}} for Load {{2}}.
```

## settlement_ready_v1

```text
Your settlement for period {{1}} is ready.
```

Templates should contain only the information necessary for the driver action. Sensitive business or personal information should not be placed into messages unnecessarily.

---

# 14. Pricing direction discussed

The design discussion concluded that WhatsApp appears attractive compared with Canadian SMS for routine driver communication, particularly because SMS can be billed per segment while WhatsApp messages do not have the same 160-character segmentation model.

Working pricing assumption discussed for **direct Meta Cloud API** around the October 2026 pricing change:

```text
North America utility/service message estimate: about USD $0.0034 per delivered message
incoming driver messages: no message charge
first 1,000 service messages per business phone number/month: discussed as free allowance
```

Example discussed:

```text
100 utility template messages
4,900 service replies
5,000 outbound total

100 × $0.0034 = $0.34
first 1,000 service messages = $0.00 under discussed allowance
3,900 × $0.0034 = $13.26
approximate total = $13.60 USD/month
```

Canadian SMS was discussed as materially higher per outbound segment, making WhatsApp a good primary candidate and SMS a fallback.

**IMPORTANT PRICING LOCK:** These numbers are a planning snapshot from the September 2026 discussion, **not permanent implementation constants**. Before production launch, verify current pricing, category definitions, service-window rules, free allowances, template rules, and country rates against Meta's official WhatsApp Business pricing/policy documentation. Do not hardcode pricing assumptions into TruckERP business logic.

---

# 15. 24-hour service conversation behavior

The discussion recognized two separate concepts that must not be confused:

1. whether TruckERP is allowed to send free-form/service messages after the driver has messaged the business;
2. whether those outbound messages are free or billable under the pricing schedule in effect at the time.

TruckERP must follow the current Meta service-window/template rules at implementation time.

Do not assume that "inside 24 hours" automatically means "free" without checking the current pricing policy.

---

# 16. Security and identity requirements

Before any operational command can affect TruckERP:

```text
verify Meta webhook authenticity
resolve WhatsApp destination to exactly one tenant context
resolve sender to exactly one driver/person relationship
verify driver is authorized for the load/trip/stop
validate action is legal for current state
ensure provider message/event id is not already processed
write audit trail
```

Never trust a phone number alone as sufficient authority for a money-sensitive or status-sensitive action.

Driver opt-in / consent requirements and current Meta messaging policies must be handled during onboarding/configuration.

---

# 17. Recommended v1 implementation scope

Implement only the useful minimum:

```text
1. Direct Meta Cloud API connection
2. Business phone / WABA configuration
3. Approved utility templates
4. Send template message from backend
5. Receive inbound webhook
6. Save inbound/outbound business message history
7. Map WhatsApp sender to driver
8. Associate message with load/trip when determinable
9. Quick-reply buttons
10. ARRIVED / DELAYED first operational actions
11. Context validation before state changes
12. Delivery/read/failure status handling
13. Photo/document intake
14. Current/static location intake
15. SMS fallback later or when required
```

Do not begin by building a large messaging platform.

---

# 18. Things TruckERP explicitly does NOT need to build

```text
custom chat transport protocol
custom phone messaging network
custom delivery infrastructure
custom read-receipt transport
custom driver messenger app just for chat
continuous WhatsApp GPS tracking
separate trucking rules inside webhook handlers
AI authority to change load/trip state without validation
```

Meta handles the messaging transport. TruckERP handles trucking context and business actions.

---

# 19. Implementation principle

The locked conceptual boundary is:

```text
                    TruckERP Backend
                    /      |       \
                   /       |        \
            Web Admin   Driver App   WhatsApp
```

All interfaces call the same backend/domain rules.

For example, ARRIVED from:

```text
Driver App button
WhatsApp button
Dispatch admin action
```

should ultimately use the same TruckERP arrival/status service and the same validation rules, with only the action source differing.

---

# 20. Future implementation checklist

Before writing production code, verify these items:

```text
[ ] current Meta Cloud API version
[ ] current WhatsApp Business pricing
[ ] current template-category rules
[ ] current service-window rules
[ ] WABA / business account setup
[ ] production WhatsApp phone number
[ ] webhook verification/signing requirements
[ ] driver opt-in capture
[ ] tenant/driver phone mapping
[ ] existing TruckERP notification/message models that can be reused
[ ] existing TruckERP load/trip/stop domain services for ARRIVED etc.
[ ] attachment storage path
[ ] idempotency model for provider message/event ids
[ ] delivery/read/failure status persistence
[ ] SMS fallback provider and trigger rules
```

---

# 21. Final design summary

```text
Use WhatsApp as the primary driver messaging channel.
Use direct Meta Cloud API.
Do not build our own messaging transport.
Use SMS as fallback.
Create a small set of operational UTILITY templates.
Use buttons whenever possible.
Use webhooks for replies/status/media/location.
Store relevant message history in TruckERP.
Map every action back to driver + tenant + load/trip context.
Backend remains authoritative.
Fuzzy text never bypasses validation.
Reuse the same TruckERP domain services used by Driver App/Admin UI.
Verify Meta pricing/policy again immediately before production implementation.
```
