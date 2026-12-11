import { describe, expect, it } from "vitest";
import { formatPhone } from "./formatPhone";

describe("formatPhone", () => {
  it("shows North American numbers as +1 647 241 9696", () => {
    for (const raw of ["+16472419696", "6472419696", "16472419696", "(647) 241-9696", "+1 647 241 9696"]) {
      expect(formatPhone(raw)).toBe("+1 647 241 9696");
    }
  });
  it("leaves anything else as stored", () => {
    for (const raw of ["+442071234567", "+4471234567", "647-241-9696 ext 4"]) expect(formatPhone(raw)).toBe(raw);
    expect(formatPhone(null)).toBe("");
  });
});
