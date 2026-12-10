import { Fragment, useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { listPeopleForWorkspace, type PeopleListItem } from "@/api";
import { useScreenState, useScrollMemory } from "@/lib/screenState";
import { addPayCharge, cancelPayCharge, listPayCharges, type PayCharge } from "@/payApi";

const input = "rounded border border-[var(--trk-border)] bg-[var(--trk-surface)] px-2 py-1 text-sm text-[var(--trk-text)]";
const button = "rounded border border-[var(--trk-border)] px-3 py-1 text-sm font-semibold text-[var(--trk-text)] disabled:opacity-45";
const label = "flex flex-col gap-1 text-xs text-[var(--trk-text-muted)]";
const SUGGESTED = ["Cash advance", "Lost key", "Lost phone", "Phone bill", "Hotel", "Car rental", "Accident deductible"];
const STATUS = { open: "Open", paid: "Paid", cancelled: "Cancelled" } as const;

const message = (e: unknown) => (e instanceof Error ? e.message : "Request failed");

/** Charges Payroll adds to a person, with total, paid and left. Each draft pay run takes the next instalment. */
export default function PayChargesPage() {
  const [items, setItems] = useState<PayCharge[]>([]);
  const [types, setTypes] = useState<string[]>([]);
  const [people, setPeople] = useState<PeopleListItem[]>([]);
  const [loaded, setLoaded] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [personFilter, setPersonFilter] = useScreenState("charges.person", "");
  const [openId, setOpenId] = useScreenState<number | null>("charges.openId", null);
  const rootRef = useRef<HTMLDivElement>(null);
  useScrollMemory("charges", rootRef, loaded);

  const load = useCallback(async () => {
    try {
      const [charges, list] = await Promise.all([listPayCharges(), listPeopleForWorkspace({ limit: 200 })]);
      setItems(charges.items);
      setTypes(charges.types);
      setPeople(list);
      setLoaded(true);
    } catch (e) {
      setError(message(e));
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const add = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    const total = String(data.get("total"));
    setBusy(true);
    setError(null);
    try {
      const next = await addPayCharge({
        person_id: Number(data.get("person")),
        type_name: String(data.get("type")),
        reason: String(data.get("reason")),
        total,
        per_pay: String(data.get("per_pay") || "") || total,
        currency: String(data.get("currency")),
        start_date: String(data.get("start")),
      });
      setItems(next.items);
      setTypes(next.types);
      form.reset();
    } catch (e) {
      setError(message(e));
    } finally {
      setBusy(false);
    }
  };

  const cancel = async (charge: PayCharge) => {
    const reason = window.prompt(`Cancel "${charge.type}" for ${charge.person_name}? Give the reason:`)?.trim();
    if (!reason) return;
    setError(null);
    try {
      setItems((await cancelPayCharge(charge.id, reason)).items);
    } catch (e) {
      setError(message(e));
    }
  };

  const shown = personFilter ? items.filter((c) => String(c.person_id) === personFilter) : items;
  const names = [...new Set([...types, ...SUGGESTED.filter((s) => !types.some((t) => t.toLowerCase() === s.toLowerCase()))])];
  const charged = [...new Map(items.map((c) => [c.person_id, c.person_name])).entries()];

  return (
    <div ref={rootRef} className="mx-auto w-full max-w-[1000px] space-y-4 px-4 py-6">
      <Link to="/payroll" className="text-sm text-[var(--trk-text-muted)]">&larr; Pay runs</Link>
      <h1 className="text-lg font-semibold text-[var(--trk-text)]">Charges</h1>
      {error ? <div className="text-sm text-[var(--trk-danger)]">{error}</div> : null}

      <form className="flex flex-wrap items-end gap-2" onSubmit={(e) => void add(e)}>
        <label className={label}>Person
          <select className={input} name="person" required defaultValue="">
            <option value="" disabled>Choose…</option>
            {people.map((p) => (
              <option key={p.id} value={p.id}>{p.first_name} {p.last_name}</option>
            ))}
          </select>
        </label>
        <label className={label}>Type (pick one or type a new one)
          <input className={input} name="type" list="charge-types" maxLength={80} required />
          <datalist id="charge-types">{names.map((n) => <option key={n} value={n} />)}</datalist>
        </label>
        <label className={label}>Reason <input className={input} name="reason" maxLength={500} required /></label>
        <label className={label}>Total <input className={`${input} w-28`} name="total" type="number" step="0.01" min="0.01" required /></label>
        <label className={label}>Per pay (empty = all at once) <input className={`${input} w-28`} name="per_pay" type="number" step="0.01" min="0.01" /></label>
        <label className={label}>Currency
          <select className={input} name="currency" required defaultValue="">
            <option value="" disabled>Choose…</option>
            <option value="CAD">CAD</option>
            <option value="USD">USD</option>
          </select>
        </label>
        <label className={label}>Start from <input className={input} name="start" type="date" required /></label>
        <button type="submit" className={button} disabled={busy}>+ Add charge</button>
      </form>

      {charged.length > 1 ? (
        <label className="text-xs text-[var(--trk-text-muted)]">Show{" "}
          <select className={input} value={personFilter} onChange={(e) => setPersonFilter(e.target.value)}>
            <option value="">Everyone</option>
            {charged.map(([id, name]) => <option key={id} value={id}>{name}</option>)}
          </select>
        </label>
      ) : null}

      {loaded && shown.length === 0 ? <div className="text-sm text-[var(--trk-text-muted)]">No charges yet.</div> : null}
      {shown.length > 0 ? (
        <div className="overflow-x-auto">
          <table className="w-full text-sm text-[var(--trk-text)]">
            <thead>
              <tr className="text-left text-xs text-[var(--trk-text-muted)]">
                <th className="py-1">Person</th><th>Charge</th><th className="text-right">Total</th>
                <th className="text-right">Paid</th><th className="text-right">Left</th><th className="pl-3">Status</th>
              </tr>
            </thead>
            <tbody>
              {shown.map((c) => (
                <Fragment key={c.id}>
                  <tr className="cursor-pointer border-t border-[var(--trk-border)]" onClick={() => setOpenId(openId === c.id ? null : c.id)}>
                    <td className="py-2">{c.person_name}</td>
                    <td><button type="button" className="text-left font-semibold">{c.type}</button></td>
                    <td className="text-right">{c.currency} {c.total}</td>
                    <td className="text-right">{c.paid}</td>
                    <td className="text-right font-semibold">{c.status === "cancelled" ? "—" : c.left}</td>
                    <td className="pl-3">{STATUS[c.status]}</td>
                  </tr>
                  {openId === c.id ? (
                    <tr>
                      <td colSpan={6} className="pb-3 text-[var(--trk-text-muted)]">
                        <div>{c.reason} · {c.per_pay} per pay · from {c.start_date}</div>
                        {c.history.length === 0 ? <div>Nothing taken yet.</div> : c.history.map((h) => (
                          <div key={h.pay_run_id}>
                            <Link className="underline" to={`/payroll/runs/${h.pay_run_id}`}>Pay run {h.pay_run_id}</Link>
                            {" "}({h.period_start} to {h.period_end}): {h.amount}
                          </div>
                        ))}
                        {c.cancel_reason ? <div>Cancelled: {c.cancel_reason}</div> : null}
                        {c.status === "open" ? (
                          <button type="button" className={`${button} mt-1`} onClick={() => void cancel(c)}>Cancel charge</button>
                        ) : null}
                      </td>
                    </tr>
                  ) : null}
                </Fragment>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}
    </div>
  );
}
