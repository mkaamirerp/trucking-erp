#!/usr/bin/env python3
"""Shortfall carry-forward on DEMO (Payroll MASTER section 2 and 3H rule 5), through the live API.

Run 1 (Dec 14-27): Sofia's earnings cannot cover a large USD toll charge, so the unpaid part is carried in USD.
Run 2 (Dec 28 - Jan 10): the carried USD balance is taken from her new CAD earnings at run 2's own typed rate.
Run after dispatch_pay_chain.py (needs Sofia's truck 301 and her agreement). Dates of the new Trips are set in the database.
"""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
import api_chain as a
import dispatch_pay_chain as c
from datetime import datetime
D = c.D
stamp = datetime.now().strftime("%m%d%H%M")


def sofia_trip(ref, cur, customer_rate, when):
    ld = a.new_load(ref, cur, str(D(customer_rate) + 200), customer_rate, a.TORONTO, a.ALBANY if cur == "USD" else a.HAMILTON, "Packaged beverages")
    t = a.new_trip([ld["id"]])
    truck = int(c.sql("select id from trucks where owner_person_id = 134 order by id desc limit 1"))
    a.assign(t["id"], c.SOFIA, truck, 1)
    a.step("start trip", "POST", f"/trips/{t['id']}/execution-signal", {"source": "dispatcher_manual"})
    a.step("accept custody", "POST", f"/trips/{t['id']}/loads/{ld['id']}/accept-custody", {})
    a.step("final delivery", "POST", f"/trips/{t['id']}/loads/{ld['id']}/final-delivery", {})
    pod = c.upload_pod(ld["id"], f"BOL_signed_{ld['load_number']}.pdf")
    a.step("clear POD", "POST", f"/loads/{ld['id']}/pod/{pod}/review", {"decision": "cleared", "note": "Signed by receiver, legible"})
    a.step("complete trip", "POST", f"/trips/{t['id']}/complete", {})
    c.sql(f"update trips set assigned_at = timestamp with time zone '{when} 08:00+00', completed_at = timestamp with time zone '{when} 17:00+00' where id = {t['id']}")
    return ld


def toll(day, agency, amount, cur):
    tag = datetime.now().strftime("%m%d%H%M%S")
    order = int(c.sql("select coalesce(max(source_row_order),0) from toll_transactions where batch_id=7")) + 1
    plate = c.sql("select plate_number from trucks where owner_person_id = 134 order by id desc limit 1")
    truck = c.sql("select id from trucks where owner_person_id = 134 order by id desc limit 1")
    c.sql(f"""insert into toll_transactions (tenant_id,batch_id,provider_transaction_id,source_row_order,transaction_datetime_source,transaction_date,
        transaction_datetime,truck_id,unit_number_snapshot,toll_agency_code,toll_agency_name,amount,currency,transaction_type,read_type,plate_number,
        plate_state,provider_raw)
        select tenant_id,batch_id,'DPT{tag}',{order},'{day} 10:05:00',date '{day}',timestamp with time zone '{day} 10:05:00+00',{truck},'301',
        '{agency[:5].upper()}','{agency}',{amount},'{cur}',transaction_type,read_type,'{plate}',plate_state,'{{}}'::jsonb from toll_transactions where id=31""")


def statement(run):
    return next(s for s in run["statements"] if s["person_id"] == c.SOFIA)


if __name__ == "__main__":
    a.login()
    # Run 1
    sofia_trip(f"DPC-{stamp}11", "CAD", "800.00", "2026-12-15")
    toll("2026-12-16", "Thruway", "2400.00", "USD")
    r1 = a.step("pay run 1", "POST", "/pay-runs", {"period_start": "2026-12-14", "period_end": "2026-12-27", "bank_rate_usd_cad": "1.3950"})
    s1 = statement(r1)
    # worked out by hand: CAD net 720.00 - parking part 2 of 2 125.00 = 595.00; USD toll 2400.00 -> CAD 595.00 = USD 426.52 covers part
    a.check("run 1 payday is Thu Dec 31 (Friday Jan 1 is a holiday)", s1["terms"]["payday"] == "2026-12-31", s1["terms"]["payday"])
    a.check("run 1: CAD 595.00 converted to USD 426.52", [(x["from"], x["from_amount"], x["to"], x["to_amount"]) for x in s1["settlement"]["conversions"]] == [("CAD", 595.0, "USD", 426.52)], s1["settlement"]["conversions"])
    a.check("run 1: USD 1,973.48 shortfall stays in USD, nothing paid", s1["settlement"]["shortfall"] == {"USD": 1973.48} and not s1["settlement"]["payout"], s1["settlement"])
    # Run 2
    sofia_trip(f"DPC-{stamp}12", "CAD", "3000.00", "2027-01-05")
    r2 = a.step("pay run 2", "POST", "/pay-runs", {"period_start": "2026-12-28", "period_end": "2027-01-10", "bank_rate_usd_cad": "1.4100"})
    s2 = statement(r2)
    carried = [x for x in s2["lines"] if x["source_module"] == "carry_forward"]
    a.check("run 2 carries the USD 1,973.48 in its original currency", [(x["currency"], x["amount"]) for x in carried] == [("USD", 1973.48)], carried)
    # CAD net 2700.00 - parking 125.00 - insurance 1500.00 = 1075.00 available; USD need 1973.48 at 1.4100 -> CAD 2782.61 > 1075, so CAD 1075.00 = USD 762.41 is taken
    conv = [(x["from"], x["from_amount"], x["to"], x["to_amount"]) for x in s2["settlement"]["conversions"]]
    a.check("run 2 takes CAD 1,075.00 = USD 762.41 at its own rate", conv == [("CAD", 1075.0, "USD", 762.41)], conv)
    a.check("run 2 carries the remaining USD 1,211.07", s2["settlement"]["shortfall"] == {"USD": 1211.07}, s2["settlement"]["shortfall"])
    for r in (r1, r2):
        pass
    a.finish(0)
