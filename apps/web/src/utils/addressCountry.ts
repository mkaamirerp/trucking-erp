export type PostalRule = { label: string; regionLabel: string; placeholder: string; error: string; valid: (v: string) => boolean };

const CA_POSTAL = /^[ABCEGHJ-NPRSTVXY]\d[A-Z] ?\d[A-Z]\d$/;
const US_ZIP = /^\d{5}(-\d{4})?$/;

// Mirrors app/services/owner_profile_sync.normalize_postal_for_country (the server is the authority).
export function postalRule(country: string): PostalRule {
  if (country === "CA") {
    return {
      label: "Postal code",
      regionLabel: "Province",
      placeholder: "A1A 1A1",
      error: "Postal code must look like A1A 1A1.",
      valid: (v) => CA_POSTAL.test(v.replace(/\s+/g, "").toUpperCase().replace(/^(.{3})(.{3})$/, "$1 $2")),
    };
  }
  if (country === "US") {
    return {
      label: "ZIP code",
      regionLabel: "State",
      placeholder: "12345",
      error: "ZIP code must be 12345 or 12345-6789.",
      valid: (v) => US_ZIP.test(v.trim()),
    };
  }
  return { label: "Postal / ZIP code", regionLabel: "Province / State", placeholder: "", error: "", valid: () => true };
}

let geoPromise: Promise<string | null> | null = null;

export function detectCountryByIp(): Promise<string | null> {
  if (!geoPromise) {
    geoPromise = fetch("https://ipapi.co/json/")
      .then((res) => res.json())
      .then((data) => String(data?.country_code || "").toUpperCase() || null)
      .catch(() => null);
  }
  return geoPromise;
}

export function readSaved(key: string): string {
  try {
    return window.localStorage.getItem(key) || "";
  } catch {
    return "";
  }
}

export function writeSaved(key: string, value: string) {
  try {
    window.localStorage.setItem(key, value);
  } catch {
    /* storage unavailable: the choice just won't survive a reload */
  }
}
