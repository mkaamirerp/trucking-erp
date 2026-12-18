/** Shared helpers for the Fleet Add/Edit forms (trucks and trailers). */

export const OWNERSHIP_OPTIONS = [
  { value: "company", label: "Company" },
  { value: "owner_operator", label: "Owner Operator" },
  { value: "rental", label: "Rental" },
  { value: "leased", label: "Leased" },
] as const;

export type FieldErrors = Record<string, string>;

const VIN_VALUES: Record<string, number> = {};
"0123456789".split("").forEach((c) => (VIN_VALUES[c] = Number(c)));
const LETTER_VALUES: Record<string, number> = {
  A: 1, B: 2, C: 3, D: 4, E: 5, F: 6, G: 7, H: 8,
  J: 1, K: 2, L: 3, M: 4, N: 5, P: 7, R: 9,
  S: 2, T: 3, U: 4, V: 5, W: 6, X: 7, Y: 8, Z: 9,
};
const VIN_WEIGHTS = [8, 7, 6, 5, 4, 3, 2, 10, 0, 9, 8, 7, 6, 5, 4, 3, 2];

/** True when the 9th character matches the VIN check digit (17-char VINs without I/O/Q only). */
export function vinCheckDigitOk(vin: string): boolean {
  const v = vin.toUpperCase();
  if (!/^[A-HJ-NPR-Z0-9]{17}$/.test(v)) return false;
  let sum = 0;
  for (let i = 0; i < 17; i++) {
    const ch = v[i];
    const val = ch in VIN_VALUES ? VIN_VALUES[ch] : LETTER_VALUES[ch];
    sum += val * VIN_WEIGHTS[i];
  }
  const rem = sum % 11;
  return v[8] === (rem === 10 ? "X" : String(rem));
}

/** Warning text (never a block) for a VIN that looks wrong; null when fine or empty. */
export function vinWarning(raw: string): string | null {
  const vin = raw.trim().toUpperCase();
  if (!vin) return null;
  const warnings: string[] = [];
  if (vin.length !== 17) warnings.push(`A VIN has 17 characters (this has ${vin.length}).`);
  if (/[IOQ]/.test(vin)) warnings.push("A VIN never contains the letters I, O or Q.");
  if (vin.length === 17 && !/[IOQ]/.test(vin) && !vinCheckDigitOk(vin)) {
    warnings.push("The check digit (9th character) does not match; please re-check the VIN.");
  }
  return warnings.length ? warnings.join(" ") : null;
}

function cleanMsg(msg: string): string {
  const m = msg.replace(/^Value error,\s*/i, "");
  if (/^field required$/i.test(m)) return "This field is required";
  if (/cannot be blank/i.test(m)) return "This field cannot be left blank";
  if (/ is required$/i.test(m)) return "This field is required";
  return m;
}

/**
 * Turn an API error (FastAPI 422 JSON or a plain message) into per-field messages
 * plus one general message for anything that is not tied to a field.
 */
export function parseApiFieldErrors(err: unknown, fallback: string): { fields: FieldErrors; general: string | null } {
  const raw = err instanceof Error ? err.message : "";
  const fields: FieldErrors = {};
  let general: string | null = null;
  try {
    const body = JSON.parse(raw) as { detail?: unknown };
    const d = body.detail;
    if (Array.isArray(d)) {
      for (const item of d as Array<{ loc?: unknown[]; msg?: string }>) {
        const loc = Array.isArray(item.loc) ? item.loc : [];
        const field = loc.length > 1 ? String(loc[loc.length - 1]) : "";
        const msg = cleanMsg(String(item.msg ?? "Invalid value"));
        if (field) fields[field] = msg;
        else general = msg;
      }
      return { fields, general };
    }
    if (typeof d === "string") return { fields, general: d };
  } catch {
    /* not JSON */
  }
  return { fields, general: raw && raw.length < 300 ? raw : fallback };
}

/** Which mandatory fields are blank. `labels` maps API field name -> blank test value. */
export function missingMandatory(values: Record<string, string>): FieldErrors {
  const out: FieldErrors = {};
  for (const [k, v] of Object.entries(values)) {
    if (!String(v ?? "").trim()) out[k] = "This field is required";
  }
  return out;
}

/** Odometer rule shared by the truck forms. */
export const ODOMETER_LAST_UPDATED_MSG = "Enter the current odometer, or clear the last-updated time";

/** Edit: a mandatory field may not be blanked, but a legacy row that was already blank may stay blank. */
export function missingMandatoryOnEdit(current: Record<string, string>, original: Record<string, unknown>): FieldErrors {
  const out: FieldErrors = {};
  for (const [k, v] of Object.entries(current)) {
    const was = original[k];
    const hadValue = was != null && String(was).trim() !== "";
    if (hadValue && !String(v ?? "").trim()) out[k] = "This field cannot be left blank";
  }
  return out;
}

export const VIN_FIELD_LABELS: Record<string, string> = {
  year: "Year",
  make: "Make",
  model: "Model",
  engine_make: "Engine make",
  engine_model: "Engine model",
  horsepower: "Horsepower",
  fuel_type: "Fuel type",
  color: "Colour",
  num_axles: "Axles",
  vin: "VIN",
  plate_number: "Plate number",
  plate_region: "Plate region",
  registered_owner_name: "Registered owner",
  plate_owner_name: "Plate owner",
};
export const TRUCK_VIN_FIELDS = ["year", "make", "model", "engine_make", "engine_model", "horsepower", "fuel_type"];
export const TRAILER_VIN_FIELDS = ["year", "make", "model"];

/** VIN lookup fill rule: only fields in `allowed` that are still blank get a suggestion; typed values are never touched. */
export function fillOnlyEmpty(
  current: Record<string, string>,
  suggestions: Record<string, string | number | null | undefined>,
  allowed: string[],
): { patch: Record<string, string>; filled: string[] } {
  const patch: Record<string, string> = {};
  const filled: string[] = [];
  for (const k of allowed) {
    const sug = suggestions[k];
    if (sug == null || String(sug).trim() === "") continue;
    if (String(current[k] ?? "").trim() !== "") continue;
    patch[k] = String(sug);
    filled.push(VIN_FIELD_LABELS[k] ?? k);
  }
  return { patch, filled };
}

export const REGISTRATION_NOTICE = (what: "truck" | "trailer") =>
  `We've filled in everything we could read. Please check each field against your registration before you save. You know this ${what} best, and anything we couldn't read is left blank for you.`;

export type RegistrationWarning = { field: string; message: string };

/** Group registration warnings by the form field they belong to. */
export function warningsByField(warnings: RegistrationWarning[]): Record<string, string> {
  const out: Record<string, string> = {};
  for (const w of warnings) out[w.field] = out[w.field] ? `${out[w.field]} ${w.message}` : w.message;
  return out;
}

/** Join the VIN-format warning and any registration warning for one field. */
export function joinWarnings(...parts: Array<string | null | undefined>): string | null {
  const text = parts.filter((p): p is string => !!p && p.trim() !== "").join(" ");
  return text || null;
}

/** Fleet page search: pause after typing before the list is asked for (ms). */
export const FLEET_SEARCH_DELAY_MS = 300;

/** Rental / lease company details: shown only for these ownership types; saved values stay when it changes. */
export function showsLessorSection(ownershipType: string): boolean {
  return ownershipType === "rental" || ownershipType === "leased";
}
export const LESSOR_SECTION_TITLE = "Rental / lease company";

export type LessorValues = {
  lessor_name: string;
  lessor_address: string;
  lessor_phone: string;
  lessor_email: string;
  lessor_fax: string;
};
export const LESSOR_FIELDS: { key: keyof LessorValues; label: string; maxLength: number }[] = [
  { key: "lessor_name", label: "Company name", maxLength: 255 },
  { key: "lessor_address", label: "Address", maxLength: 500 },
  { key: "lessor_phone", label: "Phone", maxLength: 50 },
  { key: "lessor_email", label: "Email", maxLength: 255 },
  { key: "lessor_fax", label: "Fax", maxLength: 50 },
];
export const emptyLessor = (): LessorValues => ({ lessor_name: "", lessor_address: "", lessor_phone: "", lessor_email: "", lessor_fax: "" });
export function lessorFromRecord(rec: Record<string, unknown>): LessorValues {
  const out = emptyLessor();
  for (const f of LESSOR_FIELDS) out[f.key] = String(rec[f.key] ?? "");
  return out;
}
/** Payload fields: add form omits blanks; edit form sends null for a blank so a cleared field is cleared. */
export function lessorPayload(v: LessorValues, blank: undefined | null): Record<keyof LessorValues, string | null | undefined> {
  const out = {} as Record<keyof LessorValues, string | null | undefined>;
  for (const f of LESSOR_FIELDS) out[f.key] = v[f.key].trim() || blank;
  return out;
}

/** Form fields the registration reader filled from a medium-confidence read (only ones this form actually filled). */
export function fieldsToCheck(checkFields: string[] | undefined, filledPatch: Record<string, string>): string[] {
  return (checkFields ?? []).filter((f) => f in filledPatch);
}
export const FIELD_CHECK_LABELS = (fields: string[]): string[] => fields.map((f) => VIN_FIELD_LABELS[f] ?? f);

/** Fleet status (trucks and trailers): same four. Owner 2026-12-16: out_of_service is shown as "Inactive". Separate from billing. */
export const FLEET_STATUS_OPTIONS = [
  { value: "active", label: "Active" },
  { value: "out_of_service", label: "Inactive" },
  { value: "in_shop", label: "In Shop" },
  { value: "retired", label: "Retired" },
  { value: "sold", label: "Sold" },
] as const;
export function statusLabel(status: string | null | undefined): string {
  const value = status || "active";
  return FLEET_STATUS_OPTIONS.find((o) => o.value === value)?.label ?? value;
}

/** Trailer axle configuration: saved in num_axles (1, 2, 3). */
export const AXLE_CONFIG_OPTIONS = [
  { value: "1", label: "Single (1)" },
  { value: "2", label: "Tandem (2)" },
  { value: "3", label: "Tridem (3)" },
] as const;

/** Trailer size presets in feet: saved in length_ft. Anything else is "Other". */
export const TRAILER_SIZE_PRESETS = ["53", "48", "45", "40", "28"] as const;
export const isPresetSize = (feet: string): boolean => (TRAILER_SIZE_PRESETS as readonly string[]).includes(feet.trim());

// ---- shared by the Fleet list, the add forms and the unit pages (moved from FleetPage 2026-12-18) ----
export const FUEL_OPTIONS = [
  { value: "diesel", label: "Diesel" },
  { value: "gas", label: "Gas" },
  { value: "cng", label: "CNG" },
  { value: "electric", label: "Electric" },
] as const;

export const TRANSMISSION_OPTIONS = [
  { value: "manual", label: "Manual" },
  { value: "automatic", label: "Automatic" },
  { value: "automated_manual", label: "Automated Manual" },
] as const;
export const TRAILER_TYPES = ["dry_van", "reefer", "flatbed", "step_deck", "lowboy", "tanker", "dump", "chassis", "other"] as const;
export const TRAILER_TYPE_OPTIONS = TRAILER_TYPES.map((t) => ({ value: t, label: t.replace(/_/g, " ") }));
export const DOOR_OPTIONS = [
  { value: "swing", label: "Swing" },
  { value: "roll", label: "Roll" },
  { value: "curtain", label: "Curtain" },
] as const;
export function toDateInputValue(d: string | null | undefined): string {
  if (!d) return "";
  try {
    return new Date(d).toISOString().slice(0, 10);
  } catch {
    return "";
  }
}

export function toDateTimeLocalValue(d: string | null | undefined): string {
  if (!d) return "";
  try {
    const date = new Date(d);
    const pad = (n: number) => String(n).padStart(2, "0");
    return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
  } catch {
    return "";
  }
}


/** Starting Permits & Compliance types (the server has the same list and is the source for saved units). Trailers: only what an unpowered unit needs. */
export const STARTING_PERMIT_TYPES = {
  trucks: ["Plate sticker", "Annual safety (CVIP)", "Emissions", "NY HUT decal", "IFTA decal", "IRP cab card"],
  trailers: ["Plate sticker", "Annual safety (CVIP)"],
} as const;
