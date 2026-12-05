import { describe, expect, it } from "vitest";
import type { FuelBvdRow } from "../../api";
import {
  abbreviateFuelQuantityUnit,
  formatFuelTxnQuantityWithUnit,
} from "./fuelTxnQuantityDisplay";

function row(partial: Partial<FuelBvdRow>): FuelBvdRow {
  return { id: 1, import_id: "x", row_type: "TRANSACTION", ...partial } as FuelBvdRow;
}

describe("fuelTxnQuantityDisplay", () => {
  it("abbreviates canonical units", () => {
    expect(abbreviateFuelQuantityUnit("litres")).toBe("L");
    expect(abbreviateFuelQuantityUnit("gallons")).toBe("gal");
  });

  it("formats quantity with explicit unit", () => {
    expect(
      formatFuelTxnQuantityWithUnit(
        row({ qty: "674.17", quantity_unit: "litres", cur: "CAD" }),
      ),
    ).toBe("674.17 L");
  });

  it("shows no unit when the API sends none", () => {
    expect(formatFuelTxnQuantityWithUnit(row({ qty: "719.50", cur: "CAD" }))).toBe("719.50");
  });
});
