/** Trip focus helpers for Dispatch v31 shell (query param + validation). */
export function parseDispatchV31FocusTripId(search: string): number | null {
  const qIndex = search.indexOf("?");
  const qs = qIndex >= 0 ? search.slice(qIndex + 1) : search.startsWith("?") ? search.slice(1) : search;
  const raw = new URLSearchParams(qs).get("trip_id");
  if (raw == null || raw.trim() === "") return null;
  const n = Number(raw);
  if (!Number.isFinite(n) || n < 1) return null;
  return n;
}

export function mergeDispatchV31Search(currentSearch: string, tripId: number | null): string {
  const params = new URLSearchParams(currentSearch.startsWith("?") ? currentSearch.slice(1) : currentSearch);
  if (!params.has("dispatch_v31")) params.set("dispatch_v31", "1");
  if (tripId == null) params.delete("trip_id");
  else params.set("trip_id", String(tripId));
  const q = params.toString();
  return q ? `?${q}` : "";
}
