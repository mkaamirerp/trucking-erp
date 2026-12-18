import { describe, expect, it } from "vitest";
import { expiryAlerts, expiryStatus } from "./fleetExpiry";

const NOW = new Date(2026, 11, 18, 15, 0); // 18 Dec 2026, afternoon

describe("expiryStatus (the one rule)", () => {
  it("past = red Expired", () => expect(expiryStatus("2026-12-17", NOW)).toMatchObject({ level: "red", chip: "Expired" }));
  it("today and the next 30 days = amber", () => {
    expect(expiryStatus("2026-12-18", NOW)).toMatchObject({ level: "amber", days: 0 });
    expect(expiryStatus("2026-12-19", NOW)).toMatchObject({ level: "amber", chip: "1 day" });
    expect(expiryStatus("2027-01-17", NOW)).toMatchObject({ level: "amber", days: 30 });
  });
  it("31 days or more = ok", () => expect(expiryStatus("2027-01-18", NOW).level).toBe("ok"));
  it("no or bad date = grey Not set", () => {
    for (const v of [null, undefined, "", "soon"]) expect(expiryStatus(v, NOW)).toMatchObject({ level: "grey", chip: "Not set" });
  });
});

describe("expiryAlerts (header)", () => {
  it("lists red first, then amber, then grey, and skips OK", () => {
    const out = expiryAlerts([
      { name: "IFTA decal", date: null }, { name: "Plate sticker", date: "2027-01-01" }, { name: "Emissions", date: "2027-12-01" },
      { name: "Insurance", date: "2026-11-30" }, { name: "IRP cab card", date: "2026-12-20" },
    ], NOW);
    expect(out.map((a) => [a.level, a.text])).toEqual([
      ["red", "Insurance expired"], ["amber", "Plate sticker expires in 14 days"], ["amber", "IRP cab card expires in 2 days"], ["grey", "IFTA decal not set"],
    ]);
  });
  it("is empty when everything is current", () => expect(expiryAlerts([{ name: "Insurance", date: "2030-01-01" }], NOW)).toEqual([]));
});
