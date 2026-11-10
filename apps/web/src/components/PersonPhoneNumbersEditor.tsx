import type { CSSProperties } from "react";
import {
  PERSON_PHONE_KIND_LABEL,
  PERSON_PHONE_KINDS,
  nextAvailablePhoneKind,
  usedPhoneKinds,
  type PersonPhoneKind,
  type PersonPhoneRow,
} from "./personPhoneNumbers";

const defaultFieldStyle: CSSProperties = {
  borderColor: "var(--trk-border)",
  background: "var(--trk-bg)",
  color: "var(--trk-text)",
};

type PersonPhoneNumbersEditorProps = {
  rows: PersonPhoneRow[];
  onChange: (rows: PersonPhoneRow[]) => void;
  inputClassName?: string;
  selectClassName?: string;
  addButtonClassName?: string;
  removeButtonClassName?: string;
  showValidation?: boolean;
  label?: string;
  /** Applied to type dropdown and number input (People workspace theme). */
  fieldStyle?: CSSProperties;
};

export default function PersonPhoneNumbersEditor({
  rows,
  onChange,
  inputClassName = "",
  selectClassName = "",
  addButtonClassName = "",
  removeButtonClassName = "",
  showValidation = false,
  label = "Phone numbers",
  fieldStyle,
}: PersonPhoneNumbersEditorProps) {
  const controlStyle =
    fieldStyle === undefined ? undefined : { ...defaultFieldStyle, ...fieldStyle };
  const hasAnyNumber = rows.some((r) => r.number.trim().length > 0);
  const showRequiredError = showValidation && !hasAnyNumber;

  const updateRow = (id: string, patch: Partial<PersonPhoneRow>) => {
    onChange(rows.map((r) => (r.id === id ? { ...r, ...patch } : r)));
  };

  const removeRow = (id: string) => {
    const next = rows.filter((r) => r.id !== id);
    onChange(next.length > 0 ? next : [{ id: `ph-${Date.now()}`, kind: "mobile" as const, number: "" }]);
  };

  const addRow = () => {
    const kind = nextAvailablePhoneKind(rows);
    onChange([...rows, { id: `ph-new-${Date.now()}`, kind, number: "" }]);
  };

  const canAddAnother = rows.length < PERSON_PHONE_KINDS.length;

  return (
    <div className="space-y-2 sm:col-span-2">
      <span className="mb-1 block text-xs font-medium" style={{ color: "var(--trk-text-muted, var(--trk-text))" }}>
        {label}
      </span>
      <div className="space-y-2">
        {rows.map((row) => {
          const used = usedPhoneKinds(rows, row.id);
          const rowErr = showRequiredError && !row.number.trim() && rows[0]?.id === row.id;
          return (
            <div key={row.id} className="flex flex-wrap items-center gap-2">
              <select
                className={selectClassName || "min-w-[7.5rem] shrink-0 rounded-lg border px-2 py-2 text-sm outline-none"}
                style={controlStyle ? { ...controlStyle, colorScheme: "dark" } : { colorScheme: "dark" }}
                value={row.kind}
                onChange={(e) => updateRow(row.id, { kind: e.target.value as PersonPhoneKind })}
                aria-label="Phone type"
              >
                {PERSON_PHONE_KINDS.map((k) => (
                  <option key={k} value={k} disabled={used.has(k) && row.kind !== k}>
                    {PERSON_PHONE_KIND_LABEL[k]}
                  </option>
                ))}
              </select>
              <input
                type="tel"
                className={`${inputClassName || "min-w-[10rem] flex-1 rounded-lg border px-3 py-2 text-sm outline-none"}${rowErr ? " ring-2 ring-red-500" : ""}`}
                style={controlStyle ?? undefined}
                value={row.number}
                onChange={(e) => updateRow(row.id, { number: e.target.value })}
                placeholder="(555) 000-0000"
                aria-invalid={rowErr || undefined}
              />
              {rows.length > 1 ? (
                <button
                  type="button"
                  className={removeButtonClassName || "text-sm text-red-500 hover:underline"}
                  onClick={() => removeRow(row.id)}
                >
                  Remove
                </button>
              ) : null}
            </div>
          );
        })}
      </div>
      {canAddAnother ? (
        <button type="button" className={addButtonClassName} onClick={addRow}>
          Add another number
        </button>
      ) : null}
      {showRequiredError ? (
        <p className="text-sm text-red-500">Enter at least one phone number.</p>
      ) : null}
    </div>
  );
}
