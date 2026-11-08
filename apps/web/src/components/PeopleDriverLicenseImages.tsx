import { useCallback, useEffect, useState } from "react";
import {
  createPeopleDocument,
  getPeopleDocumentFileObjectUrl,
  listPeopleDocumentFiles,
  listPeopleDocuments,
  uploadPeopleDocumentFile,
  type PeopleDocumentFileOut,
  type PeopleDocumentOut,
} from "../api";

const LICENSE_SIDES = ["CDL_FRONT", "CDL_BACK"] as const;
const SIDE_LABELS: Record<(typeof LICENSE_SIDES)[number], string> = {
  CDL_FRONT: "Front",
  CDL_BACK: "Back",
};

const C = {
  border: "var(--trk-border)",
  text: "var(--trk-text)",
  muted: "var(--trk-text-muted)",
  surf2: "var(--trk-bg)",
  accent: "var(--trk-heading)",
};

function docsForType(docs: PeopleDocumentOut[], docType: string) {
  return docs.filter((d) => d.is_active && d.doc_type === docType).sort((a, b) => b.id - a.id);
}

function pickCurrent(docs: PeopleDocumentOut[]) {
  return docs.find((d) => d.is_current);
}

function LicenseImageCard({
  label,
  documentId,
  file,
  onView,
}: {
  label: string;
  documentId: number;
  file: PeopleDocumentFileOut;
  onView: (documentId: number, fileId: number, filename?: string | null) => void;
}) {
  const [thumbUrl, setThumbUrl] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    void (async () => {
      try {
        const url = await getPeopleDocumentFileObjectUrl(documentId, file.id);
        if (!cancelled) setThumbUrl(url);
      } catch {
        if (!cancelled) setThumbUrl(null);
      }
    })();
    return () => {
      cancelled = true;
      setThumbUrl((prev) => {
        if (prev) URL.revokeObjectURL(prev);
        return null;
      });
    };
  }, [documentId, file.id]);

  return (
    <div
      style={{
        background: C.surf2,
        border: `1px solid ${C.border}`,
        borderRadius: 10,
        padding: "12px 16px",
        minWidth: 140,
      }}
    >
      <div style={{ fontSize: 12, fontWeight: 600, color: C.text, marginBottom: 6 }}>{label}</div>
      <button
        type="button"
        onClick={() => onView(documentId, file.id, file.original_filename)}
        style={{
          width: 140,
          height: 88,
          borderRadius: 8,
          background: "#0a0a0a",
          border: `1px solid ${C.border}`,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          overflow: "hidden",
          marginBottom: 8,
          cursor: "pointer",
          padding: 0,
        }}
      >
        {thumbUrl ? (
          <img src={thumbUrl} alt={label} style={{ width: "100%", height: "100%", objectFit: "cover" }} />
        ) : (
          <span style={{ fontSize: 10, color: C.muted }}>Loading…</span>
        )}
      </button>
      <div
        style={{
          fontSize: 10,
          color: C.muted,
          marginBottom: 6,
          overflow: "hidden",
          textOverflow: "ellipsis",
          whiteSpace: "nowrap",
        }}
      >
        {file.original_filename || "Uploaded"}
      </div>
      <button
        type="button"
        onClick={() => onView(documentId, file.id, file.original_filename)}
        style={{
          fontSize: 11,
          color: C.accent,
          background: "none",
          border: "none",
          cursor: "pointer",
          padding: 0,
          textDecoration: "underline",
        }}
      >
        View full size →
      </button>
    </div>
  );
}

export default function PeopleDriverLicenseImages({ personId }: { personId: number }) {
  const [docs, setDocs] = useState<PeopleDocumentOut[]>([]);
  const [filesByDoc, setFilesByDoc] = useState<Record<number, PeopleDocumentFileOut | null>>({});
  const [busy, setBusy] = useState<string | null>(null);
  const [fileViewer, setFileViewer] = useState<{
    url: string;
    title: string;
    isImage: boolean;
  } | null>(null);

  const refresh = useCallback(async () => {
    const rows = await listPeopleDocuments(personId);
    setDocs(rows);
    const hints: Record<number, PeopleDocumentFileOut | null> = {};
    for (const side of LICENSE_SIDES) {
      const typeDocs = docsForType(rows, side);
      const current = pickCurrent(typeDocs) ?? typeDocs[0];
      if (current) {
        const files = await listPeopleDocumentFiles(current.id);
        hints[current.id] = files[0] ?? null;
      }
    }
    setFilesByDoc(hints);
  }, [personId]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const handleViewFile = async (documentId: number, fileId: number, filename?: string | null) => {
    try {
      const url = await getPeopleDocumentFileObjectUrl(documentId, fileId);
      const isImage = /\.(jpe?g|png|gif|webp|bmp|heic)$/i.test((filename || "").toLowerCase());
      setFileViewer({ url, title: filename?.trim() || "License image", isImage });
    } catch {
      /* ignore */
    }
  };

  const closeFileViewer = () => {
    if (fileViewer?.url) URL.revokeObjectURL(fileViewer.url);
    setFileViewer(null);
  };

  const adminUpload = async (side: (typeof LICENSE_SIDES)[number], file: File) => {
    setBusy(side);
    try {
      const typeDocs = docsForType(docs, side);
      let documentId = pickCurrent(typeDocs)?.id ?? typeDocs[0]?.id;
      if (!documentId) {
        const created = await createPeopleDocument(personId, {
          doc_type: side,
          title: `Driver's licence — ${SIDE_LABELS[side]}`,
          is_current: true,
        });
        documentId = created.id;
      }
      await uploadPeopleDocumentFile(documentId, file);
      await refresh();
    } finally {
      setBusy(null);
    }
  };

  return (
  <>
      <div
        style={{
          fontFamily: "'Bebas Neue', sans-serif",
          fontSize: 11,
          letterSpacing: 2,
          color: C.muted,
          marginTop: 16,
          marginBottom: 10,
        }}
      >
        License Images
      </div>
      <div style={{ display: "flex", gap: 12, flexWrap: "wrap" }}>
        {LICENSE_SIDES.map((side) => {
          const typeDocs = docsForType(docs, side);
          const current = pickCurrent(typeDocs) ?? typeDocs[0];
          const file = current ? filesByDoc[current.id] : null;
          return (
            <div key={side}>
              {current && file ? (
                <LicenseImageCard
                  label={SIDE_LABELS[side]}
                  documentId={current.id}
                  file={file}
                  onView={handleViewFile}
                />
              ) : (
                <div
                  style={{
                    background: C.surf2,
                    border: `1px dashed ${C.border}`,
                    borderRadius: 10,
                    padding: "12px 16px",
                    minWidth: 140,
                  }}
                >
                  <div style={{ fontSize: 12, fontWeight: 600, color: C.text, marginBottom: 8 }}>{SIDE_LABELS[side]}</div>
                  <p style={{ fontSize: 10, color: C.muted, marginBottom: 8 }}>Missing</p>
                  <label
                    style={{
                      fontSize: 10,
                      fontWeight: 700,
                      letterSpacing: "0.06em",
                      textTransform: "uppercase",
                      color: C.muted,
                      cursor: busy === side ? "wait" : "pointer",
                      border: `1px dashed ${C.border}`,
                      borderRadius: 6,
                      padding: "6px 8px",
                      textAlign: "center",
                      display: "block",
                    }}
                  >
                    <input
                      type="file"
                      accept=".pdf,image/*"
                      className="sr-only"
                      disabled={busy === side}
                      onChange={(e) => {
                        const f = e.target.files?.[0];
                        e.target.value = "";
                        if (f) void adminUpload(side, f);
                      }}
                    />
                    {busy === side ? "Uploading…" : "Admin upload"}
                  </label>
                </div>
              )}
            </div>
          );
        })}
      </div>

      {fileViewer && (
        <div
          role="dialog"
          aria-modal="true"
          className="fixed inset-0 z-[3000] flex items-center justify-center bg-black/90 p-6"
          onClick={closeFileViewer}
        >
          <div
            className="relative max-h-[95vh] max-w-[95vw] overflow-auto rounded-xl p-6 pt-12"
            style={{ background: "var(--trk-surface)" }}
            onClick={(e) => e.stopPropagation()}
          >
            <button
              type="button"
              onClick={closeFileViewer}
              className="absolute right-3 top-3 flex h-9 w-9 items-center justify-center rounded-lg border"
              style={{ borderColor: C.border }}
            >
              ✕
            </button>
            {fileViewer.isImage ? (
              <img src={fileViewer.url} alt={fileViewer.title} style={{ maxWidth: "100%", maxHeight: "85vh" }} />
            ) : (
              <iframe src={fileViewer.url} title={fileViewer.title} style={{ width: "min(85vw, 900px)", height: "85vh", border: "none" }} />
            )}
          </div>
        </div>
      )}
    </>
  );
}
