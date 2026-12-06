import { useCallback, useEffect, useState, type FormEvent } from "react";
import { createTerminal, listTerminals, type TerminalCreateInput, type TerminalOption } from "../../api";
import { FORM_INPUT_CLS } from "./FormField";

const FIELDS: [keyof TerminalCreateInput, string][] = [
  ["name", "Yard name"],
  ["street", "Street"],
  ["city", "City"],
  ["state_or_province", "Province / state"],
  ["postal_code", "Postal code"],
  ["country", "Country (2 letters)"],
];

/** Company yards: where a trailer can be dropped and picked up again. */
export default function YardsPanel() {
  const [yards, setYards] = useState<TerminalOption[]>([]);
  const [form, setForm] = useState<Record<string, string>>({});
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    listTerminals()
      .then((r) => setYards(r.items))
      .catch((e: unknown) => setError(e instanceof Error ? e.message : "Could not load yards."));
  }, []);
  useEffect(load, [load]);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const filled = Object.fromEntries(Object.entries(form).filter(([, v]) => v.trim()));
      await createTerminal(filled as TerminalCreateInput);
      setForm({});
      setOpen(false);
      load();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Could not add the yard.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="rounded border border-[var(--trk-border)] p-3 text-sm">
      <div className="flex flex-wrap items-center gap-3">
        <h2 className="font-semibold text-[var(--trk-text)]">Yards</h2>
        <span className="text-[var(--trk-text-muted)]">
          {yards.length ? yards.map((y) => y.name).join(", ") : "No yards yet."}
        </span>
        <button type="button" className="ml-auto underline" onClick={() => setOpen((v) => !v)}>
          {open ? "Cancel" : "+ Add yard"}
        </button>
      </div>
      {open && (
        <form onSubmit={submit} className="mt-3 grid grid-cols-1 gap-2 md:grid-cols-3">
          {FIELDS.map(([key, label]) => (
            <input
              key={key}
              aria-label={label}
              placeholder={label}
              required={key === "name"}
              maxLength={key === "country" ? 2 : undefined}
              value={form[key] ?? ""}
              onChange={(e) => setForm((f) => ({ ...f, [key]: e.target.value }))}
              className={FORM_INPUT_CLS}
            />
          ))}
          <button type="submit" disabled={busy} className="rounded border border-[var(--trk-border)] px-3 py-1">
            Save yard
          </button>
        </form>
      )}
      {error && <p role="alert" className="mt-2 text-red-500">{error}</p>}
    </section>
  );
}
