import { useCallback, useEffect, useState } from "react";
import type { CSSProperties } from "react";
import {
  getApplicationSetupEmployment,
  getPersonOoFuelPricing,
  putApplicationSetupEmployment,
  putPersonOoFuelPricing,
  type OoFuelPricingChoice,
  type PersonEmploymentSetup,
} from "../api";

const C = {
  surface: "var(--trk-surface)",
  border: "var(--trk-border)",
  accent: "var(--trk-accent)",
  red: "var(--trk-danger)",
  green: "var(--trk-success)",
  text: "var(--trk-text)",
  muted: "var(--trk-text-muted)",
  muted2: "var(--trk-border-strong)",
};

const EMPLOYMENT_TYPES = [
  { value: "employee", label: "Company driver" },
  { value: "driver_inc", label: "Driver Inc." },
  { value: "owner_operator", label: "Owner-operator" },
] as const;

/** The four owner-operator fuel options (Fuel MASTER section 3.C). */
const FUEL_MODES: { value: OoFuelPricingChoice["pricing_mode"]; label: string; help: string }[] = [
  { value: "NO_DISCOUNT", label: "Pump price", help: "Charge the pump/retail price; no company discount is passed through." },
  { value: "FULL_PROVIDER_DISCOUNT", label: "Full provider discount", help: "Pass the full provider discount to the owner-operator." },
  { value: "FIXED_DISCOUNT", label: "Fixed discount per litre/gallon", help: "A fixed amount off each litre/gallon." },
  { value: "PERCENT_OF_PROVIDER_DISCOUNT", label: "Percent of provider discount", help: "Pass a percentage of the provider discount." },
];

const cardStyle: CSSProperties = {
  background: C.surface,
  border: `1px solid ${C.border}`,
  borderRadius: 12,
  padding: "16px 18px",
  marginBottom: 10,
};
const labelStyle: CSSProperties = { fontFamily: "'Bebas Neue', sans-serif", fontSize: 12, letterSpacing: 2, color: C.muted, marginBottom: 10 };
const inputStyle: CSSProperties = {
  padding: "8px 10px",
  borderRadius: 8,
  border: `1px solid ${C.border}`,
  background: "var(--trk-surface-2)",
  color: C.text,
  fontSize: 13,
  width: 160,
};

export type PersonEmploymentSetupPanelProps =
  | {
      mode: "application";
      applicationId: number;
      editable: boolean;
      onAfterPersist?: () => void;
      onEmploymentTypeChange?: (type: string | null) => void;
    }
  | { mode: "person"; personId: number; editable: boolean; onAfterPersist?: () => void };

function errorText(e: unknown): string {
  const raw = e instanceof Error ? e.message : "Save failed";
  const m = raw.match(/"detail"\s*:\s*"([^"]+)"/);
  return m ? m[1] : raw;
}

/**
 * Who this hire is: company driver or owner-operator, plus (owner-operator) the fuel option.
 * Application mode: picked by the hiring admin (Combined) or HR (Segmented) and kept on the application until approval.
 * Person mode: shows the employment type and lets authorized HR change the fuel option (effective-dated).
 */
export default function PersonEmploymentSetupPanel(props: PersonEmploymentSetupPanelProps) {
  const { editable, onAfterPersist } = props;
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [type, setType] = useState<string>("");
  const [mode, setMode] = useState<string>("");
  const [fixed, setFixed] = useState<string>("");
  const [percent, setPercent] = useState<string>("");

  const apply = useCallback((v: { employment_relationship_type?: string | null; pricing?: OoFuelPricingChoice | null }) => {
    setType(v.employment_relationship_type ?? "");
    setMode(v.pricing?.pricing_mode ?? "");
    setFixed(v.pricing?.fixed_discount_per_unit != null ? String(v.pricing.fixed_discount_per_unit) : "");
    // stored as a fraction (0.20); shown as a percent (20)
    setPercent(v.pricing?.percent_of_provider_discount != null ? String(Number(v.pricing.percent_of_provider_discount) * 100) : "");
  }, []);

  const personId = props.mode === "person" ? props.personId : 0;
  const applicationId = props.mode === "application" ? props.applicationId : 0;
  const onTypeChange = props.mode === "application" ? props.onEmploymentTypeChange : undefined;

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      if (props.mode === "application") {
        const row = await getApplicationSetupEmployment(applicationId);
        apply({ employment_relationship_type: row?.employment_relationship_type, pricing: row?.oo_fuel_pricing });
        onTypeChange?.(row?.employment_relationship_type ?? null);
      } else {
        const row = await getPersonOoFuelPricing(personId);
        apply({ employment_relationship_type: row.employment_relationship_type, pricing: row.pricing });
      }
    } catch (e: unknown) {
      setError(errorText(e));
    } finally {
      setLoading(false);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [props.mode, applicationId, personId, apply]);

  useEffect(() => {
    void load();
  }, [load]);

  const isOO = type === "owner_operator";

  const buildChoice = (): OoFuelPricingChoice | null => {
    if (!mode) return null;
    const c: OoFuelPricingChoice = { pricing_mode: mode };
    if (mode === "FIXED_DISCOUNT") c.fixed_discount_per_unit = fixed.trim() || null;
    if (mode === "PERCENT_OF_PROVIDER_DISCOUNT") {
      const n = Number(percent);
      c.percent_of_provider_discount = percent.trim() && Number.isFinite(n) ? String(n / 100) : null;
    }
    return c;
  };

  const onSave = async () => {
    setError(null);
    setNotice(null);
    if (props.mode === "application" && !type) {
      setError("Choose company driver or owner-operator.");
      return;
    }
    const choice = buildChoice();
    if (isOO && !choice) {
      setError("Pick one of the four fuel options for an owner-operator.");
      return;
    }
    setSaving(true);
    try {
      if (props.mode === "application") {
        const body: PersonEmploymentSetup = { employment_relationship_type: type, oo_fuel_pricing: isOO ? choice : null };
        const saved = await putApplicationSetupEmployment(applicationId, body);
        apply({ employment_relationship_type: saved.employment_relationship_type, pricing: saved.oo_fuel_pricing });
        onTypeChange?.(saved.employment_relationship_type);
      } else if (choice) {
        const saved = await putPersonOoFuelPricing(personId, choice);
        apply({ employment_relationship_type: saved.employment_relationship_type, pricing: saved.pricing });
      }
      setNotice("Saved");
      window.setTimeout(() => setNotice(null), 2500);
      onAfterPersist?.();
    } catch (e: unknown) {
      setError(errorText(e));
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return (
      <div style={cardStyle}>
        <div style={labelStyle}>Employment</div>
        <div style={{ fontSize: 13, color: C.muted }}>Loading…</div>
      </div>
    );
  }

  const typeEditable = editable && props.mode === "application";
  const fuelEditable = editable;

  return (
    <div style={{ ...cardStyle, borderColor: `${C.accent}55` }}>
      <div style={{ ...labelStyle, color: C.accent }}>Employment</div>
      <div style={{ fontSize: 12, color: C.muted2, marginBottom: 12, lineHeight: 1.5 }}>
        {props.mode === "application"
          ? "Is this hire a company driver or an owner-operator? This decides the pay and settlement rules. It is kept on the application until final approval."
          : "How this person works for the company."}
      </div>
      {notice && <div style={{ fontSize: 12, color: C.green, marginBottom: 8 }}>{notice}</div>}
      {error && <div style={{ fontSize: 12, color: C.red, marginBottom: 8 }}>{error}</div>}

      <div style={{ display: "flex", gap: 18, marginBottom: 12, flexWrap: "wrap" }}>
        {EMPLOYMENT_TYPES.map((t) => (
          <label key={t.value} style={{ fontSize: 13, color: C.text, display: "flex", gap: 6, alignItems: "center" }}>
            <input
              type="radio"
              name={`employment-${props.mode}-${applicationId || personId}`}
              checked={type === t.value}
              disabled={!typeEditable}
              onChange={() => {
                setType(t.value);
                if (t.value !== "owner_operator") setMode("");
                onTypeChange?.(t.value);
              }}
            />
            {t.label}
          </label>
        ))}
      </div>

      {isOO && (
        <div style={{ borderTop: `1px solid ${C.border}`, paddingTop: 12 }}>
          <div style={{ ...labelStyle, marginBottom: 6 }}>Owner-operator fuel</div>
          <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
            {FUEL_MODES.map((m) => (
              <label key={m.value} style={{ fontSize: 13, color: C.text, display: "flex", gap: 8, alignItems: "flex-start" }}>
                <input
                  type="radio"
                  name={`fuel-${props.mode}-${applicationId || personId}`}
                  checked={mode === m.value}
                  disabled={!fuelEditable}
                  onChange={() => setMode(m.value)}
                  style={{ marginTop: 3 }}
                />
                <span>
                  {m.label}
                  <span style={{ display: "block", fontSize: 11, color: C.muted }}>{m.help}</span>
                </span>
              </label>
            ))}
          </div>
          {mode === "FIXED_DISCOUNT" && (
            <div style={{ marginTop: 10 }}>
              <span style={{ fontSize: 12, color: C.muted, marginRight: 8 }}>Discount per litre/gallon</span>
              <input style={inputStyle} inputMode="decimal" value={fixed} disabled={!fuelEditable} onChange={(e) => setFixed(e.target.value)} />
            </div>
          )}
          {mode === "PERCENT_OF_PROVIDER_DISCOUNT" && (
            <div style={{ marginTop: 10 }}>
              <span style={{ fontSize: 12, color: C.muted, marginRight: 8 }}>Percent of provider discount</span>
              <input style={inputStyle} inputMode="decimal" value={percent} disabled={!fuelEditable} onChange={(e) => setPercent(e.target.value)} />
              <span style={{ fontSize: 12, color: C.muted, marginLeft: 6 }}>%</span>
            </div>
          )}
          {props.mode === "person" && (
            <div style={{ fontSize: 11, color: C.muted, marginTop: 8 }}>
              A change applies from now on; earlier fuel charges keep the option that was in force.
            </div>
          )}
        </div>
      )}

      {editable && (props.mode === "application" || isOO) && (
        <button
          type="button"
          onClick={() => void onSave()}
          disabled={saving}
          style={{ marginTop: 12, padding: "8px 16px", borderRadius: 8, border: "none", background: C.accent, color: "#fff", fontSize: 13, cursor: "pointer" }}
        >
          {saving ? "Saving…" : "Save"}
        </button>
      )}
    </div>
  );
}
