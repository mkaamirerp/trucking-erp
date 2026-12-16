/** The server's plain message from a failed request, or the fallback. */
export function errorText(err: unknown, fallback: string): string {
  try {
    const d = JSON.parse(err instanceof Error ? err.message : "").detail;
    if (typeof d === "string") return d;
    if (typeof d?.detail === "string") return d.detail;
  } catch {
    /* not JSON */
  }
  return fallback;
}
