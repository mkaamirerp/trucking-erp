import { useEffect, useState } from "react";
import { getPersonPayPeriods, type PersonPayPeriod, type PersonPayPeriods } from "../api";

const muted = "var(--trk-text-muted)";
const border = "var(--trk-border)";

const day = (iso: string) =>
  new Date(`${iso}T12:00:00`).toLocaleDateString("en-CA", { weekday: "short", month: "short", day: "numeric", year: "numeric" });

/** "CAD 212.50"; a shortfall (charges bigger than earnings) is shown as a negative amount. */
function netText(p: PersonPayPeriod) {
  const parts = [
    ...Object.entries(p.net).map(([c, v]) => `${c === "none" ? "" : c} ${v}`.trim()),
    ...Object.entries(p.shortfall).map(([c, v]) => `${c === "none" ? "" : c} −${v}`.trim()),
  ];
  return parts.length ? parts.join(" + ") : "0.00";
}

const STATUS: Record<PersonPayPeriod["status"], string> = {
  not_started: "Not started",
  in_progress: "Earning now",
  upcoming: "Upcoming pay",
  pay_date_passed: "Pay date passed",
};

/** Every pay period from the first week: earnings, deductions and the date it is paid. Pay runs behind. */
export default function PersonPayPanel({ personId }: { personId: number }) {
  const [data, setData] = useState<PersonPayPeriods | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    getPersonPayPeriods(personId)
      .then((d) => !cancelled && setData(d))
      .catch((e: unknown) => !cancelled && setError(e instanceof Error ? e.message : "Unable to load pay."));
    return () => {
      cancelled = true;
    };
  }, [personId]);

  if (error) return <p className="mb-4 text-xs" style={{ color: "var(--trk-danger)" }}>{error}</p>;
  if (!data) return <p className="mb-4 text-xs" style={{ color: muted }}>Loading pay…</p>;
  if (!data.periods.length) return <p className="mb-4 text-xs" style={{ color: muted }}>{data.message}</p>;

  const today = new Date().toLocaleDateString("en-CA");
  const next = data.periods.find((p) => p.payday && p.payday >= today);

  return (
    <div className="mb-5 text-xs">
      {next ? (
        <div className="mb-3 rounded-lg border px-3 py-2.5" style={{ borderColor: "var(--trk-accent)" }}>
          <div className="text-sm font-semibold">Next pay: {day(next.payday!)} · {netText(next)}</div>
          <div style={{ color: muted }}>
            For work {day(next.period_start)} to {day(next.period_end)}
            {next.status === "upcoming" ? "" : " (amount so far)"}
          </div>
        </div>
      ) : null}
      <div className="space-y-1.5">
        {[...data.periods].reverse().map((p) => (
          <details key={`${p.period_start}-${p.period_end}`} className="rounded-lg border px-3 py-2" style={{ borderColor: border }}>
            <summary className="cursor-pointer">
              <span className="font-medium">{day(p.period_start)} – {day(p.period_end)}</span>
              {" · "}{netText(p)}{" · "}
              <span style={{ color: muted }}>{STATUS[p.status]} · {p.payday ? `pays ${day(p.payday)}` : "pay date not set"}</span>
            </summary>
            <div className="mt-2 space-y-1">
              {p.lines.length === 0 ? <div style={{ color: muted }}>No earnings or deductions yet.</div> : null}
              {p.lines.map((l, i) => (
                <div key={i} className="flex justify-between gap-3">
                  <span>{l.description}</span>
                  <span className="whitespace-nowrap">{l.kind === "earning" ? "" : "−"}{l.currency} {Number(l.amount).toFixed(2)}</span>
                </div>
              ))}
              {p.notes.map((n, i) => (
                <div key={`n${i}`} style={{ color: muted }}>• {n.replace("held back", "not included yet")}</div>
              ))}
            </div>
          </details>
        ))}
      </div>
      <p className="mt-2" style={{ color: muted }}>Draft figures, not a payment record.</p>
    </div>
  );
}
