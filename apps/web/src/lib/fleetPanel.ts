/** Behaviour rules for the Add Truck / Add Trailer panel (kept here so they can be tested without a browser). */

export const DISCARD_MESSAGE = "Discard what you've typed? Your changes will be lost.";

/** A click outside the panel never closes it. */
export function backdropClosesPanel(): boolean {
  return false;
}

/** Closing asks first when something was typed or filled in. `confirmFn` is window.confirm in the app. */
export function mayClose(dirty: boolean, confirmFn: (message: string) => boolean): boolean {
  return !dirty || confirmFn(DISCARD_MESSAGE);
}

/** Accordion 1 (the mandatory fields) starts open; optional sections start closed. */
export function initialOpenSections(sectionIds: string[]): Record<string, boolean> {
  return Object.fromEntries(sectionIds.map((id, i) => [id, i === 0]));
}

/** After a registration fill, open every section that received a value so nothing filled stays hidden. */
export function openFilledSections(
  open: Record<string, boolean>,
  filledFields: string[],
  sectionOf: Record<string, string>,
): Record<string, boolean> {
  const next = { ...open };
  for (const f of filledFields) if (sectionOf[f]) next[sectionOf[f]] = true;
  return next;
}
