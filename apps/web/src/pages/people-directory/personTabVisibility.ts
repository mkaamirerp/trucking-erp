import type { PersonTabId } from "./constants";

export function showPersonDirectoryTab(active: string | undefined, keys: PersonTabId[]): boolean {
  if (!active || active === "classic") return true;
  return keys.includes(active as PersonTabId);
}
