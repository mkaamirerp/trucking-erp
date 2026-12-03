import { useEffect, useState } from "react";
import { listFleetOwnerCandidates, type FleetOwnerCandidate } from "../../api";

/** Owner select for owner-operator units: lists active owner-operators only. */
export default function FleetOwnerPicker({
  value,
  onChange,
  className,
}: {
  value: string;
  onChange: (v: string) => void;
  className: string;
}) {
  const [drivers, setDrivers] = useState<FleetOwnerCandidate[] | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    listFleetOwnerCandidates()
      .then((rows) => {
        if (!alive) return;
        setDrivers(rows);
        if (rows.length === 0) setMessage("No active owner-operators found. Add the owner as an owner-operator in People first.");
      })
      .catch((err: unknown) => {
        if (!alive) return;
        const status = (err as { status?: number } | null)?.status;
        setMessage(
          status === 401 || status === 403
            ? "You do not have access to the owner-operator list, so an owner cannot be picked. Ask an administrator."
            : "The owner-operator list could not be loaded. Try again later.",
        );
      });
    return () => {
      alive = false;
    };
  }, []);

  return (
    <>
      <select value={value} onChange={(e) => onChange(e.target.value)} className={className}>
        <option value="">{drivers === null && !message ? "Loading…" : "Select owner (owner-operator)…"}</option>
        {(drivers ?? []).map((p) => (
          <option key={p.person_id} value={String(p.person_id)}>
            {p.first_name} {p.last_name}
          </option>
        ))}
        {value && !(drivers ?? []).some((p) => String(p.person_id) === value) && <option value={value}>Person #{value}</option>}
      </select>
      {message && <p className="mt-1 text-xs text-amber-500">{message}</p>}
    </>
  );
}
