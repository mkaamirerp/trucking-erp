function queryStringFromSearch(search: string): string {
  const qIndex = search.indexOf("?");
  if (qIndex >= 0) {
    return search.slice(qIndex + 1);
  }
  return search.startsWith("?") ? search.slice(1) : search;
}

/** Opt-in v31 Trip Container shell. Default off — classic layout remains authoritative. */
export function isDispatchV31Enabled(search: string = ""): boolean {
  if (typeof window !== "undefined" && !search) {
    search = window.location.search;
  }
  return new URLSearchParams(queryStringFromSearch(search)).get("dispatch_v31") === "1";
}
