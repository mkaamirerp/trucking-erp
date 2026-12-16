import { useCallback, useEffect, useState, type FormEvent } from "react";
import { createTerminal, deleteTerminal, listTerminals, updateTerminal, type TerminalCreateInput, type TerminalOption } from "../../api";
import { FORM_INPUT_CLS } from "./FormField";
import { errorText } from "./errorText";

const FIELDS: [keyof TerminalCreateInput, string][] = [
  ["name", "Yard name"],
  ["street", "Street"],
  ["city", "City"],
  ["state_or_province", "Province / state"],
  ["postal_code", "Postal code"],
  ["country", "Country (2 letters)"],
];

const address = (y: TerminalOption) => [y.street, y.city, y.state_or_province, y.postal_code, y.country].filter(Boolean).join(", ");

/** Company yards: where a trailer can be dropped and picked up again. */
export default function YardsPanel() {
  const [yards, setYards] = useState<TerminalOption[]>([]);
  const [form, setForm] = useState<Record<string, string>>({});
  const [editing, setEditing] = useState<number | "new" | null>(null);
  const [shown, setShown] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    listTerminals()
      .then((r) => setYards(r.items))
      .catch((e: unknown) => setError(errorText(e, "Could not load yards.")));
  }, []);
  useEffect(load, [load]);

  const close = () => { setEditing(null); setForm({}); };
  const edit = (y: TerminalOption) => {
    setError(null);
    setEditing(y.id);
    setForm(Object.fromEntries(FIELDS.map(([k]) => [k, String((y as Record<string, unknown>)[k] ?? "")])));
  };
  const remove = async (y: TerminalOption) => {
    if (!window.confirm(`Delete the yard "${y.name}"? Past loads keep their record of it.`)) return;
    setError(null);
    try {
      await deleteTerminal(y.id);
      load();
    } catch (err) {
      setError(errorText(err, "Could not delete the yard."));
    }
  };
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      if (editing === "new") {
        const filled = Object.fromEntries(Object.entries(form).filter(([, v]) => v.trim()));
        await createTerminal(filled as TerminalCreateInput);
      } else if (editing !== null) {
        await updateTerminal(editing, Object.fromEntries(FIELDS.map(([k]) => [k, (form[k] ?? "").trim() || null])));
      }
      close();
      load();
    } catch (err) {
      setError(errorText(err, "Could not save the yard."));
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="rounded border border-[var(--trk-border)] p-3 text-sm">
      <div className="flex flex-wrap items-center gap-3">
        <h2 className="font-semibold text-[var(--trk-text)]">Yards</h2>
        {!yards.length && <span className="text-[var(--trk-text-muted)]">No yards yet.</span>}
        <button type="button" className="ml-auto underline" onClick={() => (editing === "new" ? close() : (setForm({}), setEditing("new")))}>
          {editing === "new" ? "Cancel" : "+ Add yard"}
        </button>
      </div>
      {yards.length > 0 && (
        <ul className="mt-2 divide-y divide-[var(--trk-border)]">
          {yards.map((y) => (
            <li key={y.id} className="py-1.5">
              <div className="flex flex-wrap items-center gap-3">
                <span className="font-medium text-[var(--trk-text)]">{y.name}</span>
                <span className="text-[var(--trk-text-muted)]">{y.city ?? ""}</span>
                <span className="ml-auto flex gap-3">
                  <button type="button" className="underline" aria-expanded={shown === y.id} onClick={() => setShown(shown === y.id ? null : y.id)}>Details</button>
                  <button type="button" className="underline" onClick={() => edit(y)}>Edit</button>
                  <button type="button" className="underline text-red-400" onClick={() => void remove(y)}>Delete</button>
                </span>
              </div>
              {shown === y.id && (
                <p className="mt-1 text-[var(--trk-text-muted)]">
                  {address(y) || "No address entered."}{y.created_at ? ` · added ${new Date(y.created_at).toLocaleDateString()}` : ""}
                </p>
              )}
            </li>
          ))}
        </ul>
      )}
      {editing !== null && (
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
            {editing === "new" ? "Save yard" : "Save changes"}
          </button>
          {editing !== "new" && <button type="button" onClick={close} className="rounded px-3 py-1 underline">Cancel</button>}
        </form>
      )}
      {error && <p role="alert" className="mt-2 text-red-500">{error}</p>}
    </section>
  );
}
