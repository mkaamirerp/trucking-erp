import { describe, expect, it } from "vitest";
import { hydrateOnboardingFormFromIntake, mergeIntakeForSave } from "./hydrateOnboardingFormFromIntake";

const empty = { address_country: "US", address_region: "", license_region: "", license_issuing_country: "" };

describe("licence issuing country is independent of the address country", () => {
  it("fills licence and address countries separately from PDF417 (Ontario licence, New York address)", () => {
    const intake = {
      license_region: "ON", license_state: "ON", license_issuing_country: "CA",
      address_region: "NY", address_country: "US", zip_code: "100110000",
    };
    const out = hydrateOnboardingFormFromIntake({ ...empty }, intake, "initial");
    expect(out.license_region).toBe("ON");
    expect(out.license_issuing_country).toBe("CA");
    expect(out.address_region).toBe("NY");
    expect(out.address_country).toBe("US");
  });

  it("after a licence upload the PDF417 issuing country fills an empty licence country only", () => {
    const fresh = hydrateOnboardingFormFromIntake({ ...empty }, { license_issuing_country: "CA" }, "after_dl_upload");
    expect(fresh.license_issuing_country).toBe("CA");
    const typed = hydrateOnboardingFormFromIntake(
      { ...empty, license_issuing_country: "US" }, { license_issuing_country: "CA" }, "after_dl_upload");
    expect(typed.license_issuing_country).toBe("US");
  });

  it("saves the licence issuing country in the existing intake key without touching the address country", () => {
    const merged = mergeIntakeForSave(
      { address_country: "US" },
      { ...empty, license_region: "QC", license_issuing_country: "CA" },
      {},
    );
    expect(merged.license_issuing_country).toBe("CA");
    expect(merged.license_state).toBe("QC");
    expect(merged.address_country).toBe("US");
  });
});
