import { useRef, useState, type ReactNode } from "react";
import { findFleetDuplicates, type FleetDuplicate, type RegistrationKind } from "../../api";
import { statusLabel } from "../../lib/fleetForm";

/** "This unit may already exist" (owner 2026-12-16). Same VIN or same plate; make is shown to cross-check. A failed check never
 * blocks the form: the server still refuses a repeated VIN when saving. */
export function useDuplicateCheck(kind: RegistrationKind, onCancel: () => void): {
  check: (q: { vin: string; plate: string; make: string }) => Promise<boolean>;
  dialog: ReactNode;
} {
  const [state, setState] = useState<{ found: FleetDuplicate[]; make: string; done: (go: boolean) => void } | null>(null);
  const accepted = useRef(new Set<string>());

  const check = async ({ vin, plate, make }: { vin: string; plate: string; make: string }) => {
    const v = vin.trim().toUpperCase();
    const p = plate.trim().toUpperCase();
    if (v.length < 6 && p.length < 2) return true;
    let found: FleetDuplicate[];
    try {
      found = await findFleetDuplicates(kind, { vin: v, plate: p });
    } catch {
      return true;
    }
    if (!Array.isArray(found)) return true;
    const key = (d: FleetDuplicate) => `${d.id}:${d.vin_match}:${d.plate_match}`;
    const fresh = found.filter((d) => !accepted.current.has(key(d)));
    if (!fresh.length) return true;
    return new Promise<boolean>((resolve) =>
      setState({
        found: fresh,
        make: make.trim(),
        done: (go) => {
          setState(null);
          if (go) fresh.forEach((d) => accepted.current.add(key(d)));
          else onCancel();
          resolve(go);
        },
      }),
    );
  };

  const what = kind === "trucks" ? "truck" : "trailer";
  const dialog = state && (
    <div className="fixed inset-0 z-[70] flex items-center justify-center bg-black/60 px-4" role="alertdialog" aria-modal="true" aria-label={`This ${what} may already exist`}>
      <div className="w-full max-w-md rounded border border-amber-500/50 bg-[var(--trk-bg)] p-5 text-sm text-[var(--trk-text)] shadow-xl">
        <h3 className="text-lg font-semibold text-amber-400">This {what} may already exist</h3>
        {state.found.map((d) => (
          <dl key={d.id} className="mt-3 grid grid-cols-[9rem_1fr] gap-y-1 rounded border border-[var(--trk-border)] p-3">
            <dt className="text-[var(--trk-text-muted)]">Plate</dt>
            <dd className="text-base font-bold">{[d.plate_number, d.plate_region].filter(Boolean).join(" · ") || "—"}{d.plate_match ? <span className="ml-2 text-xs text-amber-400">same plate</span> : null}</dd>
            <dt className="text-[var(--trk-text-muted)]">Unit number</dt><dd>{d.unit_number} ({statusLabel(d.status)})</dd>
            <dt className="text-[var(--trk-text-muted)]">Registered to</dt><dd>{d.registered_owner_name || d.plate_owner_name || "—"}</dd>
            <dt className="text-[var(--trk-text-muted)]">Vehicle</dt>
            <dd>{[d.year, d.make, d.model].filter(Boolean).join(" ") || "—"}
              {state.make && d.make ? <span className="ml-2 text-xs text-[var(--trk-text-muted)]">{state.make.toLowerCase() === d.make.toLowerCase() ? "same make" : `you entered ${state.make}`}</span> : null}</dd>
            <dt className="text-[var(--trk-text-muted)]">VIN</dt><dd>{d.vin || "—"}{d.vin_match ? <span className="ml-2 text-xs text-amber-400">same VIN</span> : null}</dd>
          </dl>
        ))}
        <p className="mt-3">
          {state.found.some((d) => d.vin_match) ? "The same VIN cannot be saved twice. Continue only if you are going to correct it. " : ""}
          Do you still want to continue?
        </p>
        <div className="mt-4 flex gap-3">
          <button type="button" onClick={() => state.done(false)} className="rounded bg-[var(--trk-heading)] px-4 py-2 font-medium text-[var(--trk-bg)]">Cancel</button>
          <button type="button" onClick={() => state.done(true)} className="rounded border border-[var(--trk-border-strong)] px-4 py-2">Continue</button>
        </div>
      </div>
    </div>
  );
  return { check, dialog };
}
