import { useCallback, useEffect, useState } from "react";
import { listPeopleHirePackets, type PeopleHirePacket } from "../api";

const DOC_LABELS: Record<string, string> = {
  dot_medical: "DOT Medical",
  mvr: "MVR",
  drug_test: "Drug & alcohol test",
  psp_report: "PSP report",
  ss_card: "SS card",
  employment_verification: "Employment verification",
  certificates: "Certificates & training",
  void_cheque: "Void cheque",
  CDL_FRONT: "License (front)",
  CDL_BACK: "License (back)",
};

const C = {
  border: "var(--trk-border)",
  text: "var(--trk-text)",
  muted: "var(--trk-text-muted)",
  card: "var(--trk-surface)",
};

export default function PeopleHireApplicationPanel({ personId }: { personId: number }) {
  const [open, setOpen] = useState(false);
  const [snapshot, setSnapshot] = useState<PeopleHirePacket | null>(null);
  const [missing, setMissing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    setMissing(false);
    try {
      const rows = await listPeopleHirePackets(personId);
      setSnapshot(rows[0] ?? null);
      if (!rows.length) setMissing(true);
    } catch (e) {
      const msg = e instanceof Error ? e.message : String(e);
      if (msg.includes("404") || msg.toLowerCase().includes("not found")) {
        setMissing(true);
        setSnapshot(null);
      } else {
        setError(msg);
      }
    }
  }, [personId]);

  useEffect(() => {
    if (open && !snapshot && !missing) {
      void load();
    }
  }, [open, snapshot, missing, load]);

  const intake = (snapshot?.packet?.intake ?? snapshot?.packet ?? {}) as Record<string, unknown>;
  const docs = (intake.documents ?? {}) as Record<string, { workflow_status?: string; original_filename?: string; storage_key?: string; file_id?: string }>;
  const files = (intake.files ?? {}) as Record<string, { original_filename?: string; storage_key?: string; file_id?: string }>;
  const taxLast4 = snapshot?.packet?.tax_id_last4 as string | undefined;

  return (
    <section className="rounded-2xl border p-5" style={{ borderColor: C.border, background: C.card }}>
      <div className="flex items-center justify-between gap-3">
        <h2 className="font-semibold" style={{ color: C.text }}>
          Hire application (archived)
        </h2>
        <button
          type="button"
          className="rounded-lg border px-3 py-1.5 text-xs font-semibold"
          style={{ borderColor: C.border, color: C.text }}
          onClick={() => setOpen((v) => !v)}
        >
          {open ? "Hide" : "View packet"}
        </button>
      </div>
      <p className="mt-2 text-xs" style={{ color: C.muted }}>
        Frozen at approval. HR manages live documents above; this packet is read-only evidence from hiring.
      </p>
      {open && (
        <div className="mt-4 space-y-3 text-sm" style={{ color: C.text }}>
          {error && <p className="text-rose-300">{error}</p>}
          {missing && <p style={{ color: C.muted }}>No approved hire application linked to this person.</p>}
          {snapshot && (
            <>
              <p className="text-xs" style={{ color: C.muted }}>
                Application #{snapshot.source_application_id} · Approved{" "}
                {snapshot.approved_at ? new Date(snapshot.approved_at).toLocaleString() : "—"}
                {taxLast4 ? ` · Tax ID ····${taxLast4}` : ""}
              </p>
              <ul className="space-y-2">
                {[...Object.entries(docs), ...Object.entries(files)].map(([key, slot]) => {
                  const fileId = slot?.storage_key || slot?.file_id;
                  const wf = slot?.workflow_status;
                  return (
                    <li key={key} className="flex flex-wrap items-center gap-2 rounded-lg border px-3 py-2" style={{ borderColor: C.border }}>
                      <span className="font-medium">{DOC_LABELS[key] ?? key}</span>
                      {wf && <span className="text-[10px] uppercase text-[var(--trk-text-muted)]">{wf}</span>}
                      {fileId ? (
                        <a
                          className="text-xs underline"
                          href={`/api/v1/people/${personId}/hire-packets/file?file_id=${encodeURIComponent(fileId)}`}
                          target="_blank"
                          rel="noopener noreferrer"
                        >
                          View file
                        </a>
                      ) : (
                        <span className="text-xs" style={{ color: C.muted }}>
                          No file
                        </span>
                      )}
                    </li>
                  );
                })}
              </ul>
            </>
          )}
        </div>
      )}
    </section>
  );
}
