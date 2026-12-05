import { describe, expect, it } from "vitest";
import { personTypeLabel } from "./peopleDirectoryUtils";

describe("personTypeLabel", () => {
  it("names the three stored kinds and leaves an unrecorded one blank", () => {
    expect(["employee", "driver_inc", "owner_operator", null].map(personTypeLabel)).toEqual([
      "Company",
      "Driver Inc.",
      "Owner-operator",
      "—",
    ]);
  });
});
