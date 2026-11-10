import {
  PERSON_PHONE_KIND_LABEL,
  PERSON_PHONE_KINDS,
  nextAvailablePhoneKind,
  usedPhoneKinds,
  type PersonPhoneKind,
  type PersonPhoneRow,
} from "./personPhoneNumbers";

type PersonPhoneNumbersEditorProps = {
  rows: PersonPhoneRow[];
  onChange: (rows: PersonPhoneRow[]) => void;
  inputClassName?: string;
  selectClassName?: string;
  addButtonClassName?: string;
  removeButtonClassName?: string;
  showValidation?: boolean;
  label?: string;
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
}: PersonPhoneNumbersEditorProps) {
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
      <div className="text-sm font-medium" style={{ color: "var(--trk-text, inherit)" }}>
        {label}
      </div>
      <div className="space-y-2">
        {rows.map((row) => {
          const used = usedPhoneKinds(rows, row.id);
          const rowErr = showRequiredError && !row.number.trim() && rows[0]?.id === row.id;
          return (
            <div key={row.id} className="flex flex-wrap items-center gap-2">
              <select
                className={selectClassName}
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
                className={`${inputClassName}${rowErr ? " ring-2 ring-red-500" : ""}`}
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
