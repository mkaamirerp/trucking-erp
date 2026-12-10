# Screens remember where you were; data is always fresh (owner, received 2026-12-10)

Saved verbatim.

Task: screens remember where you were while moving around the app; data is always fresh.
Owner rule 2026-12-09:
- VIEW (filter, search, open row, open driver card, tabs, scroll) is remembered only while moving
  between screens. A browser refresh or logout resets it. Zoom (A-/A+) is a personal setting and is kept.
- DATA is always reloaded from the server when a screen opens and on refresh. Never keep fetched data
  in the remembered view (e.g. change an RC rate 2100 -> 2000, come back: same load open, shows 2000).

1. New file apps/web/src/lib/screenState.ts (no new library):

```ts
import { useCallback, useState } from "react";

const store = new Map<string, unknown>();

/** View state that survives screen switches, not a browser refresh. Never put server data in here. */
export function useScreenState<T>(key: string, initial: T): [T, (v: T | ((p: T) => T)) => void] {
  const [value, setValue] = useState<T>(() => (store.has(key) ? (store.get(key) as T) : initial));
  const set = useCallback(
    (v: T | ((p: T) => T)) => {
      setValue((prev) => {
        const next = typeof v === "function" ? (v as (p: T) => T)(prev) : v;
        store.set(key, next);
        return next;
      });
    },
    [key],
  );
  return [value, set];
}

/** Personal setting kept across refreshes (zoom). */
export function useUserSetting<T>(key: string, initial: T): [T, (v: T) => void] {
  const [value, setValue] = useState<T>(() => {
    try { const raw = localStorage.getItem(`truckerp.${key}`); return raw ? (JSON.parse(raw) as T) : initial; }
    catch { return initial; }
  });
  const set = useCallback((v: T) => {
    setValue(v);
    try { localStorage.setItem(`truckerp.${key}`, JSON.stringify(v)); } catch { /* ignore */ }
  }, [key]);
  return [value, set];
}

/** Keeps a scroll container's position while moving between screens; restores once data is shown. */
export function useScrollMemory(key: string, ref: { current: HTMLElement | null }, ready: boolean): void {
  // save on scroll into store under `${key}.scroll`; when ready becomes true, restore once.
}

export function clearScreenState(): void { store.clear(); }
```

   Finish useScrollMemory as described. Call clearScreenState() in the logout handler.

2. apps/web/src/pages/DispatchPage.tsx (~line 327-330), replace:
     const [filter, setFilter] = useState<FilterKey>("all");
     const [openId, setOpenId] = useState<number | null>(null);
     const [q, setQ] = useState("");
     const [zoom, setZoom] = useState(1);
   with:
     const [filter, setFilter] = useScreenState<FilterKey>("dispatch.filter", "all");
     const [openId, setOpenId] = useScreenState<number | null>("dispatch.openId", null);
   const [q, setQ] = useScreenState("dispatch.q", "");
     const [zoom, setZoom] = useUserSetting("dispatch.zoom", 1);
   DriverCard (~line 270): replace useState(false) with
     useScreenState(`dispatch.driverOpen.${<the driver's person id>}`, false)
   Add useScrollMemory to the loads list and the drivers list.
   Keep the existing fetchLoads-on-open and home.refetch() as they are (that is what keeps data fresh).

3. Apply the same to the other main screens: Loads, People, Fleet, Fuel, Tolls, Pay runs.
   Convert only VIEW state (filters, search, open row, active tab, page number, scroll).
   Do not change how they load data. List each screen and the state you converted in the report.

4. Write the rule (the two owner lines above) into the existing frontend/architecture doc agents read.
   No new .md file.

5. Check on Demo in the browser, real flow:
   a. Dispatch: Unassigned filter, search text, one load open, one driver card open, scrolled down
      -> open that load's page, change the rate (e.g. 2100 -> 2000), save -> back to Dispatch:
      same filter, search, open load, driver card and scroll; the load shows 2000.
   b. Same, but go to People and back: view unchanged.
   c. Browser refresh on Dispatch: view back to default (All, nothing open); zoom kept.
   d. Logout and login: view default.
   e. One other screen (Loads or People): filter + open row survive a trip to another screen and back.
   Put the old rate back after the test.

You are authorized to run git commit and git push. Push to main and end with one short report:
commit hash, screens converted, results a-e (works / broken).
