import { describe, expect, it } from "vitest";
import {
  ODOMETER_LAST_UPDATED_MSG,
  OWNERSHIP_OPTIONS,
  TRAILER_VIN_FIELDS,
  TRUCK_VIN_FIELDS,
  fillOnlyEmpty,
  missingMandatory,
  missingMandatoryOnEdit,
  parseApiFieldErrors,
  vinWarning,
} from "./fleetForm";

describe("vinWarning", () => {
  it("is quiet for empty and for a valid VIN", () => {
    expect(vinWarning("")).toBeNull();
    expect(vinWarning("1XKYD49X9FJ973044")).toBeNull();
    expect(vinWarning("1HGBH41JXMN109186")).toBeNull();
  });
  it("warns on length, I/O/Q and a bad check digit", () => {
    expect(vinWarning("ABC123")).toMatch(/17 characters \(this has 6\)/);
    expect(vinWarning("1XKYD49X9FJ97304O")).toMatch(/I, O or Q/);
    expect(vinWarning("1XKYD49X0FJ973044")).toMatch(/check digit/);
  });
});

describe("parseApiFieldErrors", () => {
  it("maps FastAPI 422 items to fields", () => {
    const err = new Error(
      JSON.stringify({
        detail: [
          { loc: ["body", "odometer_last_updated"], msg: `Value error, ${ODOMETER_LAST_UPDATED_MSG}` },
          { loc: ["body", "plate_number"], msg: "Field required" },
        ],
      }),
    );
    const r = parseApiFieldErrors(err, "x");
    expect(r.fields.odometer_last_updated).toBe(ODOMETER_LAST_UPDATED_MSG);
    expect(r.fields.plate_number).toBe("This field is required");
    expect(r.general).toBeNull();
  });
  it("keeps string detail as the general message", () => {
    expect(parseApiFieldErrors(new Error('{"detail":"Unit number or VIN already exists"}'), "x").general).toBe(
      "Unit number or VIN already exists",
    );
  });
});

describe("mandatory helpers", () => {
  it("flags blanks on create", () => {
    expect(Object.keys(missingMandatory({ vin: " ", make: "Kenworth" }))).toEqual(["vin"]);
  });
  it("on edit only flags fields that had a value", () => {
    const r = missingMandatoryOnEdit({ vin: "", plate_number: "" }, { vin: "ABC", plate_number: null });
    expect(Object.keys(r)).toEqual(["vin"]);
  });
  it("offers rental", () => {
    expect(OWNERSHIP_OPTIONS.map((o) => o.value)).toEqual(["company", "owner_operator", "rental", "leased"]);
  });
});

describe("fillOnlyEmpty (VIN lookup)", () => {
  const sug = { year: 2015, make: "Kenworth", model: "T680", engine_make: "Paccar", engine_model: "MX-13", horsepower: 455, fuel_type: "diesel" };
  it("fills blank fields and reports their labels", () => {
    const r = fillOnlyEmpty({ year: "", make: "", model: "" }, sug, TRUCK_VIN_FIELDS);
    expect(r.patch).toMatchObject({ year: "2015", make: "Kenworth", model: "T680", horsepower: "455", fuel_type: "diesel" });
    expect(r.filled).toContain("Engine make");
  });
  it("never overwrites what the user typed", () => {
    const r = fillOnlyEmpty({ year: "2020", make: "Peterbilt", model: "  ", horsepower: "400" }, sug, TRUCK_VIN_FIELDS);
    expect(r.patch.year).toBeUndefined();
    expect(r.patch.make).toBeUndefined();
    expect(r.patch.horsepower).toBeUndefined();
    expect(r.patch.model).toBe("T680");
    expect(r.filled).not.toContain("Make");
  });
  it("skips blank suggestions and fields outside the allowed list (trailer: year/make/model only)", () => {
    const r = fillOnlyEmpty({}, { ...sug, model: null }, TRAILER_VIN_FIELDS);
    expect(Object.keys(r.patch).sort()).toEqual(["make", "year"]);
  });
});

describe("registration fill (fill-only-empty, warnings)", () => {
  const sug = { vin: "1M8GDM9AXKP042788", year: "2019", make: "Kenworth", model: "T680", color: "Red", plate_number: "AB12345", plate_region: "ON", registered_owner_name: "EXAMPLE ONE INC." };
  const allowed = Object.keys(sug);
  it("fills only blank fields from the registration and never overwrites typed values", async () => {
    const { fillOnlyEmpty } = await import("./fleetForm");
    const r = fillOnlyEmpty({ vin: "", year: "2021", make: "Peterbilt", model: "  ", color: "", plate_number: "", plate_region: "", registered_owner_name: "" }, sug, allowed);
    expect(r.patch.year).toBeUndefined();
    expect(r.patch.make).toBeUndefined();
    expect(r.patch.vin).toBe("1M8GDM9AXKP042788");
    expect(r.patch.model).toBe("T680");
    expect(r.filled).toEqual(expect.arrayContaining(["VIN", "Colour", "Plate number", "Plate region", "Registered owner"]));
    expect(r.filled).not.toContain("Make");
  });
  it("fills nothing when every field already has a value", async () => {
    const { fillOnlyEmpty } = await import("./fleetForm");
    const cur = Object.fromEntries(allowed.map((k) => [k, "typed"]));
    expect(fillOnlyEmpty(cur, sug, allowed).patch).toEqual({});
  });
  it("groups warnings per field and joins them with the VIN format warning", async () => {
    const { warningsByField, joinWarnings } = await import("./fleetForm");
    const w = warningsByField([
      { field: "year", message: "A." },
      { field: "year", message: "B." },
      { field: "vin", message: "C." },
    ]);
    expect(w).toEqual({ year: "A. B.", vin: "C." });
    expect(joinWarnings("D.", w.vin)).toBe("D. C.");
    expect(joinWarnings(null, undefined, "")).toBeNull();
  });
  it("shows the friendly check-everything notice with the right noun", async () => {
    const { REGISTRATION_NOTICE } = await import("./fleetForm");
    expect(REGISTRATION_NOTICE("truck")).toBe(
      "We've filled in everything we could read. Please check each field against your registration before you save. You know this truck best, and anything we couldn't read is left blank for you.",
    );
    expect(REGISTRATION_NOTICE("trailer")).toMatch(/You know this trailer best/);
  });
});
