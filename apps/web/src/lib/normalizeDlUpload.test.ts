import { afterEach, describe, expect, it, vi } from "vitest";
import { normalizeDlUpload } from "./normalizeDlUpload";

describe("normalizeDlUpload when the browser cannot open the image", () => {
  afterEach(() => vi.unstubAllGlobals());
  const cannotDecode = () => vi.stubGlobal("createImageBitmap", () => Promise.reject(new Error("cannot decode")));

  it("sends a HEIC photo as it is, for the server to convert", async () => {
    cannotDecode();
    const heic = new File(["x"], "IMG_0001.HEIC", { type: "image/heic" });
    await expect(normalizeDlUpload(heic)).resolves.toBe(heic);
  });

  it("still reports a broken JPEG", async () => {
    cannotDecode();
    await expect(normalizeDlUpload(new File(["x"], "a.jpg", { type: "image/jpeg" }))).rejects.toThrow("cannot decode");
  });
});
