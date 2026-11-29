import { describe, expect, it } from "vitest";
import {
  emptyLessor,
  fieldsToCheck,
  FIELD_CHECK_LABELS,
  lessorFromRecord,
  lessorPayload,
  LESSOR_FIELDS,
  showsLessorSection,
} from "./fleetForm";

describe("rental / lease section visibility", () => {
  it("shows for rental and leased only", () => {
    expect(showsLessorSection("rental")).toBe(true);
    expect(showsLessorSection("leased")).toBe(true);
    for (const t of ["company", "owner_operator", ""]) expect(showsLessorSection(t)).toBe(false);
  });
  it("has the five agreed fields", () => {
    expect(LESSOR_FIELDS.map((f) => f.label)).toEqual(["Company name", "Address", "Phone", "Email", "Fax"]);
  });
});

describe("lessor payload", () => {
  const v = { ...emptyLessor(), lessor_name: " Example Rentals ", lessor_phone: "555-0100" };
  it("add form omits blanks", () => {
    const p = lessorPayload(v, undefined);
    expect(p.lessor_name).toBe("Example Rentals");
    expect(p.lessor_phone).toBe("555-0100");
    expect(p.lessor_fax).toBeUndefined();
  });
  it("edit form sends null for a cleared field and keeps the others", () => {
    const p = lessorPayload(v, null);
    expect(p.lessor_fax).toBeNull();
    expect(p.lessor_name).toBe("Example Rentals");
  });
  it("is read back from a saved record, null as blank (values survive a hidden section)", () => {
    const got = lessorFromRecord({ lessor_name: "X Ltd", lessor_address: null, lessor_email: "a@example.test" });
    expect(got).toEqual({ ...emptyLessor(), lessor_name: "X Ltd", lessor_email: "a@example.test" });
  });
});

describe("please-check marks", () => {
  it("marks only fields this form actually filled from a medium read", () => {
    expect(fieldsToCheck(["plate_number", "color"], { plate_number: "ZZ999" })).toEqual(["plate_number"]);
    expect(fieldsToCheck(undefined, { a: "1" })).toEqual([]);
  });
  it("turns field names into labels for the notice", () => {
    expect(FIELD_CHECK_LABELS(["plate_number", "registered_owner_name"])).toEqual(["Plate number", "Registered owner"]);
  });
});
