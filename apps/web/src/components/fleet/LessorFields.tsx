import FormField, { FORM_INPUT_CLS } from "./FormField";
import { LESSOR_FIELDS, type LessorValues } from "../../lib/fleetForm";

/** The five optional rental / lease company fields (trucks and trailers). */
export default function LessorFields({ values, onChange }: { values: LessorValues; onChange: (field: keyof LessorValues, value: string) => void }) {
  return (
    <>
      {LESSOR_FIELDS.map((f) => (
        <FormField key={f.key} label={f.label}>
          <input
            value={values[f.key]}
            onChange={(e) => onChange(f.key, e.target.value)}
            className={FORM_INPUT_CLS}
            maxLength={f.maxLength}
            type={f.key === "lessor_email" ? "email" : "text"}
            aria-label={f.label}
          />
        </FormField>
      ))}
    </>
  );
}
