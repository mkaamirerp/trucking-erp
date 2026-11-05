import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const dir = dirname(fileURLToPath(import.meta.url));

describe("dispatch v31 stylesheet wiring", () => {
  it("TripContainerV31Shell imports dispatch-v31.css so Vite includes layout rules in production CSS", () => {
    const shell = readFileSync(join(dir, "TripContainerV31Shell.tsx"), "utf8");
    expect(shell).toMatch(/import\s+["']\.\/dispatch-v31\.css["']/);
  });

  it("dispatch-v31.css defines the grid layout selector", () => {
    const css = readFileSync(join(dir, "dispatch-v31.css"), "utf8");
    expect(css).toContain(".dispatch-v31__layout");
  });
});
