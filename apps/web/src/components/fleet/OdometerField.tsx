import { useState } from "react";
import FormField, { FORM_INPUT_CLS } from "./FormField";

const KM_PER_MILE = 1.609344;
export type OdometerUnit = "km" | "mi";

/** Kilometres or miles for typing. Odometers are stored in kilometres, so miles are converted as you type. */
export function OdometerUnitPicker({ unit, onChange, plain }: { unit: OdometerUnit; onChange: (u: OdometerUnit) => void; plain?: boolean }) {
  return (
    <div className={plain ? "flex flex-wrap items-center gap-4 text-sm font-normal" : "col-span-2 flex gap-4 text-sm"} role="radiogroup" aria-label="Odometer unit">
      {([["km", "Kilometres"], ["mi", "Miles"]] as const).map(([v, l]) => (
        <label key={v} className="flex items-center gap-1.5">
          <input type="radio" checked={unit === v} onChange={() => onChange(v)} /> {l}
        </label>
      ))}
      <span className="text-xs text-[var(--trk-text-muted)]">Saved in kilometres</span>
    </div>
  );
}

const fromKm = (km: string, unit: OdometerUnit) => (!km || unit === "km" ? km : String(Math.round(Number(km) / KM_PER_MILE)));
const toKm = (v: string, unit: OdometerUnit) => (!v || unit === "km" ? v : String(Math.round(Number(v) * KM_PER_MILE)));

export default function OdometerField({ label, km, unit, onKm, placeholder, plain }: { label: string; km: string; unit: OdometerUnit; onKm: (v: string) => void; placeholder?: string; plain?: boolean }) {
  // What was typed is kept while it still means the same kilometres, so rounding never rewrites it.
  const [typed, setTyped] = useState<{ unit: OdometerUnit; text: string } | null>(null);
  const shown = typed && typed.unit === unit && toKm(typed.text, unit) === km ? typed.text : fromKm(km, unit);
  return (
    <FormField label={`${label} (${unit})`} plain={plain}>
      <input type="number" min={0} value={shown} placeholder={placeholder} className={FORM_INPUT_CLS}
        onChange={(e) => { setTyped({ unit, text: e.target.value }); onKm(toKm(e.target.value, unit)); }} />
    </FormField>
  );
}
