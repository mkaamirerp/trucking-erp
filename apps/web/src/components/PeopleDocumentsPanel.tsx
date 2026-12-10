import { useCallback, useEffect, useState } from "react";
import {
  acceptPeopleDocument,
  createPeopleDocument,
  listPeopleDocumentFiles,
  getPeopleDocumentFileObjectUrl,
  listPeopleDocuments,
  requestPeopleDocuments,
  reviewPeopleDocument,
  uploadPeopleDocumentFile,
  type PeopleDocumentFileOut,
  type PeopleDocumentOut,
} from "../api";

const LICENSE_SIDES = ["CDL_FRONT", "CDL_BACK"] as const;
const LICENSE_SIDE_LABELS: Record<(typeof LICENSE_SIDES)[number], string> = {
  CDL_FRONT: "Front",
  CDL_BACK: "Back",
};

const DOC_META: Record<string, { label: string; icon: string; required: boolean }> = {
  dot_medical: { label: "DOT Medical Certificate", icon: "🏥", required: true },
  mvr: { label: "MVR (Motor Vehicle Record)", icon: "🚛", required: true },
  drug_test: { label: "Drug & Alcohol Test", icon: "🧪", required: true },
  psp_report: { label: "PSP Report", icon: "🔍", required: true },
  ss_card: { label: "Social Security Card", icon: "🪪", required: false },
  employment_verification: { label: "Employment Verification", icon: "📋", required: false },
  certificates: { label: "Certificates & Training", icon: "🏆", required: false },
  void_cheque: { label: "Void Cheque / Direct Deposit", icon: "📜", required: false },
};

/** Required hire-packet types (Step 4) — shown after DL, not mixed with optional. */
const REQUIRED_DOC_KEYS = ["dot_medical", "mvr", "drug_test", "psp_report"] as const;
/** Optional Step 4 uploads — own section at the bottom (same order as application review). */
const OPTIONAL_DOC_KEYS = [
  "ss_card",
  "employment_verification",
  "certificates",
  "void_cheque",
] as const;

const C = {
  border: "var(--trk-border)",
  text: "var(--trk-text)",
  muted: "var(--trk-text-muted)",
  card: "var(--trk-surface)",
  accent: "var(--trk-heading)",
  surf2: "var(--trk-bg)",
  green: "#2ecc71",
  red: "#e74c3c",
};

type DocRowStatus = "missing" | "requested" | "uploaded" | "accepted" | "rejected" | "on_file";

function peopleDocRowStatus(doc: PeopleDocumentOut | undefined, hasFile: boolean): DocRowStatus {
  if (!doc) return "missing";
  if (doc.review_status === "ACCEPTED") return "accepted";
  if (doc.review_status === "REJECTED") return "rejected";
  if (doc.review_status === "REQUESTED") return hasFile ? "uploaded" : "requested";
  if (doc.review_status === "UPLOADED" && hasFile) return "uploaded";
  return "missing";
}

function StatusTag({ status }: { status: DocRowStatus }) {
  const map: Record<DocRowStatus, { label: string; color: string }> = {
    missing: { label: "Missing", color: C.muted },
    requested: { label: "Requested", color: "#93c5fd" },
    uploaded: { label: "Uploaded", color: "#fcd34d" },
    accepted: { label: "Accepted", color: "#86efac" },
    on_file: { label: "On file", color: "#86efac" },
    rejected: { label: "Rejected", color: "#fda4af" },
  };
  const s = map[status];
  return (
    <span style={{ fontSize: 10, fontWeight: 700, letterSpacing: "0.06em", textTransform: "uppercase", color: s.color }}>
      {s.label}
    </span>
  );
}

function Tag({ label, variant }: { label: string; variant?: "red" | "default" }) {
  return (
    <span
      style={{
        fontSize: 9,
        fontWeight: 700,
        letterSpacing: "0.06em",
        textTransform: "uppercase",
        padding: "2px 6px",
        borderRadius: 4,
        color: variant === "red" ? C.red : C.muted,
        border: `1px solid ${variant === "red" ? `${C.red}55` : C.border}`,
      }}
    >
      {label}
    </span>
  );
}

function docsForType(docs: PeopleDocumentOut[], docType: string): PeopleDocumentOut[] {
  return docs
    .filter((d) => d.is_active && d.doc_type === docType)
    .sort((a, b) => b.id - a.id);
}

function pickCurrent(docs: PeopleDocumentOut[]): PeopleDocumentOut | undefined {
  return docs.find((d) => d.is_current);
}

function pickEmployeeLicenseDoc(
  docs: PeopleDocumentOut[],
  hasFileHint: (id: number) => boolean,
): PeopleDocumentOut | undefined {
  const active = docs.filter((d) => d.is_active);
  const current = active.find((d) => d.is_current);
  if (current) return current;
  const withFile = active.find((d) => hasFileHint(d.id));
  if (withFile) return withFile;
  return active[0];
}

function isLikelyImageFile(file: PeopleDocumentFileOut | undefined): boolean {
  if (!file) return false;
  const ct = (file.content_type || "").toLowerCase();
  if (ct.startsWith("image/")) return true;
  const name = (file.original_filename || file.storage_key || "").toLowerCase();
  return /\.(jpe?g|png|gif|webp|bmp|heic)$/i.test(name);
}

function DocumentFilePreview({
  documentId,
  file,
}: {
  documentId: number;
  file: PeopleDocumentFileOut;
}) {
  const [url, setUrl] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    if (!isLikelyImageFile(file)) {
      setUrl(null);
      setFailed(false);
      return;
    }
    let cancelled = false;
    let objectUrl: string | null = null;
    void (async () => {
      try {
        objectUrl = await getPeopleDocumentFileObjectUrl(documentId, file.id);
        if (!cancelled) {
          setUrl(objectUrl);
          setFailed(false);
        }
      } catch {
        if (!cancelled) {
          setUrl(null);
          setFailed(true);
        }
      }
    })();
    return () => {
      cancelled = true;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [documentId, file.id, file.content_type, file.original_filename, file.storage_key]);

  if (!isLikelyImageFile(file)) return null;
  if (failed) {
    return (
      <p style={{ fontSize: 10, color: C.muted, marginTop: 8 }} role="status">
        Preview unavailable — use View document.
      </p>
    );
  }
  if (!url) {
    return (
      <div
        style={{
          marginTop: 8,
          height: 120,
          borderRadius: 8,
          border: `1px solid ${C.border}`,
          background: C.surf2,
        }}
        aria-hidden
      />
    );
  }
  return (
    <img
      src={url}
      alt={file.original_filename || "Document preview"}
      style={{
        marginTop: 8,
        width: "100%",
        maxHeight: 180,
        objectFit: "contain",
        borderRadius: 8,
        border: `1px solid ${C.border}`,
        background: "#0a0a0a",
      }}
    />
  );
}

function pickPendingReview(docs: PeopleDocumentOut[]): PeopleDocumentOut | undefined {
  return docs.find(
    (d) =>
      !d.is_current &&
      (d.review_status === "REQUESTED" || d.review_status === "UPLOADED" || d.review_status === "REJECTED"),
  );
}

type DocRowProps = {
  doc: PeopleDocumentOut | undefined;
  subtitle?: string;
  busyKey: string;
  busy: string | null;
  setBusy: (k: string | null) => void;
  setError: (e: string | null) => void;
  onRefresh: () => Promise<void>;
  onViewFile: (documentId: number, fileId: number, filename?: string | null) => void;
};

function DocumentRowActions({
  doc,
  docType,
  personId,
  metaLabel,
  subtitle,
  busyKey,
  busy,
  setBusy,
  setError,
  onRefresh,
  onViewFile,
  showImagePreview = false,
  simpleEmployeeLicense = false,
}: DocRowProps & {
  docType: string;
  personId: number;
  metaLabel: string;
  showImagePreview?: boolean;
  simpleEmployeeLicense?: boolean;
}) {
  const [hasFile, setHasFile] = useState(false);
  const [primaryFile, setPrimaryFile] = useState<PeopleDocumentFileOut | null>(null);

  useEffect(() => {
    let cancelled = false;
    if (!doc) {
      setHasFile(false);
      setPrimaryFile(null);
      return;
    }
    void (async () => {
      const files = await listPeopleDocumentFiles(doc.id);
      if (!cancelled) {
        const sorted = [...files].sort((a, b) => b.id - a.id);
        setHasFile(sorted.length > 0);
        setPrimaryFile(sorted[0] ?? null);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [doc?.id]);

  const status = simpleEmployeeLicense
    ? hasFile
      ? ("on_file" as DocRowStatus)
      : ("missing" as DocRowStatus)
    : peopleDocRowStatus(doc, hasFile);

  return (
    <div style={{ marginTop: subtitle ? 8 : 0, paddingTop: subtitle ? 8 : 0, borderTop: subtitle ? `1px solid ${C.border}` : undefined }}>
      {subtitle && !simpleEmployeeLicense && (
        <div style={{ fontSize: 10, color: C.muted, marginBottom: 4 }}>{subtitle}</div>
      )}
      <StatusTag status={status} />
      {showImagePreview && hasFile && doc && primaryFile && (
        <DocumentFilePreview documentId={doc.id} file={primaryFile} />
      )}
      {!showImagePreview && hasFile && primaryFile?.original_filename && (
        <div
          style={{
            fontSize: 10,
            color: C.muted,
            marginTop: 5,
            overflow: "hidden",
            textOverflow: "ellipsis",
            whiteSpace: "nowrap",
          }}
        >
          {primaryFile.original_filename}
        </div>
      )}
      {hasFile && doc && primaryFile && (
        <button
          type="button"
          className="mt-2 block text-[11px] underline"
          style={{ color: C.accent, background: "none", border: "none", cursor: "pointer", padding: 0 }}
          onClick={() => onViewFile(doc.id, primaryFile.id, primaryFile.original_filename)}
        >
          View document →
        </button>
      )}
      <label
        style={{
          display: "block",
          marginTop: 8,
          fontSize: 10,
          fontWeight: 700,
          letterSpacing: "0.06em",
          textTransform: "uppercase",
          color: C.muted,
          border: `1px dashed ${C.border}`,
          borderRadius: 6,
          padding: "6px 8px",
          textAlign: "center",
          cursor: busy === busyKey ? "wait" : "pointer",
        }}
      >
        <input
          type="file"
          accept=".pdf,application/pdf,.jpg,.jpeg,.png,.heic,.heif,.webp,image/jpeg,image/png,image/heic,image/heif,image/webp"
          className="sr-only"
          disabled={busy === busyKey}
          onChange={async (e) => {
            const file = e.target.files?.[0];
            e.target.value = "";
            if (!file) return;
            setBusy(busyKey);
            try {
              let documentId = doc?.id;
              if (!documentId) {
                const created = await createPeopleDocument(personId, {
                  doc_type: docType,
                  title: metaLabel,
                  is_current: simpleEmployeeLicense,
                });
                documentId = created.id;
              }
              await uploadPeopleDocumentFile(documentId, file);
              await onRefresh();
            } catch (err) {
              setError(err instanceof Error ? err.message : "Upload failed");
            } finally {
              setBusy(null);
            }
          }}
        />
        {busy === busyKey
          ? "Uploading…"
          : simpleEmployeeLicense
            ? hasFile
              ? "Replace"
              : "Upload"
            : "Admin upload"}
      </label>
      {!simpleEmployeeLicense && status === "uploaded" && doc && (
        <button
          type="button"
          disabled={busy === `accept-${doc.id}`}
          className="mt-2 w-full rounded-md border px-2 py-1 text-[11px] font-semibold"
          style={{ borderColor: `${C.green}55`, background: "rgba(46,204,113,0.12)", color: C.green }}
          onClick={async () => {
            setBusy(`accept-${doc.id}`);
            try {
              await acceptPeopleDocument(doc.id);
              await onRefresh();
            } finally {
              setBusy(null);
            }
          }}
        >
          Mark accepted
        </button>
      )}
      {!simpleEmployeeLicense && status === "accepted" && doc && (
        <button
          type="button"
          disabled={busy === `clear-${doc.id}`}
          className="mt-2 w-full rounded-md border px-2 py-1 text-[11px] font-semibold"
          style={{ borderColor: C.border, color: C.muted }}
          onClick={async () => {
            setBusy(`clear-${doc.id}`);
            try {
              await reviewPeopleDocument(doc.id, "CLEAR");
              await onRefresh();
            } finally {
              setBusy(null);
            }
          }}
        >
          Clear acceptance
        </button>
      )}
      {!simpleEmployeeLicense && status === "uploaded" && doc && !doc.is_current && (
        <button
          type="button"
          disabled={busy === `reject-${doc.id}`}
          className="mt-2 w-full rounded-md border px-2 py-1 text-[11px] font-semibold"
          style={{ borderColor: C.border, color: C.muted }}
          onClick={async () => {
            setBusy(`reject-${doc.id}`);
            try {
              await reviewPeopleDocument(doc.id, "REJECT");
              await onRefresh();
            } finally {
              setBusy(null);
            }
          }}
        >
          Reject upload
        </button>
      )}
      {!simpleEmployeeLicense && status === "rejected" && doc && hasFile && (
        <p style={{ fontSize: 10, color: C.muted, marginTop: 6 }}>Rejected — current accepted file remains on file.</p>
      )}
    </div>
  );
}

const STANDARD_DOC_TYPES = new Set(Object.keys(DOC_META));

type PeopleDocumentAgreements = {
  agree_info_accurate?: boolean | null;
  agree_background_check?: boolean | null;
  agree_dot_compliance?: boolean | null;
};

export type PeopleDocumentsPanelSection = "license" | "step4";

export default function PeopleDocumentsPanel({
  personId,
  hasDriverRole = false,
  agreements,
  section = "license",
  onDocumentsMutated,
  autoOpenRequest = false,
  onAutoOpenRequestHandled,
}: {
  personId: number;
  hasDriverRole?: boolean;
  agreements?: PeopleDocumentAgreements | null;
  /** `license` = header, request, DL. `step4` = hire-packet uploads + agreements (page footer). */
  section?: PeopleDocumentsPanelSection;
  /** Called after upload/review/request so paired instances can resync. */
  onDocumentsMutated?: () => void;
  /** Opens the request-documents modal once documents have loaded (license section only). */
  autoOpenRequest?: boolean;
  onAutoOpenRequestHandled?: () => void;
}) {
  const [docsReady, setDocsReady] = useState(false);
  const [docs, setDocs] = useState<PeopleDocumentOut[]>([]);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [requestModalOpen, setRequestModalOpen] = useState(false);
  const [requestSelection, setRequestSelection] = useState<Record<string, boolean>>({});
  const [requestSubject, setRequestSubject] = useState("Documents needed");
  const [requestBody, setRequestBody] = useState(
    "Hello, we need you to upload some documents. Please use the secure link below.\n\nThank you.",
  );
  const [fileHints, setFileHints] = useState<Record<number, boolean>>({});
  const [fileViewer, setFileViewer] = useState<{
    url: string;
    title: string;
    isPdf: boolean;
    isImage: boolean;
  } | null>(null);

  const handleViewFile = useCallback(
    async (documentId: number, fileId: number, filename?: string | null) => {
      try {
        const url = await getPeopleDocumentFileObjectUrl(documentId, fileId);
        const lower = (filename || "").toLowerCase();
        const isPdf = lower.endsWith(".pdf");
        const isImage = /\.(jpe?g|png|gif|webp|bmp|heic)$/i.test(lower);
        setFileViewer({ url, title: filename?.trim() || "Document", isPdf, isImage });
      } catch {
        setError("Could not load document.");
      }
    },
    [],
  );

  const closeFileViewer = useCallback(() => {
    if (fileViewer?.url) URL.revokeObjectURL(fileViewer.url);
    setFileViewer(null);
  }, [fileViewer?.url]);

  const refresh = useCallback(async () => {
    setError(null);
    try {
      const rows = await listPeopleDocuments(personId);
      setDocs(rows);
      const hints: Record<number, boolean> = {};
      await Promise.all(
        rows.map(async (d) => {
          const files = await listPeopleDocumentFiles(d.id);
          hints[d.id] = files.length > 0;
        }),
      );
      setFileHints(hints);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not load documents");
    } finally {
      setDocsReady(true);
    }
  }, [personId]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const refreshAfterMutation = useCallback(async () => {
    await refresh();
    onDocumentsMutated?.();
  }, [refresh, onDocumentsMutated]);

  const renderDocTypeCards = (docKeys: readonly string[]) =>
    docKeys.map((key) => {
      const meta = DOC_META[key];
      if (!meta) return null;
      const typeDocs = docsForType(docs, key);
      const current = pickCurrent(typeDocs);
      const pending = pickPendingReview(typeDocs);
      const primary = current ?? pending;
      const primaryStatus = peopleDocRowStatus(primary, !!(primary && fileHints[primary.id]));
      const border =
        primaryStatus === "accepted"
          ? "rgba(34, 197, 94, 0.45)"
          : primaryStatus === "uploaded" || primaryStatus === "requested"
            ? "rgba(34, 197, 94, 0.25)"
            : C.border;

      const rowProps = {
        docType: key,
        personId,
        metaLabel: meta.label,
        busy,
        setBusy,
        setError,
        onRefresh: refreshAfterMutation,
        onViewFile: handleViewFile,
      };

      return (
        <div
          key={key}
          style={{
            background: C.surf2,
            border: `1px solid ${border}`,
            borderRadius: 10,
            padding: "13px 15px",
          }}
        >
          <div style={{ display: "flex", gap: 11, alignItems: "flex-start" }}>
            <span style={{ fontSize: 20 }}>{meta.icon}</span>
            <div style={{ flex: 1, minWidth: 0 }}>
              <div style={{ fontSize: 12, fontWeight: 600, color: C.text, marginBottom: 5 }}>{meta.label}</div>
              <div style={{ display: "flex", gap: 5, flexWrap: "wrap", alignItems: "center", marginBottom: 6 }}>
                {meta.required ? <Tag label="Required" variant="red" /> : <Tag label="Optional" />}
                {!current && !pending && <StatusTag status="missing" />}
              </div>
              {current && (
                <DocumentRowActions
                  doc={current}
                  subtitle={pending ? "Current on file" : undefined}
                  busyKey={`upload-${key}-current`}
                  {...rowProps}
                />
              )}
              {pending && (
                <DocumentRowActions
                  doc={pending}
                  subtitle={current ? "Awaiting review" : undefined}
                  busyKey={`upload-${key}-pending`}
                  {...rowProps}
                />
              )}
              {!current && !pending && (
                <DocumentRowActions doc={undefined} busyKey={`upload-${key}-new`} {...rowProps} />
              )}
            </div>
          </div>
        </div>
      );
    });

  const otherDocuments = docs.filter(
    (d) =>
      d.is_active &&
      !STANDARD_DOC_TYPES.has(d.doc_type) &&
      !LICENSE_SIDES.includes(d.doc_type as (typeof LICENSE_SIDES)[number]),
  );

  const openRequestModal = () => {
    const sel: Record<string, boolean> = {};
    for (const key of Object.keys(DOC_META)) {
      const dm = DOC_META[key];
      const typeDocs = docsForType(docs, key);
      const current = pickCurrent(typeDocs);
      const pending = pickPendingReview(typeDocs);
      const curSt = peopleDocRowStatus(current, !!(current && fileHints[current.id]));
      const pendSt = pending ? peopleDocRowStatus(pending, !!fileHints[pending.id]) : "missing";
      const needs =
        dm.required && curSt !== "uploaded" && curSt !== "accepted" && pendSt !== "uploaded" && pendSt !== "accepted";
      sel[key] = needs;
    }
    setRequestSelection(sel);
    setRequestModalOpen(true);
  };

  useEffect(() => {
    if (!autoOpenRequest || !docsReady || section !== "license") return;
    openRequestModal();
    onAutoOpenRequestHandled?.();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [autoOpenRequest, docsReady, section]);

  const step4Block = (
    <div>
      <div
        style={{
          display: "flex",
          alignItems: "center",
          gap: 8,
          marginBottom: 12,
          fontSize: 12,
          fontWeight: 600,
          color: C.text,
        }}
      >
        <span style={{ fontSize: 18 }} aria-hidden>
          📁
        </span>
        <span>Step 4 — Uploaded documents (required)</span>
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(200px, 1fr))", gap: 10 }}>
        {renderDocTypeCards(REQUIRED_DOC_KEYS)}
      </div>

      <div style={{ marginTop: 28 }}>
        <div
          style={{
            display: "flex",
            alignItems: "center",
            gap: 8,
            marginBottom: 12,
            fontSize: 12,
            fontWeight: 600,
            color: C.text,
          }}
        >
          <span style={{ fontSize: 18 }} aria-hidden>
            📁
          </span>
          <span>Other documents</span>
        </div>
        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(200px, 1fr))", gap: 10 }}>
          {renderDocTypeCards(OPTIONAL_DOC_KEYS)}
        </div>

        {otherDocuments.length > 0 ? (
          <div className="mt-4">
            <h3 className="mb-2 text-sm font-semibold" style={{ color: C.text }}>
              Additional uploads
            </h3>
            <ul className="space-y-2">
              {otherDocuments.map((doc) => {
                const hasFile = !!fileHints[doc.id];
                const st = peopleDocRowStatus(doc, hasFile);
                return (
                  <li
                    key={doc.id}
                    className="rounded-lg border px-3 py-2"
                    style={{ borderColor: C.border, background: C.surf2 }}
                  >
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-sm font-medium" style={{ color: C.text }}>
                        {doc.title?.trim() || doc.doc_type}
                      </span>
                      <span className="font-mono text-[10px]" style={{ color: C.muted }}>
                        {doc.doc_type}
                      </span>
                      <StatusTag status={st} />
                    </div>
                    <DocumentRowActions
                      doc={doc}
                      docType={doc.doc_type}
                      personId={personId}
                      metaLabel={doc.title?.trim() || doc.doc_type}
                      busyKey={`other-${doc.id}`}
                      busy={busy}
                      setBusy={setBusy}
                      setError={setError}
                      onRefresh={refreshAfterMutation}
                      onViewFile={handleViewFile}
                    />
                  </li>
                );
              })}
            </ul>
          </div>
        ) : null}
      </div>

      {hasDriverRole && agreements ? (
        <div
          style={{
            marginTop: 28,
            background: C.surf2,
            border: `1px solid ${C.border}`,
            borderRadius: 10,
            padding: "13px 15px",
          }}
        >
          <div style={{ display: "flex", gap: 8, alignItems: "center", marginBottom: 12 }}>
            <span style={{ fontSize: 18 }} aria-hidden>
              ✍️
            </span>
            <span style={{ fontSize: 12, fontWeight: 600, color: C.text }}>
              Step 4 — Agreements &amp; Certifications
            </span>
          </div>
          <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
            {[
              {
                value: agreements.agree_info_accurate,
                label: "Certified all information is accurate and complete",
              },
              {
                value: agreements.agree_background_check,
                label: "Authorized company to run background / MVR / PSP checks",
              },
              {
                value: agreements.agree_dot_compliance,
                label: "Agreed to comply with DOT regulations and company policies",
              },
            ].map((a, i) => (
              <div key={i} style={{ display: "flex", alignItems: "center", gap: 12 }}>
                <span style={{ fontSize: 17 }}>{a.value ? "✅" : "⬜"}</span>
                <span style={{ fontSize: 13, color: a.value ? C.text : C.muted }}>{a.label}</span>
              </div>
            ))}
          </div>
        </div>
      ) : null}
    </div>
  );

  return (
    <section className="rounded-2xl border p-5" style={{ borderColor: C.border, background: C.card }}>
      {section === "license" ? (
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
          <h2 className="font-semibold" style={{ color: C.text }}>
            Documents
          </h2>
          <button
            type="button"
            className="rounded-lg border px-3 py-1.5 text-xs font-semibold"
            style={{ borderColor: C.border, color: C.text }}
            onClick={openRequestModal}
          >
            Request documents
          </button>
        </div>
      ) : null}

      {requestModalOpen && section === "license" && (
        <div
          role="dialog"
          aria-modal="true"
          className="fixed inset-0 z-[2900] flex items-center justify-center bg-black/85 p-5"
          onClick={() => setRequestModalOpen(false)}
        >
          <div
            className="max-h-[90vh] w-full max-w-lg overflow-auto rounded-xl border p-5"
            style={{ borderColor: C.border, background: C.card }}
            onClick={(e) => e.stopPropagation()}
          >
            <h3 className="text-lg font-semibold" style={{ color: C.text }}>
              Request documents
            </h3>
            <p className="mt-2 text-xs leading-relaxed" style={{ color: C.muted }}>
              One combined email. Required items that still need follow-up are preselected; add optional items as needed.
              Each send issues a new secure link for the selected documents; older links remain valid until they expire.
            </p>
            <ul className="mt-4 space-y-2">
              {Object.entries(DOC_META).map(([key, dm]) => (
                <li key={key}>
                  <label className="flex cursor-pointer items-start gap-2 text-sm" style={{ color: C.text }}>
                    <input
                      type="checkbox"
                      checked={!!requestSelection[key]}
                      onChange={(e) => setRequestSelection((p) => ({ ...p, [key]: e.target.checked }))}
                    />
                    <span>
                      <strong>{dm.label}</strong>
                      {dm.required ? <span style={{ color: C.red, fontSize: 10, marginLeft: 6 }}>REQUIRED</span> : null}
                    </span>
                  </label>
                </li>
              ))}
            </ul>
            <div className="mt-4">
              <div className="mb-1 text-[10px] font-bold uppercase" style={{ color: C.muted }}>
                Email subject
              </div>
              <input
                className="w-full rounded-lg border px-3 py-2 text-sm"
                style={{ borderColor: C.border, background: C.surf2, color: C.text }}
                value={requestSubject}
                onChange={(e) => setRequestSubject(e.target.value)}
              />
            </div>
            <div className="mt-3">
              <div className="mb-1 text-[10px] font-bold uppercase" style={{ color: C.muted }}>
                Email body
              </div>
              <textarea
                className="min-h-[120px] w-full rounded-lg border px-3 py-2 text-sm"
                style={{ borderColor: C.border, background: C.surf2, color: C.text }}
                value={requestBody}
                onChange={(e) => setRequestBody(e.target.value)}
              />
            </div>
            <div className="mt-4 flex gap-2">
              <button
                type="button"
                disabled={busy === "request"}
                className="rounded-lg border px-4 py-2 text-xs font-semibold"
                style={{ borderColor: C.border, color: C.text }}
                onClick={async () => {
                  const doc_types = Object.keys(requestSelection).filter((k) => requestSelection[k]);
                  if (!doc_types.length) return;
                  setBusy("request");
                  try {
                    await requestPeopleDocuments(personId, {
                      doc_types,
                      subject: requestSubject.trim(),
                      body: requestBody.trim(),
                    });
                    setRequestModalOpen(false);
                    await refreshAfterMutation();
                  } catch (err) {
                    setError(err instanceof Error ? err.message : "Request failed");
                  } finally {
                    setBusy(null);
                  }
                }}
              >
                {busy === "request" ? "Sending…" : "Send email"}
              </button>
              <button
                type="button"
                className="rounded-lg border px-4 py-2 text-xs"
                style={{ borderColor: C.border, color: C.muted }}
                onClick={() => setRequestModalOpen(false)}
              >
                Cancel
              </button>
            </div>
          </div>
        </div>
      )}

      {error && (
        <p className="mb-3 text-sm text-rose-300" role="alert">
          {error}
        </p>
      )}

      {section === "license" ? (
      <div
        style={{
          background: C.surf2,
          border: `1px solid ${C.border}`,
          borderRadius: 10,
          padding: "13px 15px",
        }}
      >
        <div style={{ display: "flex", gap: 11, alignItems: "flex-start" }}>
          <span style={{ fontSize: 20 }}>🪪</span>
          <div style={{ flex: 1, minWidth: 0 }}>
            <div style={{ fontSize: 12, fontWeight: 600, color: C.text, marginBottom: 5 }}>
              Driver&apos;s Licence
            </div>
            <div style={{ display: "flex", gap: 5, flexWrap: "wrap", alignItems: "center", marginBottom: 10 }}>
              {hasDriverRole ? <Tag label="Required" variant="red" /> : <Tag label="Optional" />}
            </div>
            <div
              style={{
                display: "grid",
                gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))",
                gap: 12,
              }}
            >
              {LICENSE_SIDES.map((side) => {
                const typeDocs = docsForType(docs, side);
                const licenseDoc = pickEmployeeLicenseDoc(typeDocs, (id) => !!fileHints[id]);
                return (
                  <div
                    key={side}
                    style={{
                      border: `1px solid ${C.border}`,
                      borderRadius: 8,
                      padding: "10px 12px",
                    }}
                  >
                    <div style={{ fontSize: 11, fontWeight: 600, color: C.text, marginBottom: 6 }}>
                      {LICENSE_SIDE_LABELS[side]}
                    </div>
                    <DocumentRowActions
                      doc={licenseDoc}
                      docType={side}
                      personId={personId}
                      metaLabel={`Driver's licence — ${LICENSE_SIDE_LABELS[side]}`}
                      busyKey={`upload-${side}`}
                      busy={busy}
                      setBusy={setBusy}
                      setError={setError}
                      onRefresh={refreshAfterMutation}
                      onViewFile={handleViewFile}
                      showImagePreview
                      simpleEmployeeLicense
                    />
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      </div>
      ) : null}

      {section === "step4" ? step4Block : null}

      {fileViewer && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="File preview"
          className="fixed inset-0 z-[3000] flex items-center justify-center bg-black/90 p-6"
          onClick={closeFileViewer}
        >
          <div
            className="relative max-h-[95vh] max-w-[95vw] overflow-auto rounded-xl"
            style={{ background: C.card, boxShadow: "0 8px 48px rgba(0,0,0,0.6)" }}
            onClick={(e) => e.stopPropagation()}
          >
            <button
              type="button"
              onClick={closeFileViewer}
              aria-label="Close"
              className="absolute right-3 top-3 z-[1] flex h-9 w-9 cursor-pointer items-center justify-center rounded-lg border text-lg"
              style={{ borderColor: C.border, background: C.surf2, color: C.text }}
            >
              ✕
            </button>
            <div className="p-6 pt-12">
              {fileViewer.isImage ? (
                <img
                  src={fileViewer.url}
                  alt={fileViewer.title}
                  style={{ maxWidth: "100%", maxHeight: "85vh", objectFit: "contain", display: "block" }}
                />
              ) : (
                <iframe
                  src={fileViewer.url}
                  title={fileViewer.title}
                  style={{ width: "min(85vw, 900px)", height: "85vh", border: "none", borderRadius: 8 }}
                />
              )}
            </div>
          </div>
        </div>
      )}
    </section>
  );
}
