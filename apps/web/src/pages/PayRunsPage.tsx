import { useCallback, useEffect, useState, type FormEvent } from "react";
import StatementRecords from "@/components/pay/StatementRecords";
import { createPayRun, getPayRun, listPayRuns, voidPayRun, type PayRun, type PayRunSummary } from "@/payApi";

const input = "rounded border border-[var(--trk-border)] bg-[var(--trk-surface)] px-2 py-1 text-sm text-[var(--trk-text)]";
const button = "rounded border border-[var(--trk-border)] px-3 py-1 text-sm font-semibold text-[var(--trk-text)] disabled:opacity-45";
const cell = "border-b border-[var(--trk-border)] px-2 py-1 text-left text-xs text-[var(--trk-text)]";

/** Draft pay runs. Nothing here pays anyone. */
export default function PayRunsPage() {
  const [runs, setRuns] = useState<PayRunSummary[]>([]);
  const [run, setRun] = useState<PayRun | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const act = useCallback(async (action: () => Promise<PayRun | null>) => {
    setBusy(true);
    setError(null);
    try {
      const next = await action();
      if (next) setRun(next);
      setRuns((await listPayRuns()).items);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Request failed");
    } finally {
      setBusy(false);
    }
  }, []);

  useEffect(() => {
    void act(async () => null);
  }, [act]);

  const create = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    void act(() => createPayRun(String(data.get("start")), String(data.get("end"))));
  };

  return (
    <div className="mx-auto w-full max-w-5xl space-y-4 px-4 py-6">
      <h1 className="text-lg font-semibold text-[var(--trk-text)]">Pay runs (draft only)</h1>
      <p className="text-xs text-[var(--trk-text-muted)]">
        Drafts built from recorded miles, hours, fuel and tolls. No payment is made. Check every open item before relying on an amount.
      </p>
      {error ? <div className="text-sm text-[var(--trk-danger)]">{error}</div> : null}
      <form className="flex flex-wrap items-end gap-2" onSubmit={create}>
        <label className="text-xs text-[var(--trk-text-muted)]">Period start <input className={input} type="date" name="start" required /></label>
        <label className="text-xs text-[var(--trk-text-muted)]">Period end <input className={input} type="date" name="end" required /></label>
        <button type="submit" className={button} disabled={busy}>Create draft run</button>
      </form>
      <div className="flex flex-wrap gap-2">
        {runs.map((r) => (
          <button key={r.id} type="button" className={button} onClick={() => void act(() => getPayRun(r.id))}>
            Run {r.id}: {r.period_start} to {r.period_end}{r.voided ? " (voided)" : ""}
          </button>
        ))}
      </div>
      {run ? (
        <div className="space-y-4">
          <div className="flex items-center gap-3">
            <h2 className="text-sm font-semibold text-[var(--trk-text)]">
              Run {run.id} · {run.voided ? "VOIDED" : "DRAFT, NOT FOR PAYMENT"}
            </h2>
            <button type="button" className={button} onClick={() => window.print()}>Print / save PDF</button>
            {run.voided ? null : (
              <button type="button" className={button} disabled={busy} onClick={() => void act(() => voidPayRun(run.id))}>Void run</button>
            )}
          </div>
          {run.statements.map((s) => (
            <section key={s.id} className="rounded border border-[var(--trk-border)] p-3">
              <h3 className="text-sm font-semibold text-[var(--trk-text)]">{s.name} (Person {s.person_id})</h3>
              <p className="text-xs font-semibold text-[var(--trk-danger)]">
                {s.settlement_status === "blocked" ? "SETTLEMENT BLOCKED" : "SETTLEMENT NOT EVALUATED"}: {s.settlement_reason}
                {" "}Totals below are calculated, not payable.
              </p>
              <p className="text-xs text-[var(--trk-text-muted)]">
                Terms on file: {Object.entries(s.terms).filter(([, v]) => v != null).map(([k, v]) => `${k}=${v}`).join(", ")}
              </p>
              <table className="mt-2 w-full">
                <thead>
                  <tr>
                    {["Type", "Description", "Source record", "Quantity", "Rate", "Amount", "Currency"].map((h) => (
                      <th key={h} className={cell}>{h}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {s.lines.map((l) => (
                    <tr key={`${l.source_module}-${l.source_id}`}>
                      <td className={cell}>{l.kind}</td>
                      <td className={cell}>{l.description}{l.is_sample ? " · DEMO SAMPLE" : ""}</td>
                      <td className={cell}>{l.source_module} #{l.source_id}</td>
                      <td className={cell}>{l.quantity ?? ""}</td>
                      <td className={cell}>{l.rate ?? ""}</td>
                      <td className={cell}>{l.amount}</td>
                      <td className={cell}>{l.currency ?? "not recorded"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {s.totals.map((t) => (
                <p key={t.currency ?? "none"} className="text-xs text-[var(--trk-text)]">
                  {t.currency ?? "Currency not recorded"}: earnings {t.earnings}, deductions {t.deductions}
                </p>
              ))}
              <StatementRecords records={s.records} onError={setError} />
              <ul className="mt-2 list-disc pl-5 text-xs text-[var(--trk-danger)]">
                {s.blockers.map((b) => <li key={b}>{b}</li>)}
              </ul>
            </section>
          ))}
        </div>
      ) : null}
    </div>
  );
}
