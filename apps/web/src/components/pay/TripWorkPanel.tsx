import { useCallback, useEffect, useState, type FormEvent } from "react";
import { addTripHours, addTripMiles, getTripWork, voidTripMiles, voidWorkHours, type TripWork } from "@/payApi";

const input = "rounded border border-[var(--trk-border)] bg-[var(--trk-surface)] px-2 py-1 text-xs text-[var(--trk-text)]";
const button = "rounded border border-[var(--trk-border)] px-2 py-1 text-xs font-semibold text-[var(--trk-text)] disabled:opacity-45";
const muted = "text-xs text-[var(--trk-text-muted)]";

/** Miles and worked hours for one Trip. Entries are typed by a person; samples are labelled. */
export default function TripWorkPanel({ tripId }: { tripId: number }) {
  const [work, setWork] = useState<TripWork | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const run = useCallback(async (action: () => Promise<unknown>) => {
    setBusy(true);
    setError(null);
    try {
      await action();
      setWork(await getTripWork(tripId));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Request failed");
    } finally {
      setBusy(false);
    }
  }, [tripId]);

  useEffect(() => {
    void run(async () => undefined);
  }, [run]);

  const submit = (event: FormEvent<HTMLFormElement>, send: (data: Record<string, string>) => Promise<unknown>) => {
    event.preventDefault();
    const data = Object.fromEntries(new FormData(event.currentTarget)) as Record<string, string>;
    void run(() => send(data));
  };

  const loadNumber = (id: number | null) => work?.loads.find((l) => l.id === id)?.load_number ?? "no Load";
  const common = (data: Record<string, string>) => ({ is_sample: data.is_sample === "on", provenance: data.provenance });
  const provenance = (
    <>
      <input className={input} name="provenance" aria-label="Where the figure came from" placeholder="Where the figure came from" required />
      <label className={muted}>
        <input type="checkbox" name="is_sample" /> Demo sample
      </label>
    </>
  );

  return (
    <section className="space-y-2">
      <h2 className="text-sm font-semibold text-[var(--trk-text)]">Miles and hours (for pay)</h2>
      {error ? <div className="text-xs text-[var(--trk-danger)]">{error}</div> : null}
      <ul className="space-y-1">
        {work?.miles.map((m) => (
          <li key={`m${m.id}`} className={muted}>
            {m.miles} {m.movement} miles, {m.origin} to {m.destination}, {loadNumber(m.load_id)}, manual
            {m.is_sample ? " · DEMO SAMPLE" : ""} · {m.provenance}{" "}
            <button type="button" className={button} disabled={busy} onClick={() => void run(() => voidTripMiles(m.id))}>Void</button>
          </li>
        ))}
        {work?.hours.map((h) => (
          <li key={`h${h.id}`} className={muted}>
            {new Date(h.started_at).toLocaleString()} to {new Date(h.ended_at).toLocaleString()}
            {h.is_sample ? " · DEMO SAMPLE" : ""} · {h.provenance}{" "}
            <button type="button" className={button} disabled={busy} onClick={() => void run(() => voidWorkHours(h.id))}>Void</button>
          </li>
        ))}
      </ul>
      <form
        className="flex flex-wrap items-center gap-2"
        aria-label="Add miles"
        onSubmit={(e) =>
          submit(e, (d) =>
            addTripMiles(tripId, {
              load_id: d.load_id ? Number(d.load_id) : null,
              movement: d.movement,
              miles: d.miles,
              origin: d.origin,
              destination: d.destination,
              ...common(d),
            }),
          )
        }
      >
        <select className={input} name="movement" aria-label="Movement">
          <option value="loaded">Loaded</option>
          <option value="empty">Empty</option>
        </select>
        <select className={input} name="load_id" aria-label="Load">
          <option value="">No Load</option>
          {work?.loads.map((l) => (
            <option key={l.id} value={l.id}>{l.load_number}</option>
          ))}
        </select>
        <input className={input} name="miles" aria-label="Miles" placeholder="Miles" type="number" step="0.1" min="0.1" required />
        <input className={input} name="origin" aria-label="From" placeholder="From" required />
        <input className={input} name="destination" aria-label="To" placeholder="To" required />
        {provenance}
        <button type="submit" className={button} disabled={busy}>Add miles</button>
      </form>
      <form
        className="flex flex-wrap items-center gap-2"
        aria-label="Add hours"
        onSubmit={(e) =>
          submit(e, (d) =>
            addTripHours(tripId, {
              started_at: new Date(d.started_at).toISOString(),
              ended_at: new Date(d.ended_at).toISOString(),
              ...common(d),
            }),
          )
        }
      >
        <input className={input} name="started_at" aria-label="Started" type="datetime-local" required />
        <input className={input} name="ended_at" aria-label="Ended" type="datetime-local" required />
        {provenance}
        <button type="submit" className={button} disabled={busy}>Add hours</button>
      </form>
    </section>
  );
}
