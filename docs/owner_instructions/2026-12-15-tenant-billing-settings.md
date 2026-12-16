# Owner instruction 2026-12-15: tenant billing in Settings, and truck pricing (saved verbatim)

> no now what you need to do is on demo in there platform setting they need something so they can pay theor bill add credit card and up and down scale their subscription and how do we determin if we go with basic fee and pay for per truck model how do we calculate this in platform

## Items
1. Tenant Settings: pay the bill. NOT DONE
2. Tenant Settings: add a credit card. NOT DONE
3. Tenant Settings: upgrade / downgrade the subscription. NOT DONE
4. Explain how base fee + per-truck pricing is determined and calculated in Platform. ANSWERED in chat 2026-12-15

Design reference: docs/platform/MASTER.md C3 (tenant screens), capacity and quote rules, C4 (change rules).

## 2026-12-15 evening · truck slots and seats (saved verbatim, owner's words)

> ok billing starts the day they buy subs cription just like open AI does some pay on 23 some pay on 2nd and so on so forth this is the model we like to adopt no prorated billing on either side on upgrade or down grade or on cancellation

> it is a simple rule even one day is left if they ad a truck very next day when bil comes out they will pay  may be give them a 7 day grace period if it 7 days before the billing cycle we chargrge if less then 7 days we bill them next billing cycle

> no there is an option adding a truck or replacing a truck or making it inactive remeber there are two kinds of inactive one in billing one in fleet dispatch made it Inactive because for plates expired or in a show or what ever the reason fleet and billing has nothing to do with each other only count

> I agree with all but this 6. Truck 105 is still carrying freight Require an explicit trip/truck handover before transferring the slot. ... and once a truck is added on a after seven days we are giving them free seven days they can remove it but this will happen after next billing cycle rather second i guess

> in our company everyone gets a login but roles are defined in RBAC 10 people anyone can access the based on their role we can have three dispatcher but one seat they work in 8 hours shift no over lao one come and one goes  but if a third person from somehwere try to login then

> we have 15 miniute idle time it signs you out

> just to let you know owner comes with one seat with full access it is not a seat

Recorded in [Platform MASTER](../platform/MASTER.md): capacity rules (trucks, replacements, concurrent seats, owner not a seat) and change rules (no proration). The earlier proration and named-seat rules were removed. Open questions are listed there.

### 2026-12-15 20:41 · answers on the open list (owner's words, short)
- "no annual right now we too small"
- "added seats same rule as trucks"
- "i am not sure about the rest" (Claude proposed: slot added 7+ days before renewal charged at renewal not now and droppable before it; whole calendar days in the company's timezone; reductions and cancellation take effect at next renewal; permission names left to the agent) — owner: "yes". Written into `docs/platform/MASTER.md`.
