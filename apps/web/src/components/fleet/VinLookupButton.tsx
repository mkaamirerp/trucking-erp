import { useRef, useState } from "react";
import { lookupVin } from "../../api";
import { fillOnlyEmpty, parseApiFieldErrors, vinWarning } from "../../lib/fleetForm";

/** "Look up VIN" (NHTSA): fills only blank fields, never blocks typing or saving. */
export default function VinLookupButton({
  vin,
  current,
  allowed,
  onFill,
}: {
  vin: string;
  current: Record<string, string>;
  allowed: string[];
  onFill: (patch: Record<string, string>) => void;
}) {
  const [busy, setBusy] = useState(false);
  const [confirmed, setConfirmed] = useState(false);
  const [message, setMessage] = useState<{ tone: "ok" | "warn"; lines: string[] } | null>(null);
  const latest = useRef(current);
  latest.current = current;

  const clean = vin.trim().toUpperCase();
  const warning = vinWarning(clean);
  const canLookUp = clean !== "" && (warning === null || confirmed) && !busy;

  async function run() {
    setBusy(true);
    setMessage(null);
    try {
      const r = await lookupVin(clean);
      if (r.status !== "ok") {
        setMessage({ tone: "warn", lines: [r.error ?? "VIN lookup failed. Enter the details by hand."] });
        return;
      }
      const { patch, filled } = fillOnlyEmpty(latest.current, r.suggestions, allowed);
      onFill(patch);
      const lines = [filled.length ? `Filled: ${filled.join(", ")}.` : "Nothing to fill: the matching fields already have values."];
      if (r.info.body_class) lines.push(`Body class: ${r.info.body_class}`);
      if (r.info.weight_class) lines.push(`Weight class: ${r.info.weight_class}`);
      if (r.error) lines.push(`NHTSA note: ${r.error}`);
      setMessage({ tone: "ok", lines });
    } catch (err) {
      const { general } = parseApiFieldErrors(err, "VIN lookup failed. Enter the details by hand.");
      setMessage({ tone: "warn", lines: [general ?? "VIN lookup failed. Enter the details by hand."] });
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mt-1">
      <button
        type="button"
        onClick={run}
        disabled={!canLookUp}
        className="px-2 py-1 rounded border border-[var(--trk-border)] text-xs hover:bg-[var(--trk-bg)]/50 disabled:opacity-50"
      >
        {busy ? "Looking up…" : "Look up VIN"}
      </button>
      {warning && clean !== "" && (
        <label className="ml-2 text-xs text-[var(--trk-text-muted)]">
          <input type="checkbox" checked={confirmed} onChange={(e) => setConfirmed(e.target.checked)} className="mr-1" />
          Look up anyway
        </label>
      )}
      {message && (
        <div className={message.tone === "ok" ? "mt-1 text-xs text-[var(--trk-text-muted)]" : "mt-1 text-xs text-amber-500"}>
          {message.lines.map((l) => (
            <p key={l}>{l}</p>
          ))}
        </div>
      )}
    </div>
  );
}
