import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import PayPageFrame from "@/components/pay/PayPageFrame";
import { voidPayRun } from "@/payApi";

const button = "rounded border border-[var(--trk-border)] px-3 py-1 text-sm font-semibold text-[var(--trk-text)] disabled:opacity-45";

/** One pay run: its people and the draft warnings, in the approved design. Opening a person shows that statement. */
export default function PayRunPage() {
  const { runId } = useParams();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [version, setVersion] = useState(0);
  const voidRun = async () => {
    setBusy(true);
    setError(null);
    try {
      await voidPayRun(Number(runId));
      setVersion((v) => v + 1);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Request failed");
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="mx-auto w-full max-w-[900px] space-y-3 px-4 py-6">
      <div className="flex items-center justify-between">
        <Link to="/payroll" className="text-sm text-[var(--trk-text-muted)]">&larr; Pay runs</Link>
        <button type="button" className={button} disabled={busy} onClick={() => void voidRun()}>Void run</button>
      </div>
      {error ? <div className="text-sm text-[var(--trk-danger)]">{error}</div> : null}
      <PayPageFrame key={version} path={`/pay-runs/${runId}/view`} title={`Pay run ${runId}`} />
    </div>
  );
}
