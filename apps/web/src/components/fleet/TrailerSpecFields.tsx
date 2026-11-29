import { useState } from "react";
import { AXLE_CONFIG_OPTIONS, TRAILER_SIZE_PRESETS, isPresetSize } from "../../lib/fleetForm";
import { FORM_INPUT_CLS } from "./FormField";

/** Axle configuration dropdown, saved as num_axles. An existing odd value stays visible as its own option. */
export function AxleConfigSelect({ value, onChange }: { value: string; onChange: (v: string) => void }) {
  const known = AXLE_CONFIG_OPTIONS.some((o) => o.value === value);
  return (
    <select value={value} onChange={(e) => onChange(e.target.value)} className={FORM_INPUT_CLS} aria-label="Axle configuration">
      <option value="">—</option>
      {AXLE_CONFIG_OPTIONS.map((o) => (
        <option key={o.value} value={o.value}>{o.label}</option>
      ))}
      {value && !known && <option value={value}>{value} axles (existing)</option>}
    </select>
  );
}

/** Size dropdown, saved as length_ft. "Other" shows a box to type the feet; odd existing values open as Other. */
export function TrailerSizeSelect({ value, onChange }: { value: string; onChange: (v: string) => void }) {
  const [otherMode, setOtherMode] = useState(() => value.trim() !== "" && !isPresetSize(value));
  const shown = otherMode ? "other" : isPresetSize(value) ? value.trim() : "";
  return (
    <>
      <select
        value={shown}
        onChange={(e) => {
          const choice = e.target.value;
          if (choice === "other") {
            setOtherMode(true);
            if (isPresetSize(value)) onChange("");
          } else {
            setOtherMode(false);
            onChange(choice);
          }
        }}
        className={FORM_INPUT_CLS}
        aria-label="Size"
      >
        <option value="">—</option>
        {TRAILER_SIZE_PRESETS.map((f) => (
          <option key={f} value={f}>{f} ft</option>
        ))}
        <option value="other">Other</option>
      </select>
      {otherMode && (
        <input
          type="number"
          min={1}
          value={value}
          onChange={(e) => onChange(e.target.value)}
          className={`${FORM_INPUT_CLS} mt-2`}
          placeholder="Feet"
          aria-label="Size in feet"
        />
      )}
    </>
  );
}
