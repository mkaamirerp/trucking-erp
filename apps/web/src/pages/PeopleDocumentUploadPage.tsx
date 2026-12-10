import { useCallback, useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import {
  getPeopleDocumentUploadSession,
  uploadPeopleDocumentViaToken,
  type PeopleDocumentUploadSession,
} from "../api";

const DOC_LABELS: Record<string, string> = {
  dot_medical: "DOT Medical",
  mvr: "MVR",
  drug_test: "Drug & alcohol test",
  psp_report: "PSP report",
  ss_card: "SS card",
  employment_verification: "Employment verification",
  certificates: "Certificates & training",
  void_cheque: "Void cheque",
};

export default function PeopleDocumentUploadPage() {
  const [params] = useSearchParams();
  const token = params.get("token") ?? "";
  const [session, setSession] = useState<PeopleDocumentUploadSession | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<number | null>(null);

  const load = useCallback(async () => {
    if (!token.trim()) {
      setError("Missing upload link token.");
      return;
    }
    setError(null);
    try {
      setSession(await getPeopleDocumentUploadSession(token));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not load upload session");
    }
  }, [token]);

  useEffect(() => {
    void load();
  }, [load]);

  const openItems = useMemo(
    () => (session?.items ?? []).filter((i) => i.review_status === "REQUESTED"),
    [session],
  );

  return (
    <main className="mx-auto max-w-lg p-6" style={{ color: "var(--trk-text)" }}>
      <h1 className="text-xl font-semibold">Upload personnel documents</h1>
      {session && (
        <p className="mt-2 text-sm" style={{ color: "var(--trk-text-muted)" }}>
          For {session.person_name}
        </p>
      )}
      {error && (
        <p className="mt-4 text-sm text-rose-400" role="alert">
          {error}
        </p>
      )}
      {session && openItems.length === 0 && !error && (
        <p className="mt-4 text-sm" style={{ color: "var(--trk-text-muted)" }}>
          Nothing is waiting for upload on this link.
        </p>
      )}
      <ul className="mt-6 space-y-4">
        {openItems.map((item) => (
          <li key={item.document_id} className="rounded-xl border p-4" style={{ borderColor: "var(--trk-border)" }}>
            <div className="font-medium">{DOC_LABELS[item.doc_type] ?? item.title ?? item.doc_type}</div>
            <p className="mt-1 text-xs uppercase tracking-wide" style={{ color: "var(--trk-text-muted)" }}>
              {item.review_status === "REQUESTED" ? "Requested" : item.review_status}
            </p>
            <label className="mt-3 block cursor-pointer rounded-lg border border-dashed px-3 py-2 text-center text-xs font-semibold">
              <input
                type="file"
                accept=".pdf,application/pdf,.jpg,.jpeg,.png,.heic,.heif,.webp,image/jpeg,image/png,image/heic,image/heif,image/webp"
                className="sr-only"
                disabled={busyId === item.document_id}
                onChange={async (e) => {
                  const file = e.target.files?.[0];
                  e.target.value = "";
                  if (!file) return;
                  setBusyId(item.document_id);
                  try {
                    await uploadPeopleDocumentViaToken({ token, documentId: item.document_id, file });
                    await load();
                  } catch (err) {
                    setError(err instanceof Error ? err.message : "Upload failed");
                  } finally {
                    setBusyId(null);
                  }
                }}
              />
              {busyId === item.document_id ? "Uploading…" : "Choose file"}
            </label>
          </li>
        ))}
      </ul>
    </main>
  );
}
