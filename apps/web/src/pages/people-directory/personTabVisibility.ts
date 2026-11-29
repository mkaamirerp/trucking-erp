import type { PersonTabId } from "./constants";

/** Directory blade: one tab visible at a time (classic / legacy shows all). */
export function showPersonDirectoryTab(
  active: string | undefined,
  keys: PersonTabId[],
  embedInDirectory?: boolean,
): boolean {
  if (!embedInDirectory) return true;
  if (!active || active === "classic") return true;
  return keys.includes(active as PersonTabId);
}
