# Load — Business Definition, Participants and Lifecycle

Date: 2026-12-04
Status: Owner-endorsed business discussion; detailed workflow rules, status values and technical implementation remain to be settled.
Scope: Business definition and complete Load chain. This is a companion discussion document to [Load / Trip MASTER](MASTER.md), not a replacement for its canonical authority. No code, schema, migration or remediation authorization.

## 1. Original owner explanation (verbatim)

> when we say Load the coder has no idea what the Load is there has to be a defination of a load that load comes from broker or direct it is a comitment between two parties to deliver the freight from point A to Point B and Load comes from Load Parser and we need to define the load chain

> this is good so far landed on dispatch screen now we need to know how far it goes how many people it touches how many modules it goes through load belongs to a dispatch and to a driver or yard or terminal chain and track and the staus of the load so load goes to a driver load gets picked up load gets delievered load get a POD attached Load goes to payroll load goes to factoring or broker Loads is sent load is paid Load is Late pay load is partial pay these are all the states of the load this is very basic sumary of the load. Load makes the company run if there is no load then we have chapter 11

Owner response to the following business discussion: "ok this is great at least someone kno who the players are can we save it as MD in Load and Loaddefination.md"

## 2. Load — business definition

A Load is a commercial commitment between two parties to transport freight from Point A to Point B under agreed terms and conditions.

The two parties are:
- The carrier — our trucking company.
- The party requesting transportation — a freight broker or direct customer.

The commitment establishes what freight must be transported, where it must be picked up, where it must be delivered, when transportation must occur and what compensation the carrier will receive.

A Load exists independently of the driver, truck, trailer or Trip assigned to transport it.

The Load is the central revenue-generating entity of a trucking company. Without Loads, there is no transportation revenue, no productive revenue-generating work for drivers and no sustainable trucking business. Dispatch, Fleet, People, Payroll and Accounting participate in fulfilling or supporting that commitment.

## 3. Where does a Load come from?

There are two commercial sources: freight broker and direct customer. Distinguish the commercial origin from the module through which it enters TruckERP. The broker or customer provides the transportation commitment. The Load Parser is the entry point that converts that information into a Load record in TruckERP.

```mermaid
flowchart TD
  B[Freight broker] --> A[Transportation agreement: rate confirmation or freight order]
  C[Direct customer] --> A
  A --> P[Load Parser: extract, enter, review and confirm]
  P --> L[Load created in TruckERP: unique internal Load number]
  L --> D[Dispatch]
```

Open clarification: whether all manually entered direct-customer Loads without a PDF must enter through the same Load Parser workspace. Do not infer a new restriction on existing entry points.

## 4. What information defines a Load?

| Information | Business meaning |
|---|---|
| Broker or customer | Who gives us the freight |
| Carrier | Who accepts the transportation commitment |
| Shipper | Who releases the freight |
| Consignee | Who receives the freight |
| Pickup location | Where freight originates |
| Delivery location | Where freight must ultimately arrive |
| Freight description | What we have committed to transport |
| Weight and quantity | How much freight |
| Pickup appointment | When freight must be collected |
| Delivery appointment | When freight must be delivered |
| Agreed rate | Compensation for transportation |
| Special instructions | Temperature, equipment, handling and other requirements |
| Reference numbers | External identification of the commitment |
| Supporting documents | Evidence of the agreed terms |
| Internal Load number | TruckERP's unique identification of the Load |

This describes business information, not mandatory database fields or a new validation contract.

## 5. Complete Load lifecycle

The Load does not end at Dispatch, Trip completion or delivery. It continues through operational, documentary and financial processes.

| Stage | Business journey |
|---|---|
| Commercial origin | Broker or direct customer; transportation commitment received; rate confirmation or freight order |
| Load Parser | Information extracted or entered; reviewed and validated; Load number generated when Load is created |
| Dispatch | Operational responsibility; Unassigned; assigned to a driver; applicable truck and trailer allocated |
| Transportation | Physical movement and custody; picked up; in transit; at dock; at yard or terminal; onward driver assignment; delivered |
| Documentation | POD received; POD attached to Load; POD reviewed and approved |
| Payroll | Driver and contractor compensation; eligible for settlement; included in pay run; compensation processed |
| Billing and factoring | Invoice prepared; sent to broker or customer, or submitted to factoring company as applicable |
| Accounts receivable | Awaiting payment; partially paid; overdue payment; fully paid |

The entire chain must remain traceable to the same internal Load number. This is the Load chain, not the Trip chain. A Trip participates in fulfilling the commercial commitment. Payroll and billing are distinct downstream processes; the table does not establish that payroll must finish before invoicing or factoring.

```mermaid
flowchart TD
  A[Broker or direct customer] --> B[Load Parser and review]
  B --> C[Create Load]
  C --> D[Dispatch]
  D --> E[Driver and applicable equipment]
  E --> F[Pickup]
  F --> G[Transportation]
  G --> H[Yard or terminal if required]
  H --> I[Onward driver]
  I --> G
  G --> J[Final delivery]
  J --> K[POD attached and reviewed]
  K --> L[Payroll: compensation processing]
  K --> M[Billing: invoice]
  M --> N[Broker or direct customer]
  M --> O[Factoring company if applicable]
  N --> P[Receivable and payment tracking]
  O --> P
```

The diagram illustrates business relationships, not finalized release gates, required sequence, or technical schema.

## 6. Who does a Load touch?

| Participant | Responsibility toward the Load |
|---|---|
| Broker | Provides transportation commitment |
| Direct customer | Provides freight directly |
| Dispatcher | Plans, assigns and monitors transportation |
| Driver | Picks up, transports and delivers freight |
| Shipper | Releases freight to the carrier |
| Consignee | Receives freight |
| Yard operator | Receives, holds and releases freight |
| Terminal operator | Coordinates intermediate freight movement |
| Onward driver | Continues transportation |
| Safety personnel | Ensures applicable operational compliance |
| Payroll personnel | Processes driver compensation |
| Billing personnel | Prepares and submits invoices |
| Factoring company | Finances eligible receivables |
| Accounts receivable personnel | Tracks and reconciles payments |
| Management | Monitors profitability and performance |

One Load may touch multiple drivers, dispatchers, trucks, trailers, yards and terminals throughout its journey. This is not an exhaustive or mandatory staffing list. Driver is an occupational role of a Person, not a separate identity.

## 7. Which modules does a Load touch?

```mermaid
flowchart TD
  L[LOAD: one commercial identity]
  P[Load Parser] --> L
  B[Broker / Customer] --- L
  D[Dispatch] --- L
  H[People / Driver] --- L
  T[Trips] --- L
  F[Fleet] --- L
  Y[Yard / Terminal] --- L
  E[Documents / POD] --- L
  W[Payroll] --- L
  A[Accounting / Billing / Factoring] --- L
  U[Fuel and Tolls] --- L
  R[RBAC and Audit] --- L
  M[Messaging] --- L
```

These are conceptual business relationships, not a proposed database schema or a requirement that all modules directly write to or reference the Load table. Fuel, Tolls, RBAC, Messaging and other supporting modules participate in the ecosystem. None should create a competing commercial Load record. They should reference the original Load or related operational records according to the Single Source of Truth and Domain Ownership Golden Rules.

Dispatch owns operational responsibility; freight may be physically held by a driver, yard or terminal. Tracking current responsibility and historical movements is distinct from the commercial identity of the Load.

## 8. Different states of a Load

A Load has states throughout its lifecycle, not just while dispatched.

| Stage | Business-state descriptions |
|---|---|
| Creation | Draft, Created |
| Dispatch | Unassigned, Assigned |
| Transportation | Picked up, In transit, At dock |
| Intermediate movement | At yard, At terminal, Awaiting onward movement |
| Delivery | Delivered |
| Documentation | POD missing, POD attached, POD approved |
| Payroll | Pending settlement, Included in pay run, Processed, Paid |
| Billing | Pending invoice, Invoiced, Sent |
| Factoring | Pending submission, Submitted, Funded |
| Accounts receivable | Unpaid, Partially paid, Overdue (late pay), Fully paid |
| Exceptions | Cancelled, Rejected, Disputed |

These are proposed business-state descriptions, not finalized database status values, state machines, mandatory stages or implementation rules.

## 9. A Load can have several states simultaneously

Illustrative example: Load Dec-26-0001, Boston to Markham, agreed revenue $3,000.

| Dimension | Current fact |
|---|---|
| Operational status | Delivered |
| POD | Approved |
| Driver payroll | Paid |
| Invoice | Sent to broker |
| Payment received | $2,000 |
| Outstanding revenue | $1,000 |
| Payment status | Partially paid |
| Payment timing | Overdue |

All these facts can be true simultaneously. If one load_status field changes from Delivered to Paid, the distinction between operational completion and financial completion is lost.

Proposed architectural principle for further discussion: each domain owns its part of the lifecycle, while the Load provides a consolidated view of the entire journey. This does not authorize adding status columns or duplicating domain data.

## 10. Load tracking from beginning to end

At any time, management should be able to open a Load and answer:

- Who gave us this Load?
- Who is responsible for it now?
- Where is the freight?
- Which drivers transported it?
- Which trucks and trailers were used?
- Which yards or terminals did it pass through?
- Has it been delivered?
- Do we have the POD?
- Have we paid the driver?
- Have we invoiced the broker?
- Has it been factored?
- How much money have we received?
- Is any payment outstanding or overdue?
- Did the company make or lose money on this Load?

One Load. One commercial identity. A complete chain of operational and financial responsibility.

## 11. Discussion boundary

This document preserves the owner explanation and the endorsed business-level discussion, including illustrative examples and diagrams. Exact status definitions, custody transitions, eligibility, assignment, document release, financial rules and implementation remain subject to owner-led discussion one decision at a time. No changes to the canonical MASTER or application are authorized by saving this document.
