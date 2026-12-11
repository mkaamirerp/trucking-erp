export type PostalRule = { label: string; regionLabel: string; placeholder: string; error: string; valid: (v: string) => boolean };

export const CA_POSTAL = /^[ABCEGHJ-NPRSTVXY]\d[ABCEGHJ-NPRSTV-Z]\d[ABCEGHJ-NPRSTV-Z]\d$/;
const US_ZIP = /^\d{5}(-\d{4})?$/;

// Mirrors app/services/text_normalize.postal_code (the server is the authority).
export function postalRule(country: string): PostalRule {
  if (country === "CA") {
    return {
      label: "Postal code",
      regionLabel: "Province",
      placeholder: "A1A 1A1",
      error: "Enter a valid postal code (A1A 1A1)",
      valid: (v) => CA_POSTAL.test(v.replace(/[\s-]+/g, "").toUpperCase()),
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
