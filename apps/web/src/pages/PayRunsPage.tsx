import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useScrollMemory } from "@/lib/screenState";
import { createPayRun, listPayRuns, type PayRunSummary } from "@/payApi";

const input = "rounded border border-[var(--trk-border)] bg-[var(--trk-surface)] px-2 py-1 text-sm text-[var(--trk-text)]";
const button = "rounded border border-[var(--trk-border)] px-3 py-1 text-sm font-semibold text-[var(--trk-text)] disabled:opacity-45";

/** Pay runs: create a draft and open it. Statements are shown in the approved design on their own pages. */
export default function PayRunsPage() {
  const navigate = useNavigate();
  const [runs, setRuns] = useState<PayRunSummary[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);
  useScrollMemory("payruns", rootRef, runs.length > 0);

  const load = useCallback(async () => {
    try {
      setRuns((await listPayRuns()).items);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Request failed");
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const create = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    setBusy(true);
    setError(null);
    try {
      const run = await createPayRun(String(data.get("start")), String(data.get("end")), String(data.get("rate") || "") || undefined);
      navigate(`/payroll/runs/${run.id}`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Request failed");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div ref={rootRef} className="mx-auto w-full max-w-[900px] space-y-4 px-4 py-6">
      <div className="flex items-center justify-between gap-2">
        <h1 className="text-lg font-semibold text-[var(--trk-text)]">Pay runs</h1>
        <Link to="/payroll/charges" className={button}>Charges</Link>
      </div>
      {error ? <div className="text-sm text-[var(--trk-danger)]">{error}</div> : null}
      <form className="flex flex-wrap items-end gap-2" onSubmit={(e) => void create(e)}>
        <label className="text-xs text-[var(--trk-text-muted)]">Period start <input className={input} type="date" name="start" required /></label>
        <label className="text-xs text-[var(--trk-text-muted)]">Period end <input className={input} type="date" name="end" required /></label>
        <label className="text-xs text-[var(--trk-text-muted)]">Bank rate (CAD per 1 USD) <input className={input} type="number" step="0.0001" min="0" name="rate" /></label>
        <button type="submit" className={button} disabled={busy}>Create draft run</button>
      </form>
      <div className="flex flex-col gap-2">
        {runs.map((r) => (
          <button key={r.id} type="button" className={`${button} text-left`} onClick={() => navigate(`/payroll/runs/${r.id}`)}>
            Pay run {r.id} &middot; {r.period_start} to {r.period_end}{r.voided ? " (voided)" : ""}
          </button>
        ))}
      </div>
    </div>
  );
}
