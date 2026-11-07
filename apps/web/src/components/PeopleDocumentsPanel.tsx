import { useCallback, useEffect, useState } from "react";
import {
  acceptPeopleDocument,
  createPeopleDocument,
  listPeopleDocumentFiles,
  listPeopleDocuments,
  requestPeopleDocuments,
  uploadPeopleDocumentFile,
  type PeopleDocumentOut,
} from "../api";

const DOC_META: Record<string, { label: string; icon: string; required?: boolean }> = {
  dot_medical: { label: "DOT Medical Certificate", icon: "🏥", required: true },
  mvr: { label: "MVR", icon: "📋", required: true },
  drug_test: { label: "Drug & alcohol test", icon: "🧪", required: true },
  psp_report: { label: "PSP report", icon: "📄", required: true },
  ss_card: { label: "SS card", icon: "🪪", required: true },
  employment_verification: { label: "Employment verification", icon: "✉️" },
  certificates: { label: "Certificates & training", icon: "🎓" },
  void_cheque: { label: "Void cheque", icon: "💳" },
};

const C = {
  border: "var(--trk-border)",
  text: "var(--trk-text)",
  muted: "var(--trk-text-muted)",
  card: "var(--trk-surface)",
  accent: "var(--trk-heading)",
};

function statusTag(doc: PeopleDocumentOut | undefined) {
  if (!doc) return { label: "Missing", color: C.muted };
  if (doc.review_status === "ACCEPTED") return { label: "Accepted", color: "#86efac" };
  if (doc.review_status === "REJECTED") return { label: "Rejected", color: "#fda4af" };
  if (doc.review_status === "REQUESTED") return { label: "Requested", color: "#93c5fd" };
  return { label: "Uploaded", color: "#fcd34d" };
}

function currentDocsByType(docs: PeopleDocumentOut[]): Map<string, PeopleDocumentOut> {
  const byType = new Map<string, PeopleDocumentOut>();
  const sorted = [...docs].sort((a, b) => b.id - a.id);
  for (const d of sorted) {
    if (!d.is_current) continue;
    if (!byType.has(d.doc_type)) byType.set(d.doc_type, d);
  }
  return byType;
}

export default function PeopleDocumentsPanel({ personId }: { personId: number }) {
  const [docs, setDocs] = useState<PeopleDocumentOut[]>([]);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [requestOpen, setRequestOpen] = useState(false);
  const [picked, setPicked] = useState<Record<string, boolean>>({});

  const refresh = useCallback(async () => {
    setError(null);
    try {
      setDocs(await listPeopleDocuments(personId));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not load documents");
    }
  }, [personId]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const byType = currentDocsByType(docs);
  const pendingRenewalByType = (() => {
    const m = new Map<string, PeopleDocumentOut>();
    for (const d of docs) {
      if (!d.is_active || d.is_current || d.review_status !== "REQUESTED") continue;
      if (!m.has(d.doc_type)) m.set(d.doc_type, d);
    }
    return m;
  })();

  return (
    <section className="rounded-2xl border p-5" style={{ borderColor: C.border, background: C.card }}>
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <h2 className="font-semibold" style={{ color: C.text }}>
          Documents
        </h2>
        <button
          type="button"
          className="rounded-lg border px-3 py-1.5 text-xs font-semibold"
          style={{ borderColor: C.border, color: C.text }}
          onClick={() => {
            const initial: Record<string, boolean> = {};
            for (const k of Object.keys(DOC_META)) {
              initial[k] = !byType.get(k);
            }
            setPicked(initial);
            setRequestOpen(true);
          }}
        >
          Request documents
        </button>
      </div>
      {requestOpen && (
        <div className="mb-4 rounded-xl border p-4 text-sm" style={{ borderColor: C.border }}>
          <p className="mb-2 font-semibold" style={{ color: C.text }}>
            Select documents to request (renewals create a new current row)
          </p>
          <ul className="space-y-1">
            {Object.entries(DOC_META).map(([key, meta]) => (
              <li key={key}>
                <label className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    checked={!!picked[key]}
                    onChange={(e) => setPicked((p) => ({ ...p, [key]: e.target.checked }))}
                  />
                  <span>{meta.label}</span>
                </label>
              </li>
            ))}
          </ul>
          <div className="mt-3 flex gap-2">
            <button
              type="button"
              className="rounded-lg border px-3 py-1.5 text-xs font-semibold"
              style={{ borderColor: C.border, color: C.text }}
              disabled={busy === "request"}
              onClick={async () => {
                const doc_types = Object.keys(picked).filter((k) => picked[k]);
                if (!doc_types.length) return;
                setBusy("request");
                try {
                  await requestPeopleDocuments(personId, {
                    doc_types,
                    subject: "Documents needed for your personnel file",
                    body: "Please upload the requested documents using the secure link below.",
                  });
                  setRequestOpen(false);
                  await refresh();
                } catch (err) {
                  setError(err instanceof Error ? err.message : "Request failed");
                } finally {
                  setBusy(null);
                }
              }}
            >
              {busy === "request" ? "Sending…" : "Send request email"}
            </button>
            <button
              type="button"
              className="rounded-lg border px-3 py-1.5 text-xs"
              style={{ borderColor: C.border, color: C.muted }}
              onClick={() => setRequestOpen(false)}
            >
              Cancel
            </button>
          </div>
        </div>
      )}
      {error && (
        <p className="mb-3 text-sm text-rose-300" role="alert">
          {error}
        </p>
      )}
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(200px, 1fr))", gap: 10 }}>
        {Object.entries(DOC_META).map(([key, meta]) => {
          const doc = byType.get(key);
          const pendingRenewal = pendingRenewalByType.get(key);
          const st = statusTag(doc);
          const border =
            doc?.review_status === "ACCEPTED"
              ? "rgba(34, 197, 94, 0.45)"
              : doc
                ? "rgba(34, 197, 94, 0.25)"
                : C.border;
          return (
            <div
              key={key}
              style={{
                background: "var(--trk-bg)",
                border: `1px solid ${border}`,
                borderRadius: 10,
                padding: "13px 15px",
              }}
            >
              <div style={{ display: "flex", gap: 11, alignItems: "flex-start" }}>
                <span style={{ fontSize: 20 }}>{meta.icon}</span>
                <div style={{ flex: 1, minWidth: 0 }}>
                  <div style={{ fontSize: 12, fontWeight: 600, color: C.text, marginBottom: 5 }}>{meta.label}</div>
                  <span
                    style={{
                      fontSize: 10,
                      fontWeight: 700,
                      letterSpacing: "0.06em",
                      textTransform: "uppercase",
                      color: st.color,
                    }}
                  >
                    {st.label}
                  </span>
                  {pendingRenewal && (
                    <div style={{ fontSize: 10, color: "#93c5fd", marginTop: 4 }}>Renewal requested</div>
                  )}
                  {doc?.expiry_date && (
                    <div style={{ fontSize: 10, color: C.muted, marginTop: 5 }}>Expires {doc.expiry_date}</div>
                  )}
                  {doc && (
                    <button
                      type="button"
                      className="mt-2 text-[11px] underline"
                      style={{ color: C.accent, background: "none", border: "none", cursor: "pointer", padding: 0 }}
                      onClick={async () => {
                        const files = await listPeopleDocumentFiles(doc.id);
                        const f = files[0];
                        if (!f) return;
                        window.open(
                          `/api/v1/people-documents/${doc.id}/files/${f.id}/download`,
                          "_blank",
                          "noopener",
                        );
                      }}
                    >
                      View document →
                    </button>
                  )}
                  <label
                    style={{
                      display: "block",
                      marginTop: 10,
                      fontSize: 10,
                      fontWeight: 700,
                      letterSpacing: "0.06em",
                      textTransform: "uppercase",
                      color: C.muted,
                      border: `1px dashed ${C.border}`,
                      borderRadius: 6,
                      padding: "6px 8px",
                      textAlign: "center",
                      cursor: busy === key ? "wait" : "pointer",
                    }}
                  >
                    <input
                      type="file"
                      accept=".pdf,image/*"
                      className="sr-only"
                      disabled={busy === key}
                      onChange={async (e) => {
                        const file = e.target.files?.[0];
                        e.target.value = "";
                        if (!file) return;
                        setBusy(key);
                        try {
                          let documentId = doc?.id;
                          if (!documentId) {
                            const created = await createPeopleDocument(personId, {
                              doc_type: key,
                              title: meta.label,
                            });
                            documentId = created.id;
                          }
                          await uploadPeopleDocumentFile(documentId, file);
                          await refresh();
                        } catch (err) {
                          setError(err instanceof Error ? err.message : "Upload failed");
                        } finally {
                          setBusy(null);
                        }
                      }}
                    />
                    {busy === key ? "Uploading…" : "Upload"}
                  </label>
                  {doc && doc.review_status !== "ACCEPTED" && (
                    <button
                      type="button"
                      disabled={busy === `accept-${key}`}
                      className="mt-2 w-full rounded-md border px-2 py-1 text-[11px] font-semibold"
                      style={{ borderColor: C.border, color: C.text }}
                      onClick={async () => {
                        setBusy(`accept-${key}`);
                        try {
                          await acceptPeopleDocument(doc.id);
                          await refresh();
                        } finally {
                          setBusy(null);
                        }
                      }}
                    >
                      Accept
                    </button>
                  )}
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
}
