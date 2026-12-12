import { useCallback, useEffect, useRef, useState } from "react";
import type { CSSProperties, ReactNode } from "react";
import { useNavigate, useParams, useSearchParams } from "react-router-dom";
import {
  adminUploadPersonApplicationDocument,
  approvePersonApplicationForAdmin,
  completePersonApplicationOnboarding,
  getAdminApplicationFileUrl,
  getCombinedDriverApproveReadiness,
  getCompanyProfile,
  getPersonApplicationForAdmin,
  markAdminReviewEngaged,
  patchPersonApplicationReviewFields,
  rejectPersonApplicationForAdmin,
  requestPersonApplicationDocuments,
  setPersonApplicationDocumentAccepted,
  approveApplicationAsDraft,
  getHiringState,
  hrApprovePersonApplicationForAdmin,
  recommendApplication,
  type HiringState,
  type ApplicantApplication,
  type CombinedDriverApproveReadiness,
  type PersonApplicationReviewPatchPayload,
} from "../api";
import CompensationStep from "../components/hiring/CompensationStep";
import { isHidden, roleLabel } from "../core/applicationRoleConfig";
import DeclinedOfferNotice from "../components/hiring/DeclinedOfferNotice";
import { PEOPLE_DIR } from "./people-directory/constants";
import { formatPhone } from "../lib/formatPhone";

type WorkHistoryEntry = {
  company_name?: string;
  position_title?: string;
  start_date?: string;
  end_date?: string;
  reason_for_leaving?: string;
  supervisor_name?: string;
  supervisor_phone?: string;
  equipment_operated?: string;
  city_state?: string;
  subject_to_fmcsa?: string;
};

type ReferenceEntry = {
  full_name?: string;
  relationship?: string;
  company?: string;
  phone?: string;
  email?: string;
  known_duration?: string;
};

type IntakeDocMeta = {
  storage_key?: string;
  file_id?: string;
  original_filename?: string;
  uploaded_at?: string;
  workflow_status?: string;
  requested_at?: string;
  requested_by_member_id?: number;
  accepted_at?: string;
  accepted_by_member_id?: number;
  uploaded_by?: string;
};

type IntakeFileMeta = {
  storage_key?: string;
  file_id?: string;
  enh_file_id?: string;
  original_filename?: string;
  upload_status?: string;
};

type IntakePayload = {
  cdl_class?: string;
  endorsements?: string;
  restrictions?: string;
  conditions?: string;
  middle_name?: string;
  date_of_birth?: string;
  ssn?: string;
  tax_id_last4?: string;
  nationality?: string;
  license_issue_date?: string;
  license_issuing_country?: string;
  sex?: string;
  height?: string;
  years_experience?: string;
  total_miles?: string;
  equipment_types?: string;
  accidents_last_3_years?: string;
  violations_last_3_years?: string;
  dot_medical_card_expiry?: string;
  emergency_contact_name?: string;
  emergency_contact_relationship?: string;
  emergency_contact_phone?: string;
  jobs?: WorkHistoryEntry[];
  refs?: ReferenceEntry[];
  files?: Record<string, IntakeFileMeta>;
  documents?: Record<string, IntakeDocMeta>;
  agree_info_accurate?: boolean;
  agree_background_check?: boolean;
  agree_dot_compliance?: boolean;
};

function isoInputDate(v?: string | null): string {
  if (!v) return "";
  const s = String(v);
  return s.length >= 10 ? s.slice(0, 10) : s;
}

function buildReviewDraft(a: ApplicantApplication): PersonApplicationReviewPatchPayload {
  const p = (a.intake_payload || {}) as IntakePayload;
  return {
    first_name: a.first_name ?? "",
    last_name: a.last_name ?? "",
    phone: a.phone ?? "",
    email: a.email ?? "",
    address_street: a.address_street ?? "",
    address_city: a.address_city ?? "",
    address_region: a.address_region ?? "",
    address_postal: a.address_postal ?? "",
    zip_code: a.zip_code ?? "",
    address_country: a.address_country ?? "",
    notes: a.notes ?? "",
    driver_license_number: a.driver_license_number ?? "",
    license_region: a.license_region ?? "",
    license_issuing_country: typeof p.license_issuing_country === "string" ? p.license_issuing_country : "",
    license_expiry: isoInputDate(a.license_expiry),
    middle_name: typeof p.middle_name === "string" ? p.middle_name : "",
    date_of_birth: isoInputDate(p.date_of_birth as string | undefined),
    license_issue_date: isoInputDate(p.license_issue_date as string | undefined),
    cdl_class: typeof p.cdl_class === "string" ? p.cdl_class : "",
    endorsements: typeof p.endorsements === "string" ? p.endorsements : "",
    restrictions: typeof p.restrictions === "string" ? p.restrictions : "",
    conditions: typeof p.conditions === "string" ? p.conditions : "",
  };
}

function diffReviewPatch(
  baseline: PersonApplicationReviewPatchPayload,
  edited: PersonApplicationReviewPatchPayload,
): PersonApplicationReviewPatchPayload {
  const out: PersonApplicationReviewPatchPayload = {};
  (Object.keys(edited) as (keyof PersonApplicationReviewPatchPayload)[]).forEach((k) => {
    const prev = baseline[k];
    const cur = edited[k];
    if (String(prev ?? "") !== String(cur ?? "")) {
      (out as Record<string, unknown>)[k as string] = cur;
    }
  });
  return out;
}

const C = {
  bg:      "var(--trk-bg)",
  surface: "var(--trk-surface)",
  surf2:   "var(--trk-surface-2)",
  border:  "var(--trk-border)",
  accent:  "var(--trk-heading)",
  red:     "var(--trk-danger)",
  green:   "var(--trk-success)",
  text:    "var(--trk-text)",
  muted:   "var(--trk-text-muted)",
  muted2:  "var(--trk-border-strong)",
};

const STATUS_CFG: Record<string, { label: string; color: string; glow: string }> = {
  DRAFT: { label: "Draft", color: "var(--trk-text-muted)", glow: "rgba(148,163,184,0.15)" },
  SUBMITTED: { label: "Submitted", color: C.accent, glow: "rgba(245,166,35,0.2)" },
  APPROVED: { label: "Approved", color: C.green, glow: "rgba(46,204,113,0.2)" },
  REJECTED: { label: "Rejected", color: C.red, glow: "rgba(232,56,13,0.2)" },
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

/** Document slots the applicant of this role was asked for (same role config as the application page). Without a
 * config (older server) the DRIVER list, as before. Photo-ID slots only when the applicant used the photo-ID path. */
function docMetaFor(rc: ApplicantApplication["role_config"], noLicence: boolean): Record<string, { label: string; icon: string; required: boolean }> {
  if (!rc) return DOC_META;
  const out: Record<string, { label: string; icon: string; required: boolean }> = {};
  for (const d of rc.documents) out[d.key] = { label: d.label, icon: d.icon || "📄", required: d.required };
  if (rc.no_licence_option && noLicence) {
    out.photo_id_front = { label: "Photo ID — front", icon: "🪪", required: false };
    out.photo_id_back = { label: "Photo ID — back", icon: "🪪", required: false };
  }
  return out;
}

function docSlotStatus(meta?: IntakeDocMeta): "missing" | "requested" | "uploaded" | "accepted" {
  if (!meta) return "missing";
  if (meta.workflow_status === "accepted" || meta.accepted_at) return "accepted";
  if (meta.storage_key || meta.file_id) return "uploaded";
  if (meta.requested_at) return "requested";
  return "missing";
}

const fmt = (v?: string | null) => (v && String(v).trim() ? v : "—");

function fmtDate(v?: string | null) {
  if (!v) return "—";
  try {
    return new Date(v).toLocaleDateString("en-CA", { year: "numeric", month: "short", day: "numeric" });
  } catch {
    return v;
  }
}

function fmtDT(v?: string | null) {
  if (!v) return "—";
  try {
    return new Date(v).toLocaleString("en-CA", {
      year: "numeric",
      month: "short",
      day: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  } catch {
    return v;
  }
}

function yesNoTag(v?: string) {
  if (v === "yes") return <Tag label="Yes" variant="red" />;
  if (v === "no") return <Tag label="No" variant="green" />;
  return "—";
}

function maskTaxLast4(digits?: string | null) {
  if (!digits || !String(digits).trim()) return "—";
  const d = String(digits).replace(/\D/g, "");
  if (d.length < 4) return `•••-••-${d}`;
  return `•••-••-${d.slice(-4)}`;
}

function adminSsnDisplay(application: ApplicantApplication, p: IntakePayload) {
  const fromApp = application.tax_id_last4;
  if (fromApp) return maskTaxLast4(fromApp);
  const fromIntake = typeof p.tax_id_last4 === "string" ? p.tax_id_last4 : undefined;
  if (fromIntake) return maskTaxLast4(fromIntake);
  return maskTaxLast4(p.ssn);
}

function StatusBadge({ status }: { status: string }) {
  const cfg = STATUS_CFG[status] ?? STATUS_CFG.DRAFT;
  return (
    <span style={{
      display: "inline-flex",
      alignItems: "center",
      gap: 6,
      padding: "4px 14px",
      borderRadius: 999,
      background: `${cfg.color}18`,
      border: `1px solid ${cfg.color}44`,
      color: cfg.color,
      fontSize: 11,
      fontWeight: 700,
      letterSpacing: "0.1em",
      textTransform: "uppercase",
      fontFamily: "'Bebas Neue', sans-serif",
    }}>
      <span style={{ width: 6, height: 6, borderRadius: "50%", background: cfg.color, boxShadow: `0 0 6px ${cfg.color}` }} />
      {cfg.label}
    </span>
  );
}

function DriverSetupTabBtn({
  active,
  children,
  onClick,
}: {
  active: boolean;
  children: ReactNode;
  onClick: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      style={{
        fontFamily: "'Bebas Neue', sans-serif",
        fontSize: 15,
        letterSpacing: 1.5,
        padding: "8px 16px",
        borderRadius: 6,
        border: "none",
        cursor: "pointer",
        background: active ? "rgba(245,158,11,0.15)" : C.surf2,
        color: active ? C.accent : C.muted,
        whiteSpace: "nowrap",
      }}
    >
      {children}
    </button>
  );
}

function Tag({ label, variant = "default" }: { label: string; variant?: "default" | "green" | "red" | "orange" }) {
  const map = {
    default: { bg: C.surf2, color: C.muted, border: C.border },
    green: { bg: "rgba(46,204,113,0.1)", color: C.green, border: "rgba(46,204,113,0.35)" },
    red: { bg: "rgba(232,56,13,0.1)", color: C.red, border: "rgba(232,56,13,0.35)" },
    orange: { bg: "rgba(245,166,35,0.1)", color: C.accent, border: "rgba(245,166,35,0.35)" },
  };
  const s = map[variant];
  return (
    <span style={{
      display: "inline-block",
      padding: "2px 9px",
      borderRadius: 5,
      background: s.bg,
      color: s.color,
      border: `1px solid ${s.border}`,
      fontSize: 10,
      fontWeight: 700,
      letterSpacing: "0.08em",
      textTransform: "uppercase",
    }}>{label}</span>
  );
}

function Field({ label, value, mono = false, wide = false }: {
  label: string;
  value?: ReactNode;
  mono?: boolean;
  wide?: boolean;
}) {
  const empty = !value || value === "—";
  return (
    <div style={{ gridColumn: wide ? "1/-1" : undefined }}>
      <div style={{ fontSize: 10, fontWeight: 700, color: C.muted, textTransform: "uppercase", letterSpacing: 1.5, marginBottom: 4 }}>
        {label}
      </div>
      <div style={{
        fontSize: 14,
        color: empty ? C.muted2 : C.text,
        fontFamily: mono ? "'Courier New', monospace" : undefined,
        fontWeight: mono ? 600 : 400,
        lineHeight: 1.45,
        overflowWrap: "anywhere",
      }}>
        {empty ? "—" : value}
      </div>
    </div>
  );
}

function Grid({ children }: { children: ReactNode }) {
  return <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(170px, 1fr))", gap: "14px 22px" }}>{children}</div>;
}

function Divider() {
  return <div style={{ height: 1, background: C.border, margin: "14px 0" }} />;
}

function SectionLabel({ children }: { children: ReactNode }) {
  return (
    <div style={{
      fontFamily: "'Bebas Neue', sans-serif",
      fontSize: 13,
      letterSpacing: 2,
      color: C.accent,
      display: "flex",
      alignItems: "center",
      gap: 8,
      marginBottom: 12,
    }}>
      <span style={{ width: 3, height: 14, background: C.accent, borderRadius: 2, display: "inline-block" }} />
      {children}
    </div>
  );
}

function Panel({ title, icon, children, defaultOpen = false, headerRight }: {
  title: string;
  icon: string;
  children: ReactNode;
  defaultOpen?: boolean;
  headerRight?: ReactNode;
}) {
  const [open, setOpen] = useState(defaultOpen);
  return (
    <div style={{ background: C.surface, border: `1px solid ${C.border}`, borderRadius: 12, overflow: "hidden", marginBottom: 12 }}>
      <div
        style={{
          display: "flex",
          alignItems: "stretch",
          borderBottom: open ? `1px solid ${C.border}` : "none",
        }}
      >
        <button
          type="button"
          onClick={() => setOpen((o) => !o)}
          style={{
            flex: 1,
            minWidth: 0,
            background: "none",
            border: "none",
            cursor: "pointer",
            padding: "0 26px",
            height: 60,
            color: "inherit",
            display: "flex",
            alignItems: "center",
            gap: 12,
          }}
        >
          <span style={{ fontSize: 18, width: 20, textAlign: "center" }}>{icon}</span>
          <span style={{ flex: 1, textAlign: "left", fontFamily: "'Bebas Neue', sans-serif", fontSize: 20, letterSpacing: "0.08em", color: C.text }}>
            {title}
          </span>
          <span style={{ color: C.muted, fontSize: 13, transform: open ? "rotate(180deg)" : "none", transition: "transform 0.2s" }}>▼</span>
        </button>
        {headerRight ? (
          <div
            style={{ display: "flex", alignItems: "center", paddingRight: 26, flexShrink: 0 }}
            onClick={(e) => e.stopPropagation()}
            onKeyDown={(e) => e.stopPropagation()}
          >
            {headerRight}
          </div>
        ) : null}
      </div>
      {open && <div style={{ padding: "18px 26px 22px" }}>{children}</div>}
    </div>
  );
}

function Btn({
  label,
  variant,
  onClick,
  disabled,
  loading,
  title,
}: {
  label: ReactNode;
  variant: "approve" | "reject" | "ghost";
  onClick: () => void;
  disabled?: boolean;
  loading?: boolean;
  title?: string;
}) {
  const s = {
    approve: { background: C.green, color: "#06140f", border: "none" },
    reject: { background: "transparent", color: C.red, border: "none" },
    ghost: { background: "transparent", color: C.muted, border: `1px solid ${C.border}` },
  }[variant];

  return (
    <button
      type="button"
      title={title}
      onClick={onClick}
      disabled={disabled || loading}
      style={{
        ...s,
        padding: "12px",
        borderRadius: 6,
        fontFamily: "'Bebas Neue', sans-serif",
        fontSize: 18,
        letterSpacing: 2,
        cursor: disabled ? "not-allowed" : "pointer",
        opacity: disabled ? 0.4 : 1,
        // Mockup ".approve.off": a button that cannot be pressed yet is grey, never green.
        ...(disabled && variant === "approve" ? { background: "#3A3F52", color: "#7A8299", opacity: 1 } : {}),
        display: "inline-flex",
        alignItems: "center",
        justifyContent: "center",
        gap: 6,
        transition: "opacity 0.15s",
        width: "100%",
        whiteSpace: "nowrap",
      }}
    >
      {loading ? "…" : label}
    </button>
  );
}

function DlViewCard({
  label,
  meta,
  applicationId,
  onView,
}: {
  label: string;
  meta: IntakeFileMeta;
  applicationId: number;
  onView: (applicationId: number, fileId: string, filename?: string) => void;
}) {
  const fileId = meta.enh_file_id || meta.file_id || meta.storage_key;
  const [thumbUrl, setThumbUrl] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(false);

  useEffect(() => {
    if (!fileId) return;
    let cancelled = false;
    setLoading(true);
    setError(false);
    getAdminApplicationFileUrl(applicationId, fileId)
      .then((url) => {
        if (cancelled) {
          URL.revokeObjectURL(url);
          return;
        }
        setThumbUrl(url);
        setLoading(false);
      })
      .catch(() => {
        if (!cancelled) {
          setError(true);
          setLoading(false);
        }
      });
    return () => {
      cancelled = true;
      setThumbUrl((prev) => {
        if (prev) URL.revokeObjectURL(prev);
        return null;
      });
    };
  }, [applicationId, fileId]);

  if (!fileId) return null;
  return (
    <div style={{ background: C.surf2, border: `1px solid ${C.border}`, borderRadius: 10, padding: "12px 16px", minWidth: 140 }}>
      <div style={{ fontSize: 12, fontWeight: 600, color: C.text, marginBottom: 6 }}>CDL {label}</div>
      <div
        style={{
          width: 140,
          height: 140,
          borderRadius: 8,
          background: C.bg,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          overflow: "hidden",
          marginBottom: 8,
          cursor: "pointer",
        }}
        onClick={() => onView(applicationId, fileId, meta.original_filename)}
      >
        {loading && <span style={{ fontSize: 10, color: C.muted }}>Loading…</span>}
        {error && <span style={{ fontSize: 10, color: C.red }}>Failed to load</span>}
        {thumbUrl && !loading && !error && (
          <img
            src={thumbUrl}
            alt={`CDL ${label}`}
            style={{ maxWidth: "100%", maxHeight: "100%", width: "auto", height: "auto", objectFit: "contain" }}
          />
        )}
      </div>
      <div style={{ fontSize: 10, color: C.muted, marginBottom: 6, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
        {meta.original_filename || "Uploaded"}
      </div>
      <button
        type="button"
        onClick={() => onView(applicationId, fileId, meta.original_filename)}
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

function DocsGrid({
  docs,
  applicationId,
  onViewFile,
  canAdminAct,
  onAdminUpload,
  onAcceptToggle,
  meta: docMeta = DOC_META,
}: {
  meta?: Record<string, { label: string; icon: string; required: boolean }>;
  docs?: Record<string, IntakeDocMeta>;
  applicationId: number;
  onViewFile: (applicationId: number, fileId: string, filename?: string) => void;
  canAdminAct: boolean;
  onAdminUpload: (docType: string, file: File) => Promise<void>;
  onAcceptToggle: (docType: string, accepted: boolean) => Promise<void>;
}) {
  const [uploadingKey, setUploadingKey] = useState<string | null>(null);
  const [acceptBusy, setAcceptBusy] = useState<string | null>(null);

  return (
    <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(200px, 1fr))", gap: 10 }}>
      {Object.entries(docMeta).map(([key, meta]) => {
        const slot = docs?.[key];
        const status = docSlotStatus(slot);
        const fileId = slot?.storage_key || slot?.file_id;
        const border =
          status === "accepted"
            ? `${C.green}88`
            : status === "uploaded"
              ? `${C.green}55`
              : status === "requested"
                ? `${C.accent}66`
                : C.border;
        const hasFile = Boolean(fileId);
        const statusTag = hasFile ? (
          status === "accepted" ? (
            <Tag label="Accepted" variant="green" />
          ) : status === "requested" ? (
            <Tag label="Requested" variant="orange" />
          ) : (
            <Tag label="Uploaded" variant="green" />
          )
        ) : meta.required ? (
          <Tag label="Required" variant="red" />
        ) : (
          <Tag label="Optional" />
        );
        return (
          <div
            key={key}
            style={{
              background: C.surf2,
              border: `1px solid ${border}`,
              borderRadius: 10,
              padding: "13px 15px",
              display: "flex",
              flexDirection: "column",
              gap: 10,
              minHeight: 132,
            }}
          >
            <div style={{ display: "flex", alignItems: "flex-start", gap: 11, flex: 1 }}>
              <span style={{ fontSize: 20, flexShrink: 0 }}>{meta.icon}</span>
              <div style={{ flex: 1, minWidth: 0 }}>
                <div style={{ fontSize: 12, fontWeight: 600, color: C.text, marginBottom: 6 }}>{meta.label}</div>
                <div style={{ display: "flex", gap: 5, flexWrap: "wrap", alignItems: "center" }}>{statusTag}</div>
              </div>
            </div>
            {fileId ? (
              <button
                type="button"
                onClick={() => onViewFile(applicationId, fileId, slot?.original_filename)}
                style={{
                  width: "100%",
                  marginTop: "auto",
                  fontSize: 12,
                  fontWeight: 600,
                  color: C.text,
                  background: `linear-gradient(135deg, rgba(245,166,35,0.22), rgba(245,166,35,0.08))`,
                  border: `1px solid ${C.accent}`,
                  borderRadius: 8,
                  cursor: "pointer",
                  padding: "9px 12px",
                  letterSpacing: "0.02em",
                }}
              >
                View document
              </button>
            ) : null}
            <div style={{ flex: 1, minWidth: 0, display: canAdminAct ? "block" : "none" }}>
              {canAdminAct && (
                <div style={{ marginTop: 10, display: "flex", flexDirection: "column", gap: 6 }}>
                  <label
                    style={{
                      fontSize: 10,
                      fontWeight: 700,
                      letterSpacing: "0.06em",
                      textTransform: "uppercase",
                      color: C.muted,
                      cursor: uploadingKey === key ? "wait" : "pointer",
                      border: `1px dashed ${C.border}`,
                      borderRadius: 6,
                      padding: "6px 8px",
                      textAlign: "center",
                    }}
                  >
                    <input
                      type="file"
                      accept=".pdf,application/pdf,.jpg,.jpeg,.png,.heic,.heif,.webp,image/jpeg,image/png,image/heic,image/heif,image/webp"
                      className="sr-only"
                      style={{ position: "absolute", width: 0, height: 0, opacity: 0 }}
                      disabled={uploadingKey === key}
                      onChange={async (e) => {
                        const f = e.target.files?.[0];
                        e.target.value = "";
                        if (!f) return;
                        setUploadingKey(key);
                        try {
                          await onAdminUpload(key, f);
                        } finally {
                          setUploadingKey(null);
                        }
                      }}
                    />
                    {uploadingKey === key ? "Uploading…" : "Admin upload"}
                  </label>
                  {status === "uploaded" && (
                    <button
                      type="button"
                      disabled={acceptBusy === key}
                      onClick={async () => {
                        setAcceptBusy(key);
                        try {
                          await onAcceptToggle(key, true);
                        } finally {
                          setAcceptBusy(null);
                        }
                      }}
                      style={{
                        fontSize: 10,
                        fontWeight: 700,
                        textTransform: "uppercase",
                        letterSpacing: "0.06em",
                        padding: "5px 8px",
                        borderRadius: 6,
                        border: `1px solid ${C.green}55`,
                        background: "rgba(46,204,113,0.12)",
                        color: C.green,
                        cursor: "pointer",
                      }}
                    >
                      Mark accepted
                    </button>
                  )}
                  {status === "accepted" && (
                    <button
                      type="button"
                      disabled={acceptBusy === key}
                      onClick={async () => {
                        setAcceptBusy(key);
                        try {
                          await onAcceptToggle(key, false);
                        } finally {
                          setAcceptBusy(null);
                        }
                      }}
                      style={{
                        fontSize: 10,
                        fontWeight: 700,
                        textTransform: "uppercase",
                        letterSpacing: "0.06em",
                        padding: "5px 8px",
                        borderRadius: 6,
                        border: `1px solid ${C.border}`,
                        background: "transparent",
                        color: C.muted,
                        cursor: "pointer",
                      }}
                    >
                      Clear acceptance
                    </button>
                  )}
                </div>
              )}
            </div>
          </div>
        );
      })}
    </div>
  );
}

function WorkCard({ e, i, rc }: { e: WorkHistoryEntry; i: number; rc?: ApplicantApplication["role_config"] }) {
  return (
    <div style={{ background: C.surf2, border: `1px solid ${C.border}`, borderRadius: 10, padding: "16px 18px", marginBottom: 10 }}>
      <div style={{ fontFamily: "'Bebas Neue', sans-serif", fontSize: 12, letterSpacing: 2, color: C.accent, marginBottom: 12 }}>
        Employer {i + 1}
      </div>
      <Grid>
        <Field label="Company" value={fmt(e.company_name)} />
        <Field label="Position" value={fmt(e.position_title)} />
        <Field label="Start Date" value={fmtDate(e.start_date)} />
        <Field label="End Date" value={fmtDate(e.end_date)} />
        <Field label="Reason for Leaving" value={fmt(e.reason_for_leaving)} />
        {!isHidden(rc, "job.equipment_operated") && <Field label="Equipment" value={fmt(e.equipment_operated)} />}
        <Field label="Supervisor" value={fmt(e.supervisor_name)} />
        <Field label="Contact Phone" value={fmt(formatPhone(e.supervisor_phone))} mono />
        <Field label={roleLabel(rc, "job_location_label", "City / State")} value={fmt(e.city_state)} />
        {!isHidden(rc, "job.subject_to_fmcsa") && <Field label="FMCSA Regulated" value={yesNoTag(e.subject_to_fmcsa)} />}
      </Grid>
    </div>
  );
}

function RefCard({ e, i }: { e: ReferenceEntry; i: number }) {
  return (
    <div style={{ background: C.surf2, border: `1px solid ${C.border}`, borderRadius: 10, padding: "16px 18px", marginBottom: 10 }}>
      <div style={{ fontFamily: "'Bebas Neue', sans-serif", fontSize: 12, letterSpacing: 2, color: C.accent, marginBottom: 12 }}>
        Reference {i + 1}
      </div>
      <Grid>
        <Field label="Name" value={fmt(e.full_name)} />
        <Field label="Relationship" value={fmt(e.relationship)} />
        <Field label="Company" value={fmt(e.company)} />
        <Field label="Phone" value={fmt(formatPhone(e.phone))} mono />
        <Field label="Email" value={fmt(e.email)} />
        <Field label="Known Duration" value={fmt(e.known_duration)} />
      </Grid>
    </div>
  );
}

export default function ApplicationOnboardingAdminDetailPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [application, setApplication] = useState<ApplicantApplication | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [actionLoading, setActionLoading] = useState(false);
  const [showReject, setShowReject] = useState(false);
  const [rejectReason, setRejectReason] = useState("");
  const rejectReasonRef = useRef<HTMLTextAreaElement | null>(null);
  // The reason box sits in the Review Flow panel, below the header REJECT button: bring it into view.
  useEffect(() => {
    if (showReject) {
      rejectReasonRef.current?.scrollIntoView({ behavior: "smooth", block: "center" });
      rejectReasonRef.current?.focus({ preventScroll: true });
    }
  }, [showReject]);
  const [actionNotice, setActionNotice] = useState<{ type: "success" | "error"; message: string } | null>(null);
  const [fileViewer, setFileViewer] = useState<{ url: string; title: string; isPdf: boolean; isImage: boolean } | null>(null);
  const [personSetupUiMode, setPersonSetupUiMode] = useState<"combined" | "segmented" | null>(null);
  const [reviewDraft, setReviewDraft] = useState<PersonApplicationReviewPatchPayload | null>(null);
  const [reviewBaseline, setReviewBaseline] = useState<PersonApplicationReviewPatchPayload | null>(null);
  const reviewDraftRef = useRef(reviewDraft);
  const reviewBaselineRef = useRef(reviewBaseline);
  reviewDraftRef.current = reviewDraft;
  reviewBaselineRef.current = reviewBaseline;
  const [reviewSaving, setReviewSaving] = useState(false);
  const [requestModalOpen, setRequestModalOpen] = useState(false);
  const [approveConfirmOpen, setApproveConfirmOpen] = useState(false);
  const [hiring, setHiring] = useState<HiringState | null>(null);
  const [requestDocSelection, setRequestDocSelection] = useState<Record<string, boolean>>({});
  const [requestSubject, setRequestSubject] = useState("");
  const [requestBody, setRequestBody] = useState("");
  const [requestSending, setRequestSending] = useState(false);
  const fromNewHire = useSearchParams()[0].get("from") === "new-hire";
  const [pageTab, setPageTab] = useState<"application" | "configure">("application");
  const [approveReadiness, setApproveReadiness] = useState<CombinedDriverApproveReadiness | null>(null);
  /** Employment type picked in the Employment card; locks the same field in Driver Setup. */
  const [setupEmploymentType, setSetupEmploymentType] = useState<string | null>(null);
  const [onboardingCompleteLoading, setOnboardingCompleteLoading] = useState(false);
  const [readinessNonce, setReadinessNonce] = useState(0);
  const hiringKey = application ? `${application.id}:${application.status}:${application.requested_role_code}:${application.current_workflow_lane}` : "";
  useEffect(() => {
    const id = Number(hiringKey.split(":")[0]);
    if (!id) return;
    let cancelled = false;
    void getHiringState(id).then((h) => { if (!cancelled) setHiring(h); }).catch(() => { if (!cancelled) setHiring(null); });
    return () => { cancelled = true; };
  }, [hiringKey]);
  const bumpApproveReadiness = useCallback(() => setReadinessNonce((n) => n + 1), []);

  useEffect(() => {
    const load = async () => {
      if (!id) return;
      setLoading(true);
      setError(null);
      try {
        const [data, co] = await Promise.all([
          getPersonApplicationForAdmin(Number(id)),
          getCompanyProfile().catch(() => null),
        ]);
        setApplication(data);
        const raw = co?.person_setup_ui_mode;
        if (raw === "combined" || raw === "segmented") {
          setPersonSetupUiMode(raw);
        } else {
          setPersonSetupUiMode("combined");
        }
      } catch (err: any) {
        setError(err?.message || "Unable to load application.");
      } finally {
        setLoading(false);
      }
    };
    void load();
  }, [id]);

  /** SUBMITTED + no prior engagement → mark reviewed so the admin queue shows Processing (not Submitted). */
  useEffect(() => {
    if (!application?.id) return;
    if (application.status !== "SUBMITTED") return;
    if (application.reviewed_at) return;
    let cancelled = false;
    void (async () => {
      try {
        const next = await markAdminReviewEngaged(application.id);
        if (!cancelled) setApplication(next);
      } catch {
        /* non-fatal */
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [application?.id, application?.status, application?.reviewed_at]);

  useEffect(() => {
    if (!application) {
      setReviewDraft(null);
      setReviewBaseline(null);
      return;
    }
    if (application.status !== "SUBMITTED" && application.status !== "APPROVED") {
      setReviewDraft(null);
      setReviewBaseline(null);
      return;
    }
    const pending = diffReviewPatch(
      reviewBaselineRef.current ?? ({} as PersonApplicationReviewPatchPayload),
      reviewDraftRef.current ?? ({} as PersonApplicationReviewPatchPayload),
    );
    if (Object.keys(pending).length > 0) {
      return;
    }
    const d = buildReviewDraft(application);
    setReviewDraft(d);
    setReviewBaseline(d);
  }, [application]);

  useEffect(() => {
    setPageTab("application");
  }, [application?.id]);

  useEffect(() => {
    if (!application || personSetupUiMode !== "combined") {
      setApproveReadiness(null);
      return;
    }
    if (application.status !== "SUBMITTED") {
      setApproveReadiness(null);
      return;
    }
    let cancelled = false;
    void getCombinedDriverApproveReadiness(application.id).then((r) => {
      if (!cancelled) setApproveReadiness(r);
    });
    return () => {
      cancelled = true;
    };
  }, [
    application?.id,
    application?.status,
    application?.person_id,
    application?.application_type,
    application?.requested_role_code,
    personSetupUiMode,
    readinessNonce,
  ]);

  const base: CSSProperties = {
    minHeight: "100vh",
    background: C.bg,
    color: C.text,
    fontFamily: '-apple-system, BlinkMacSystemFont, "Segoe UI", Arial, sans-serif',
    fontSize: 14,
    lineHeight: 1.45,
    backgroundImage: "linear-gradient(rgba(255,255,255,.025) 1px,transparent 1px),linear-gradient(90deg,rgba(255,255,255,.025) 1px,transparent 1px)",
    backgroundSize: "76px 76px",
  };

  if (loading) {
    return <div style={{ ...base, display: "flex", alignItems: "center", justifyContent: "center" }}><span style={{ color: C.muted }}>Loading…</span></div>;
  }

  if (error || !application) {
    return (
      <div style={{ ...base, display: "flex", alignItems: "center", justifyContent: "center" }}>
        <div style={{ textAlign: "center" }}>
          <div style={{ fontSize: 40, marginBottom: 12 }}>⚠️</div>
          <div style={{ color: C.red, fontSize: 14 }}>{error ?? "Not found"}</div>
          <button
            onClick={() => navigate("/operations/application-onboarding-review")}
            style={{ marginTop: 16, color: C.accent, background: "none", border: "none", cursor: "pointer", fontSize: 13 }}
          >
            ← Back
          </button>
        </div>
      </div>
    );
  }

  const p = (application.intake_payload || {}) as IntakePayload;
  const cfg = STATUS_CFG[application.status] ?? STATUS_CFG.DRAFT;
  const isSubmitted = application.status === "SUBMITTED";
  const intakeMutable = isSubmitted;
  const isOwnerOperator = application.application_type === "OWNER_OPERATOR";
  const rc = application.role_config ?? null;
  // Which page layout: the role config says (full application = DRIVER, OWNER_OPERATOR, DISPATCHER); no config = as before.
  const isDriver = rc ? rc.form === "full" : isOwnerOperator || (application.application_type || "DRIVER") === "DRIVER";
  const noLicence = !!rc?.no_licence_option && (p as Record<string, unknown>).no_drivers_licence === "yes";
  const docMetaView = docMetaFor(rc, noLicence);
  const requestedRole = (application.requested_role_code || "DRIVER").trim().toUpperCase();
  const tenantCombined = personSetupUiMode === "combined";
  // Segmented: the hiring admin already approved (screened); the application waits for HR in People -> New hire.
  const waitingForHr = personSetupUiMode === "segmented" && isSubmitted && application.current_workflow_lane === "hr_payroll";
  const isDriverDriverSetup = isDriver && requestedRole === "DRIVER";
  /** Combined tenant: setup tabs/cards on this page (not gated on SUBMITTED vs APPROVED). Segmented: hidden entirely. */
  const showCombinedSetupChrome =
    (tenantCombined || waitingForHr) &&
    application.status !== "REJECTED" &&
    (application.status === "SUBMITTED" || application.status === "APPROVED");
  const showDriverSetupTabs = showCombinedSetupChrome;
  // Before approval the setup is saved on the application (JSON); after approval it is edited in People.
  const driverConfigurationEditable = showCombinedSetupChrome && application.status === "SUBMITTED" && application.person_id == null;
  const reviewWorkspaceOpen =
    !!reviewDraft && (application.status === "SUBMITTED" || application.status === "APPROVED");
  const waitingForHrNow = waitingForHr;
  const stageNo = hiring?.stage ?? 1;
  const finalStep = stageNo >= 3;
  const finalBlocked = finalStep && (!hiring || hiring.missing.length > 0);
  const mainLabel = finalStep ? "FINAL APPROVE — HIRED" : stageNo === 2 ? "APPROVE APPLICATION" : "RECOMMEND";
  const stageLabel = ["", "RECEIVED", "SCREENING COMPLETED — RECOMMENDED", "APPLICATION APPROVED — DRAFT", "OFFER PREPARED", "OFFER SENT — WAITING FOR SIGNATURE", "OFFER SIGNED"][stageNo] ?? "";
  const approveCombinedBlocked =
    Boolean(
      isSubmitted &&
        tenantCombined &&
        approveReadiness?.applies &&
        !approveReadiness.ready,
    );
  const showMarkOnboardingComplete =
    application.status === "APPROVED" &&
    tenantCombined &&
    (application.setup_status ?? "") !== "complete";
  const ri: CSSProperties = {
    padding: "8px 10px",
    borderRadius: 8,
    border: `1px solid ${C.border}`,
    background: C.surf2,
    color: C.text,
    fontSize: 13,
  };

  function apiDetailErrorMessage(err: unknown, fallback: string): string {
    if (!(err instanceof Error) || !err.message?.trim()) {
      return fallback;
    }
    try {
      const parsed = JSON.parse(err.message) as { detail?: string | { code?: string; message?: string } };
      const d = parsed.detail;
      if (typeof d === "string" && d.trim()) return d;
      if (d && typeof d === "object" && typeof d.message === "string" && d.message.trim()) {
        return d.message;
      }
    } catch {
      /* raw text */
    }
    const raw = err.message.trim();
    return raw.length <= 220 ? raw : fallback;
  }

  const showNotice = (type: "success" | "error", message: string) => {
    setActionNotice({ type, message });
    window.setTimeout(() => {
      setActionNotice((current) => (current?.message === message ? null : current));
    }, 3500);
  };

  const persistReviewCorrections = async (patch: PersonApplicationReviewPatchPayload) => {
    if (!application || Object.keys(patch).length === 0) return application;
    const next = await patchPersonApplicationReviewFields(application.id, patch);
    const d = buildReviewDraft(next);
    setReviewDraft(d);
    setReviewBaseline(d);
    setApplication(next);
    return next;
  };

  const saveReviewCorrections = async () => {
    if (!application || !reviewDraft || !reviewBaseline) return;
    const patch = diffReviewPatch(reviewBaseline, reviewDraft);
    if (Object.keys(patch).length === 0) {
      showNotice("error", "No changes to save.");
      return;
    }
    setReviewSaving(true);
    try {
      await persistReviewCorrections(patch);
      showNotice("success", "Corrections saved.");
    } catch (err: unknown) {
      showNotice("error", apiDetailErrorMessage(err, "Save failed."));
    } finally {
      setReviewSaving(false);
    }
  };

  const handleViewFile = async (appId: number, fileId: string, filename?: string) => {
    try {
      const url = await getAdminApplicationFileUrl(appId, fileId);
      const lower = (filename || "").toLowerCase();
      const isPdf = lower.endsWith(".pdf");
      const isImage = /\.(jpg|jpeg|png|gif|webp)$/i.test(filename || "");
      setFileViewer({ url, title: filename || "Document", isPdf, isImage });
    } catch {
      showNotice("error", "Could not load file");
    }
  };

  const closeFileViewer = () => {
    if (fileViewer?.url) URL.revokeObjectURL(fileViewer.url);
    setFileViewer(null);
  };

  const advanceStage = async () => {
    if (!application || !hiring || actionLoading) return;
    setActionLoading(true);
    setActionNotice(null);
    try {
      if (hiring.stage === 1 && personSetupUiMode === "segmented") {
        // Segmented: the hiring admin's recommendation also hands the application to HR.
        setApplication(await approvePersonApplicationForAdmin(application.id));
        setHiring(await getHiringState(application.id));
      } else {
        const call = hiring.stage === 1 ? recommendApplication : approveApplicationAsDraft;
        setHiring(await call(application.id));
      }
    } catch (err: unknown) {
      showNotice("error", apiDetailErrorMessage(err, "Unable to continue."));
    } finally {
      setActionLoading(false);
    }
  };

  const approve = async () => {
    if (!application || actionLoading) return;
    setActionLoading(true);
    setActionNotice(null);
    try {
      if (reviewDraft && reviewBaseline) {
        const pending = diffReviewPatch(reviewBaseline, reviewDraft);
        if (Object.keys(pending).length > 0) {
          await persistReviewCorrections(pending);
        }
      }
      const next = waitingForHrNow
        ? await hrApprovePersonApplicationForAdmin(application.id)
        : await approvePersonApplicationForAdmin(application.id);
      setApproveConfirmOpen(false);
      setApplication(next);
      setApproveReadiness(null);
      setShowReject(false);
      setRejectReason("");
      showNotice("success", "Application approved.");
    } catch (err: unknown) {
      setApproveConfirmOpen(false);
      showNotice("error", apiDetailErrorMessage(err, "Unable to approve application."));
    } finally {
      setActionLoading(false);
    }
  };

  const markOnboardingComplete = async () => {
    if (!application) return;
    setOnboardingCompleteLoading(true);
    setActionNotice(null);
    try {
      const next = await completePersonApplicationOnboarding(application.id);
      setApplication(next);
      showNotice("success", "Onboarding marked complete.");
    } catch (err: unknown) {
      showNotice("error", err instanceof Error ? err.message : "Could not complete onboarding.");
    } finally {
      setOnboardingCompleteLoading(false);
    }
  };

  const reject = async () => {
    if (!application) return;
    setActionLoading(true);
    setActionNotice(null);
    try {
      const next = await rejectPersonApplicationForAdmin(application.id, { rejection_reason: rejectReason.trim() });
      setApplication(next);
      setShowReject(false);
      setRejectReason("");
      showNotice("success", "Application rejected.");
    } catch (err: any) {
      showNotice("error", err?.message || "Unable to reject application.");
    } finally {
      setActionLoading(false);
    }
  };

  const reloadApplication = async () => {
    if (!id) return;
    const data = await getPersonApplicationForAdmin(Number(id));
    setApplication(data);
  };

  const openRequestDocumentsModal = () => {
    if (!application) return;
    const docs = ((application.intake_payload || {}) as IntakePayload).documents;
    const sel: Record<string, boolean> = {};
    for (const key of Object.keys(docMetaView)) {
      const dm = docMetaView[key];
      const st = docSlotStatus(docs?.[key]);
      sel[key] = !!(dm?.required && st !== "uploaded" && st !== "accepted");
    }
    setRequestDocSelection(sel);
    setRequestSubject("Documents needed for your application");
    setRequestBody(
      "Hello,\n\nWe need you to upload some documents so we can continue processing your application. When you are finished, resubmit from the onboarding page using the link below.\n\nThank you,",
    );
    setRequestModalOpen(true);
  };

  const sendDocumentRequest = async () => {
    if (!application) return;
    const doc_types = Object.entries(requestDocSelection).filter(([, v]) => v).map(([k]) => k);
    if (doc_types.length === 0) {
      showNotice("error", "Select at least one document type.");
      return;
    }
    setRequestSending(true);
    try {
      const res = await requestPersonApplicationDocuments(application.id, {
        doc_types,
        subject: requestSubject.trim(),
        body: requestBody.trim(),
      });
      setRequestModalOpen(false);
      await reloadApplication();
      if (res.email_sent) {
        showNotice("success", "Request sent and applicant link updated.");
      } else {
        showNotice("error", res.email_error || "Token updated but email was not sent.");
      }
    } catch (err: unknown) {
      showNotice("error", err instanceof Error ? err.message : "Request failed.");
    } finally {
      setRequestSending(false);
    }
  };

  return (
    <div style={base}>
      <style>{`@import url('https://fonts.googleapis.com/css2?family=Bebas+Neue&family=DM+Sans:wght@300;400;500;600&display=swap');`}</style>

      {actionNotice && (
        <div
          style={{
            position: "fixed",
            top: 20,
            right: 20,
            zIndex: 2000,
            background: actionNotice.type === "success" ? C.green : C.red,
            color: "#000",
            padding: "10px 18px",
            borderRadius: 8,
            fontSize: 13,
            fontWeight: 700,
            boxShadow: "0 4px 24px rgba(0,0,0,0.5)",
          }}
        >
          {actionNotice.message}
        </div>
      )}

      {fileViewer && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="File preview"
          style={{
            position: "fixed",
            inset: 0,
            zIndex: 3000,
            background: "rgba(0,0,0,0.9)",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            padding: 24,
          }}
          onClick={closeFileViewer}
        >
          <div
            style={{
              background: C.surface,
              borderRadius: 12,
              maxWidth: "95vw",
              maxHeight: "95vh",
              overflow: "auto",
              position: "relative",
              boxShadow: "0 8px 48px rgba(0,0,0,0.6)",
            }}
            onClick={(e) => e.stopPropagation()}
          >
            <button
              type="button"
              onClick={closeFileViewer}
              aria-label="Close"
              style={{
                position: "absolute",
                top: 12,
                right: 12,
                width: 36,
                height: 36,
                borderRadius: 8,
                border: `1px solid ${C.border}`,
                background: C.surf2,
                color: C.text,
                fontSize: 18,
                cursor: "pointer",
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                zIndex: 1,
              }}
            >
              ✕
            </button>
            <div style={{ padding: "48px 24px 24px" }}>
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

      {approveConfirmOpen && application && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Confirm approval"
          data-testid="approve-confirm-dialog"
          style={{
            position: "fixed",
            inset: 0,
            zIndex: 2900,
            background: "rgba(0,0,0,0.85)",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            padding: 20,
          }}
          onClick={() => { if (!actionLoading) setApproveConfirmOpen(false); }}
        >
          <div
            style={{
              background: C.surface,
              border: `1px solid ${C.border}`,
              borderRadius: 12,
              maxWidth: 520,
              width: "100%",
              padding: "20px 22px",
            }}
            onClick={(e) => e.stopPropagation()}
          >
            <div style={{ fontFamily: "'Bebas Neue', sans-serif", fontSize: 18, letterSpacing: 2, color: C.accent, marginBottom: 12 }}>
              Final approval — hire this person?
            </div>
            <div style={{ fontSize: 13, color: C.text, lineHeight: 1.6, marginBottom: 18 }}>
              Approving hires this person: their People record is created with an Employee ID and the agreed pay terms. No email is sent and the application link stops working. Hired does not mean ready to work.
            </div>
            <div style={{ display: "flex", gap: 10, justifyContent: "flex-end" }}>
              <button
                type="button"
                onClick={() => setApproveConfirmOpen(false)}
                disabled={actionLoading}
                style={{ padding: "10px 18px", borderRadius: 8, border: `1px solid ${C.border}`, background: "transparent", color: C.muted, cursor: "pointer" }}
              >
                Cancel
              </button>
              <button
                type="button"
                data-testid="approve-confirm-button"
                onClick={() => void approve()}
                disabled={actionLoading}
                style={{ padding: "10px 18px", borderRadius: 8, border: "none", background: C.green, color: "#000", fontWeight: 700, cursor: actionLoading ? "default" : "pointer" }}
              >
                {actionLoading ? "Approving..." : "Approve"}
              </button>
            </div>
          </div>
        </div>
      )}

      {requestModalOpen && application && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Request documents"
          style={{
            position: "fixed",
            inset: 0,
            zIndex: 2900,
            background: "rgba(0,0,0,0.85)",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            padding: 20,
          }}
          onClick={() => setRequestModalOpen(false)}
        >
          <div
            style={{
              background: C.surface,
              border: `1px solid ${C.border}`,
              borderRadius: 12,
              maxWidth: 520,
              width: "100%",
              maxHeight: "90vh",
              overflow: "auto",
              padding: "20px 22px",
            }}
            onClick={(e) => e.stopPropagation()}
          >
            <div style={{ fontFamily: "'Bebas Neue', sans-serif", fontSize: 18, letterSpacing: 2, color: C.accent, marginBottom: 12 }}>
              Request documents
            </div>
            <div style={{ fontSize: 12, color: C.muted, marginBottom: 16, lineHeight: 1.5 }}>
              One combined email. Required items that still need follow-up are preselected; add optional items as needed.
              A new applicant link is issued when you send (previous links stop working).
            </div>
            <div style={{ display: "flex", flexDirection: "column", gap: 8, marginBottom: 16 }}>
              {Object.entries(docMetaView).map(([key, dm]) => (
                <label key={key} style={{ display: "flex", alignItems: "flex-start", gap: 10, cursor: "pointer", fontSize: 13, color: C.text }}>
                  <input
                    type="checkbox"
                    checked={!!requestDocSelection[key]}
                    onChange={(e) =>
                      setRequestDocSelection((prev) => ({ ...prev, [key]: e.target.checked }))
                    }
                  />
                  <span>
                    <strong>{dm.label}</strong>
                    {dm.required ? <span style={{ color: C.red, fontSize: 10, marginLeft: 6 }}>REQUIRED</span> : null}
                  </span>
                </label>
              ))}
            </div>
            <div style={{ marginBottom: 10 }}>
              <div style={{ fontSize: 10, fontWeight: 700, color: C.muted, textTransform: "uppercase", marginBottom: 4 }}>Email subject</div>
              <input
                value={requestSubject}
                onChange={(e) => setRequestSubject(e.target.value)}
                style={{ ...ri, width: "100%", boxSizing: "border-box" }}
              />
            </div>
            <div style={{ marginBottom: 16 }}>
              <div style={{ fontSize: 10, fontWeight: 700, color: C.muted, textTransform: "uppercase", marginBottom: 4 }}>Email body</div>
              <textarea
                value={requestBody}
                onChange={(e) => setRequestBody(e.target.value)}
                rows={8}
                style={{
                  width: "100%",
                  boxSizing: "border-box",
                  ...ri,
                  resize: "vertical",
                  minHeight: 140,
                }}
              />
            </div>
            <div style={{ display: "flex", gap: 10, justifyContent: "flex-end" }}>
              <button
                type="button"
                onClick={() => setRequestModalOpen(false)}
                style={{
                  padding: "10px 18px",
                  borderRadius: 8,
                  border: `1px solid ${C.border}`,
                  background: "transparent",
                  color: C.muted,
                  cursor: "pointer",
                }}
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={() => void sendDocumentRequest()}
                disabled={requestSending}
                style={{
                  padding: "10px 18px",
                  borderRadius: 8,
                  border: "none",
                  background: C.accent,
                  color: "#000",
                  fontWeight: 700,
                  cursor: requestSending ? "wait" : "pointer",
                }}
              >
                {requestSending ? "Sending…" : "Send email"}
              </button>
            </div>
          </div>
        </div>
      )}

      <div style={{ margin: "30px 4px 0", background: C.surface, borderBottom: `2px solid ${C.accent}`, position: "sticky", top: 0, zIndex: 100 }}>
        <div style={{ maxWidth: 1300, margin: "0 auto", padding: "0 24px 0 250px", height: 78, display: "flex", alignItems: "center", gap: 18 }}>
          <button
            onClick={() => navigate(fromNewHire ? PEOPLE_DIR.newHires : "/operations/application-onboarding-review")}
            style={{ background: "none", border: "none", cursor: "pointer", color: C.muted, fontSize: 14, display: "flex", alignItems: "center", gap: 4, padding: "6px 0", flexShrink: 0 }}
          >
            ← Back
          </button>
          <div style={{ fontFamily: "'Bebas Neue', sans-serif", fontSize: 28, letterSpacing: 3, color: C.accent, flexShrink: 0 }}>
            FLEETPRO
          </div>
          <div style={{ width: 1, height: 28, background: C.border }} />
          <div style={{ flex: 1, minWidth: 0, display: "flex", alignItems: "center", gap: 18, flexWrap: "wrap" }}>
            <DriverSetupTabBtn active={pageTab === "application"} onClick={() => setPageTab("application")}>
              {[application.first_name, p.middle_name, application.last_name].filter(Boolean).join(" ") || "Unnamed applicant"}
            </DriverSetupTabBtn>
            {application.status === "SUBMITTED" && stageLabel ? (
              <span style={{ fontFamily: "'Bebas Neue', sans-serif", letterSpacing: 1.5, fontSize: 14, color: C.accent }}>● {stageLabel}</span>
            ) : (
              <StatusBadge status={application.status} />
            )}
            {application.rehire_person_id != null && (
              <span
                style={{
                  fontSize: 10,
                  fontWeight: 700,
                  letterSpacing: 1.2,
                  textTransform: "uppercase",
                  color: "#c4b5fd",
                  border: "1px solid rgba(167, 139, 250, 0.35)",
                  background: "rgba(139, 92, 246, 0.12)",
                  borderRadius: 999,
                  padding: "3px 8px",
                }}
              >
                REHIRE
              </span>
            )}
            <span style={{ fontSize: 13, color: C.muted2 }}>{application.application_type || "DRIVER"}</span>
            <span style={{ fontSize: 13, color: C.muted2 }}>#{application.id}</span>
          </div>
          {waitingForHr && !fromNewHire && (
            <div style={{ fontSize: 12, color: C.muted, maxWidth: 260 }}>
              Approved by the hiring admin. Waiting for HR: People, New hire.
            </div>
          )}
          {isSubmitted && (
            <div style={{ display: "flex", gap: 18, width: 346, flexShrink: 0 }}>
              {!(waitingForHr && stageNo === 1) && <Btn
                label={mainLabel}
                variant="approve"
                onClick={() => {
                  if (!finalStep) void advanceStage();
                  else if (hiring?.approve_blocked) window.alert(hiring.approve_blocked);
                  else setApproveConfirmOpen(true);
                }}
                loading={actionLoading}
                disabled={!hiring || (finalBlocked && !hiring.approve_blocked)}
                title={finalBlocked ? hiring?.missing.join(" ") : undefined}
              />}
              <Btn label="REJECT" variant="reject" onClick={() => setShowReject((current) => !current)} disabled={actionLoading} />
            </div>
          )}
        </div>
      </div>

      <div style={{ maxWidth: 1290, margin: "30px auto 80px", paddingLeft: 20 }}>

        {pageTab === "application" && (
        <>
        {application.reopened_from_rejection_at && application.rejection_reason && application.status !== "REJECTED" && (
          <div style={{ background: "rgba(245,158,11,0.08)", border: "1px solid rgba(245,158,11,0.35)", borderRadius: 10, padding: "14px 18px", marginBottom: 16 }}>
            <div style={{ fontSize: 12, fontWeight: 700, textTransform: "uppercase", letterSpacing: 1, color: "#fbbf24", marginBottom: 6 }}>
              Previously rejected
            </div>
            <div style={{ fontSize: 13, color: C.text, lineHeight: 1.6 }}>— {application.rejection_reason}</div>
          </div>
        )}
        {application.status === "REJECTED" && application.rejection_reason && (
          <div style={{ background: "rgba(232,56,13,0.08)", border: `1px solid ${C.red}44`, borderRadius: 10, padding: "14px 18px", marginBottom: 16 }}>
            <div style={{ fontFamily: "'Bebas Neue', sans-serif", fontSize: 12, letterSpacing: 2, color: C.red, marginBottom: 4 }}>Rejection Reason</div>
            <div style={{ fontSize: 13, color: "var(--trk-danger)", lineHeight: 1.6 }}>{application.rejection_reason}</div>
          </div>
        )}

        <div style={{ display: "grid", gridTemplateColumns: "minmax(0, 860px) 400px", gap: 14, alignItems: "start" }}>
          <div>
            {reviewWorkspaceOpen && reviewDraft && (
              <Panel title="Admin · Review corrections" icon="✏️">
                <div style={{ fontSize: 12, color: C.muted2, lineHeight: 1.55, marginBottom: 14 }}>
                  Correct structured fields before or after approval. Uploaded files, agreements, work history, and
                  references stay as the applicant submitted them. A frozen snapshot is kept when the applicant first
                  submitted (or on first admin edit for older records); each save appends an audit entry.
                </div>
                <Grid>
                  <label style={{ display: "flex", flexDirection: "column", gap: 4 }}>
                    <span style={{ fontSize: 10, fontWeight: 700, color: C.muted, textTransform: "uppercase", letterSpacing: "0.1em" }}>First name</span>
                    <input value={reviewDraft.first_name ?? ""} onChange={(e) => setReviewDraft((d) => (d ? { ...d, first_name: e.target.value } : d))} style={ri} />
                  </label>
                  <label style={{ display: "flex", flexDirection: "column", gap: 4 }}>
                    <span style={{ fontSize: 10, fontWeight: 700, color: C.muted, textTransform: "uppercase", letterSpacing: "0.1em" }}>Last name</span>
                    <input value={reviewDraft.last_name ?? ""} onChange={(e) => setReviewDraft((d) => (d ? { ...d, last_name: e.target.value } : d))} style={ri} />
                  </label>
                  <label style={{ display: "flex", flexDirection: "column", gap: 4 }}>
                    <span style={{ fontSize: 10, fontWeight: 700, color: C.muted, textTransform: "uppercase", letterSpacing: "0.1em" }}>Phone</span>
                    <input value={reviewDraft.phone ?? ""} onChange={(e) => setReviewDraft((d) => (d ? { ...d, phone: e.target.value } : d))} style={ri} />
                  </label>
                  <label style={{ display: "flex", flexDirection: "column", gap: 4 }}>
                    <span style={{ fontSize: 10, fontWeight: 700, color: C.muted, textTransform: "uppercase", letterSpacing: "0.1em" }}>Email</span>
                    <input value={reviewDraft.email ?? ""} onChange={(e) => setReviewDraft((d) => (d ? { ...d, email: e.target.value } : d))} style={ri} />
                    <span style={{ fontSize: 11, color: C.muted2, lineHeight: 1.45 }}>
                      Must be unique in your company (not already on another person). Use Save corrections or Approve — unsaved edits are saved automatically on approve.
                    </span>
                  </label>
                  <label style={{ display: "flex", flexDirection: "column", gap: 4, gridColumn: "1 / -1" }}>
                    <span style={{ fontSize: 10, fontWeight: 700, color: C.muted, textTransform: "uppercase", letterSpacing: "0.1em" }}>Street</span>
                    <input value={reviewDraft.address_street ?? ""} onChange={(e) => setReviewDraft((d) => (d ? { ...d, address_street: e.target.value } : d))} style={ri} />
                  </label>
                  <label style={{ display: "flex", flexDirection: "column", gap: 4 }}>
                    <span style={{ fontSize: 10, fontWeight: 700, color: C.muted, textTransform: "uppercase", letterSpacing: "0.1em" }}>City</span>
                    <input value={reviewDraft.address_city ?? ""} onChange={(e) => setReviewDraft((d) => (d ? { ...d, address_city: e.target.value } : d))} style={ri} />
                  </label>
                  <label style={{ display: "flex", flexDirection: "column", gap: 4 }}>
                    <span style={{ fontSize: 10, fontWeight: 700, color: C.muted, textTransform: "uppercase", letterSpacing: "0.1em" }}>Province / state</span>
                    <input value={reviewDraft.address_region ?? ""} onChange={(e) => setReviewDraft((d) => (d ? { ...d, address_region: e.target.value } : d))} style={ri} />
                  </label>
                  <label style={{ display: "flex", flexDirection: "column", gap: 4 }}>
                    <span style={{ fontSize: 10, fontWeight: 700, color: C.muted, textTransform: "uppercase", letterSpacing: "0.1em" }}>Postal</span>
                    <input value={reviewDraft.address_postal ?? ""} onChange={(e) => setReviewDraft((d) => (d ? { ...d, address_postal: e.target.value } : d))} style={ri} />
                  </label>
                  <label style={{ display: "flex", flexDirection: "column", gap: 4 }}>
                    <span style={{ fontSize: 10, fontWeight: 700, color: C.muted, textTransform: "uppercase", letterSpacing: "0.1em" }}>ZIP</span>
                    <input value={reviewDraft.zip_code ?? ""} onChange={(e) => setReviewDraft((d) => (d ? { ...d, zip_code: e.target.value } : d))} style={ri} />
                  </label>
                  <label style={{ display: "flex", flexDirection: "column", gap: 4 }}>
                    <span style={{ fontSize: 10, fontWeight: 700, color: C.muted, textTransform: "uppercase", letterSpacing: "0.1em" }}>Country</span>
                    <input value={reviewDraft.address_country ?? ""} onChange={(e) => setReviewDraft((d) => (d ? { ...d, address_country: e.target.value } : d))} style={ri} />
                  </label>
                  <label style={{ display: "flex", flexDirection: "column", gap: 4, gridColumn: "1 / -1" }}>
                    <span style={{ fontSize: 10, fontWeight: 700, color: C.muted, textTransform: "uppercase", letterSpacing: "0.1em" }}>Internal notes</span>
                    <input value={reviewDraft.notes ?? ""} onChange={(e) => setReviewDraft((d) => (d ? { ...d, notes: e.target.value } : d))} style={ri} />
                  </label>
                </Grid>
                {isDriver && !noLicence && (
                  <>
                    <Divider />
                    <SectionLabel>License & CDL (structured)</SectionLabel>
                    <Grid>
                      <label style={{ display: "flex", flexDirection: "column", gap: 4 }}>
                        <span style={{ fontSize: 10, fontWeight: 700, color: C.muted, textTransform: "uppercase", letterSpacing: "0.1em" }}>License number</span>
                        <input value={reviewDraft.driver_license_number ?? ""} onChange={(e) => setReviewDraft((d) => (d ? { ...d, driver_license_number: e.target.value } : d))} style={{ ...ri, fontFamily: "'Courier New', monospace" }} />
                      </label>
                      <label style={{ display: "flex", flexDirection: "column", gap: 4 }}>
                        <span style={{ fontSize: 10, fontWeight: 700, color: C.muted, textTransform: "uppercase", letterSpacing: "0.1em" }}>Issuing region</span>
                        <input value={reviewDraft.license_region ?? ""} onChange={(e) => setReviewDraft((d) => (d ? { ...d, license_region: e.target.value } : d))} style={ri} />
                      </label>
                      <label style={{ display: "flex", flexDirection: "column", gap: 4 }}>
                        <span style={{ fontSize: 10, fontWeight: 700, color: C.muted, textTransform: "uppercase", letterSpacing: "0.1em" }}>Issuing country (US or CA)</span>
                        <input value={reviewDraft.license_issuing_country ?? ""} onChange={(e) => setReviewDraft((d) => (d ? { ...d, license_issuing_country: e.target.value } : d))} style={ri} />
                      </label>
                      <label style={{ display: "flex", flexDirection: "column", gap: 4 }}>
                        <span style={{ fontSize: 10, fontWeight: 700, color: C.muted, textTransform: "uppercase", letterSpacing: "0.1em" }}>Expiry</span>
                        <input type="date" value={reviewDraft.license_expiry ?? ""} onChange={(e) => setReviewDraft((d) => (d ? { ...d, license_expiry: e.target.value } : d))} style={ri} />
                      </label>
                      <label style={{ display: "flex", flexDirection: "column", gap: 4 }}>
                        <span style={{ fontSize: 10, fontWeight: 700, color: C.muted, textTransform: "uppercase", letterSpacing: "0.1em" }}>Middle name</span>
                        <input value={reviewDraft.middle_name ?? ""} onChange={(e) => setReviewDraft((d) => (d ? { ...d, middle_name: e.target.value } : d))} style={ri} />
                      </label>
                      <label style={{ display: "flex", flexDirection: "column", gap: 4 }}>
                        <span style={{ fontSize: 10, fontWeight: 700, color: C.muted, textTransform: "uppercase", letterSpacing: "0.1em" }}>Date of birth</span>
                        <input type="date" value={reviewDraft.date_of_birth ?? ""} onChange={(e) => setReviewDraft((d) => (d ? { ...d, date_of_birth: e.target.value } : d))} style={ri} />
                      </label>
                      <label style={{ display: "flex", flexDirection: "column", gap: 4 }}>
                        <span style={{ fontSize: 10, fontWeight: 700, color: C.muted, textTransform: "uppercase", letterSpacing: "0.1em" }}>License issue date</span>
                        <input type="date" value={reviewDraft.license_issue_date ?? ""} onChange={(e) => setReviewDraft((d) => (d ? { ...d, license_issue_date: e.target.value } : d))} style={ri} />
                      </label>
                      <label style={{ display: "flex", flexDirection: "column", gap: 4 }}>
                        <span style={{ fontSize: 10, fontWeight: 700, color: C.muted, textTransform: "uppercase", letterSpacing: "0.1em" }}>CDL class</span>
                        <input value={reviewDraft.cdl_class ?? ""} onChange={(e) => setReviewDraft((d) => (d ? { ...d, cdl_class: e.target.value } : d))} style={ri} />
                      </label>
                      <label style={{ display: "flex", flexDirection: "column", gap: 4, gridColumn: "1 / -1" }}>
                        <span style={{ fontSize: 10, fontWeight: 700, color: C.muted, textTransform: "uppercase", letterSpacing: "0.1em" }}>Endorsements</span>
                        <input value={reviewDraft.endorsements ?? ""} onChange={(e) => setReviewDraft((d) => (d ? { ...d, endorsements: e.target.value } : d))} style={ri} />
                      </label>
                      <label style={{ display: "flex", flexDirection: "column", gap: 4, gridColumn: "1 / -1" }}>
                        <span style={{ fontSize: 10, fontWeight: 700, color: C.muted, textTransform: "uppercase", letterSpacing: "0.1em" }}>Restrictions</span>
                        <input value={reviewDraft.restrictions ?? ""} onChange={(e) => setReviewDraft((d) => (d ? { ...d, restrictions: e.target.value } : d))} style={ri} />
                      </label>
                      <label style={{ display: "flex", flexDirection: "column", gap: 4, gridColumn: "1 / -1" }}>
                        <span style={{ fontSize: 10, fontWeight: 700, color: C.muted, textTransform: "uppercase", letterSpacing: "0.1em" }}>Conditions</span>
                        <input value={reviewDraft.conditions ?? ""} onChange={(e) => setReviewDraft((d) => (d ? { ...d, conditions: e.target.value } : d))} style={ri} />
                      </label>
                    </Grid>
                  </>
                )}
                {intakeMutable ? (
                  <div style={{ marginTop: 16, display: "flex", flexWrap: "wrap", gap: 10, alignItems: "center" }}>
                    <button
                      type="button"
                      onClick={() => void saveReviewCorrections()}
                      disabled={reviewSaving}
                      style={{
                        padding: "10px 18px",
                        borderRadius: 8,
                        border: "none",
                        background: C.accent,
                        color: "var(--trk-surface)",
                        fontWeight: 700,
                        fontSize: 12,
                        cursor: reviewSaving ? "wait" : "pointer",
                      }}
                    >
                      {reviewSaving ? "Saving…" : "Save corrections"}
                    </button>
                  </div>
                ) : application.status === "APPROVED" ? (
                  <p style={{ marginTop: 16, fontSize: 11, color: C.muted, lineHeight: 1.5 }}>
                    Hire packet is locked after approval. Update this person on the People page.
                  </p>
                ) : null}
                {(application.intake_submitted_snapshot && Object.keys(application.intake_submitted_snapshot).length > 0) || (application.intake_review_audit && application.intake_review_audit.length > 0) ? (
                  <div style={{ marginTop: 18, display: "flex", flexDirection: "column", gap: 10 }}>
                    {application.intake_submitted_snapshot && Object.keys(application.intake_submitted_snapshot).length > 0 && (
                      <details style={{ fontSize: 12, color: C.muted2 }}>
                        <summary style={{ cursor: "pointer", color: C.muted }}>Submission snapshot (latest submit, frozen JSON)</summary>
                        <pre style={{ marginTop: 8, padding: 10, background: C.bg, borderRadius: 8, overflow: "auto", maxHeight: 220, fontSize: 11, color: C.text }}>
                          {JSON.stringify(application.intake_submitted_snapshot, null, 2)}
                        </pre>
                      </details>
                    )}
                    {application.intake_review_audit && application.intake_review_audit.length > 0 && (
                      <details style={{ fontSize: 12, color: C.muted2 }}>
                        <summary style={{ cursor: "pointer", color: C.muted }}>Review edit audit ({application.intake_review_audit.length})</summary>
                        <ul style={{ margin: "8px 0 0", paddingLeft: 18, lineHeight: 1.5 }}>
                          {application.intake_review_audit.slice(-8).map((row, i) => {
                            const audit = row as typeof row & {
                              event?: string;
                              rejection_reason?: string | null;
                              previous_rejection_reason?: string | null;
                            };
                            return (
                            <li key={i}>
                              {(audit.at || "").replace("T", " ").slice(0, 19)} — user #{audit.by_user_id ?? "?"}{" "}
                              {audit.event === "rejected_again"
                                ? `rejected again: “${audit.rejection_reason ?? ""}” (before: “${audit.previous_rejection_reason ?? ""}”)`
                                : audit.event === "reopened_after_rejection"
                                  ? `reopened for update (was rejected: “${audit.previous_rejection_reason ?? ""}”)`
                                  : Array.isArray(audit.changed_keys) && audit.changed_keys.length > 0
                                    ? `(${audit.changed_keys.join(", ")})`
                                    : ""}
                            </li>
                            );
                          })}
                        </ul>
                      </details>
                    )}
                  </div>
                ) : null}
              </Panel>
            )}
            {isDriver && noLicence && (
            <Panel title={`Step 1 — ${roleLabel(rc, "step1_title", "Photo ID")}`} icon="🪪">
              <Grid>
                <Field label="Type of photo ID" value={fmt(rc?.photo_id_types.find((t) => t.value === (p as Record<string, unknown>).photo_id_type)?.label ?? String((p as Record<string, unknown>).photo_id_type ?? ""))} />
                <Field label="Issued by" value={fmt(String((p as Record<string, unknown>).photo_id_issued_by ?? ""))} />
                <Field label="ID number" value={fmt(String((p as Record<string, unknown>).photo_id_number ?? ""))} mono />
                <Field label="Expiry Date" value={fmtDate(String((p as Record<string, unknown>).photo_id_expiry ?? ""))} />
              </Grid>
              <div style={{ marginTop: 10, fontSize: 12, color: C.muted }}>No driver&apos;s licence: the applicant used a photo ID. The images are listed under Step 4 — Uploaded Documents.</div>
            </Panel>
            )}
            {isDriver && !noLicence && (
            <Panel title={rc?.labels?.step1_title ? `Step 1 — ${rc.labels.step1_title}` : "Step 1 — Driver's License"} icon="🪪">
              <Grid>
                <Field label="License Number" value={fmt(application.driver_license_number)} mono />
                <Field label="Issuing Region" value={fmt(application.license_region)} />
                <Field label="Issuing Country" value={fmt(p.license_issuing_country)} />
                <Field label="Expiry Date" value={fmtDate(application.license_expiry)} />
                <Field label="Issue Date" value={fmtDate(p.license_issue_date)} />
                <Field label="CDL Class" value={p.cdl_class ? <Tag label={`Class ${p.cdl_class}`} variant="orange" /> : "—"} />
                <Field label="Endorsements" value={fmt(p.endorsements)} />
                <Field label="Restrictions" value={fmt(p.restrictions)} />
                <Field label="Conditions" value={fmt(p.conditions)} />
              </Grid>
              {(p.files?.CDL_FRONT || p.files?.CDL_BACK) && (
                <div style={{ marginTop: 16 }}>
                  <div style={{ fontFamily: "'Bebas Neue', sans-serif", fontSize: 11, letterSpacing: 2, color: C.muted, marginBottom: 10 }}>License Images</div>
                  <div style={{ display: "flex", gap: 12, flexWrap: "wrap" }}>
                    {p.files.CDL_FRONT && (
                      <DlViewCard
                        label="Front"
                        meta={p.files.CDL_FRONT}
                        applicationId={application.id}
                        onView={handleViewFile}
                      />
                    )}
                    {p.files.CDL_BACK && (
                      <DlViewCard
                        label="Back"
                        meta={p.files.CDL_BACK}
                        applicationId={application.id}
                        onView={handleViewFile}
                      />
                    )}
                  </div>
                </div>
              )}
            </Panel>
            )}

            <Panel title={isDriver ? "Step 2 — Personal Information" : "Contact & Address"} icon="👤">
              {isDriver ? (
                <>
                  <SectionLabel>Basic Info</SectionLabel>
                  <Grid>
                    <Field label="First Name" value={fmt(application.first_name)} />
                    <Field label="Middle Name" value={fmt(p.middle_name)} />
                    <Field label="Last Name" value={fmt(application.last_name)} />
                    <Field label="Date of Birth" value={fmtDate(p.date_of_birth)} />
                    <Field label={roleLabel(rc, "tax_id_label", "SSN")} value={adminSsnDisplay(application, p)} mono />
                    <Field label="Nationality" value={fmt(p.nationality)} />
                    <Field label="Sex" value={fmt(p.sex)} />
                    <Field label="Height" value={fmt(p.height)} />
                  </Grid>
                  <Divider />
                  <SectionLabel>Contact & Address</SectionLabel>
                </>
              ) : (
                <>
                  <SectionLabel>Name</SectionLabel>
                  <Grid>
                    <Field label="First Name" value={fmt(application.first_name)} />
                    <Field label="Last Name" value={fmt(application.last_name)} />
                  </Grid>
                  <Divider />
                  <SectionLabel>Contact & Address</SectionLabel>
                </>
              )}
              <Grid>
                <Field label="Email" value={fmt(application.email)} />
                <Field label="Phone" value={fmt(formatPhone(application.phone))} mono />
                <Field label="Street" value={fmt(application.address_street)} />
                <Field label="City" value={fmt(application.address_city)} />
                <Field label="Province/State" value={fmt(application.address_region)} />
                <Field label="Postal Code" value={fmt(application.address_postal)} mono />
                <Field label="ZIP Code" value={fmt(application.zip_code)} mono />
                <Field label="Country" value={fmt(application.address_country)} />
              </Grid>
              {isDriver && (
              <>
              {!isHidden(rc, "section.driving_experience") && (
              <>
              <Divider />
              <SectionLabel>Driving Background</SectionLabel>
              <Grid>
                <Field label="CDL Experience" value={fmt(p.years_experience)} />
                <Field label="Total Miles" value={fmt(p.total_miles)} />
                <Field label="Equipment Types" value={fmt(p.equipment_types)} wide />
                <Field label="DOT Medical Expiry" value={fmtDate(p.dot_medical_card_expiry)} />
                <Field label="Accidents (3yr)" value={yesNoTag(p.accidents_last_3_years)} />
                <Field label="Violations (3yr)" value={yesNoTag(p.violations_last_3_years)} />
              </Grid>
              </>
              )}
              {(rc?.extra_sections ?? []).map((sec) => (
                <div key={sec.key}>
                  <Divider />
                  <SectionLabel>{sec.title}</SectionLabel>
                  <Grid>
                    {sec.fields.map((fd) => (
                      <Field key={fd.key} label={fd.label} value={fmt(String((p as Record<string, unknown>)[fd.key] ?? ""))} />
                    ))}
                  </Grid>
                </div>
              ))}
              <Divider />
              <SectionLabel>Emergency Contact</SectionLabel>
              <Grid>
                <Field label="Name" value={fmt(p.emergency_contact_name)} />
                <Field label="Relationship" value={fmt(p.emergency_contact_relationship)} />
                <Field label="Phone" value={fmt(formatPhone(p.emergency_contact_phone))} mono />
              </Grid>
              </>
              )}
            </Panel>

            {isDriver && (
            <>
            <Panel
              title={`Step 3 — Work history & references`}
              icon="🏢"
            >
              <SectionLabel>Work history ({p.jobs?.length ?? 0} employers)</SectionLabel>
              {(p.jobs?.length ?? 0) > 0
                ? p.jobs!.map((e, i) => <WorkCard key={i} e={e} i={i} rc={application.role_config} />)
                : <div style={{ fontSize: 13, color: C.muted2, padding: "6px 0 14px" }}>No employment history recorded.</div>}
              <Divider />
              <SectionLabel>Professional references ({p.refs?.length ?? 0})</SectionLabel>
              {(p.refs?.length ?? 0) > 0
                ? p.refs!.map((e, i) => <RefCard key={i} e={e} i={i} />)
                : <div style={{ fontSize: 13, color: C.muted2, padding: "6px 0" }}>No references recorded.</div>}
            </Panel>

            <Panel
              title="Step 4 — Uploaded Documents"
              icon="📁"
              headerRight={
                intakeMutable ? (
                  <button
                    type="button"
                    onClick={() => openRequestDocumentsModal()}
                    style={{
                      fontFamily: "'Bebas Neue', sans-serif",
                      fontSize: 15,
                      letterSpacing: 1.5,
                      padding: "9px 16px",
                      borderRadius: 6,
                      border: `1px solid ${C.accent}`,
                      background: "transparent",
                      color: C.accent,
                      cursor: "pointer",
                      whiteSpace: "nowrap",
                    }}
                  >
                    Request documents
                  </button>
                ) : null
              }
            >
              <DocsGrid
                meta={docMetaView}
                docs={p.documents}
                applicationId={application.id}
                onViewFile={handleViewFile}
                canAdminAct={intakeMutable}
                onAdminUpload={async (docType, file) => {
                  await adminUploadPersonApplicationDocument({
                    applicationId: application.id,
                    docType,
                    file,
                  });
                  await reloadApplication();
                  showNotice("success", "Document uploaded.");
                }}
                onAcceptToggle={async (docType, accepted) => {
                  await setPersonApplicationDocumentAccepted({
                    applicationId: application.id,
                    docType,
                    accepted,
                  });
                  await reloadApplication();
                  showNotice("success", accepted ? "Marked accepted." : "Acceptance cleared.");
                }}
              />
            </Panel>

            <Panel title="Step 5 — Agreements & Certifications" icon="✍️">
              <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
                {[
                  { value: p.agree_info_accurate, label: "Certified all information is accurate and complete" },
                  { value: p.agree_background_check, label: "Authorized company to run background / MVR / PSP checks" },
                  { value: p.agree_dot_compliance, label: "Agreed to comply with DOT regulations and company policies" },
                ].map((a, i) => (
                  <div key={i} style={{ display: "flex", alignItems: "center", gap: 12 }}>
                    <span style={{ fontSize: 17 }}>{a.value ? "✅" : "⬜"}</span>
                    <span style={{ fontSize: 13, color: a.value ? C.text : C.muted }}>{a.label}</span>
                  </div>
                ))}
              </div>
            </Panel>

            {showCombinedSetupChrome && hiring && (
              <CompensationStep applicationId={application.id} state={hiring} onSaved={setHiring} />
            )}
            </>
            )}

            {isOwnerOperator && (() => {
              const ip = (application.intake_payload || {}) as Record<string, any>;
              const docs = (ip.documents || {}) as Record<string, IntakeDocMeta & { original_filename?: string }>;
              const slotLabels: Record<string, string> = {
                truck_registration: "Truck registration", truck_annual_safety_inspection: "Truck annual safety inspection",
                truck_emissions_certificate: "Truck emissions certificate", trailer_registration: "Trailer registration",
                trailer_annual_safety_inspection: "Trailer annual safety inspection",
              };
              const unit = ip.equipment_truck_odometer_unit === "mi" ? "miles" : ip.equipment_truck_odometer_unit === "km" ? "km" : "";
              return (
                <Panel title="Owner-operator company and equipment" icon="🚚" defaultOpen>
                  <div data-testid="oo-equipment-panel" style={{ display: "grid", gridTemplateColumns: "repeat(3, minmax(0, 1fr))", gap: 14 }}>
                    <Field label="Company legal name" value={fmt(ip.corporation_legal_name) || "—"} />
                    <Field label="Business number" value={fmt(ip.business_number) || "—"} />
                    <Field label="HST number" value={fmt(ip.hst_number) || "—"} />
                    <Field label="Truck" value={[ip.equipment_truck_year, ip.equipment_truck_make, ip.equipment_truck_model].filter(Boolean).join(" ") || "—"} />
                    <Field label="Truck mileage (as entered)" value={ip.equipment_truck_odometer ? `${ip.equipment_truck_odometer} ${unit}` : "—"} />
                    <Field label="Supplying a trailer" value={ip.equipment_supplies_trailer === "yes" ? "Yes" : ip.equipment_supplies_trailer === "no" ? "No, truck only" : "—"} />
                    {ip.equipment_supplies_trailer === "yes" && (
                      <Field label="Trailer" value={[ip.equipment_trailer_year, ip.equipment_trailer_make, ip.equipment_trailer_model].filter(Boolean).join(" ") || "—"} />
                    )}
                  </div>
                  <div style={{ marginTop: 14, fontSize: 12, color: C.muted }}>Uploaded equipment documents (kept with this application; staff attach them to the units when registering them in Assets)</div>
                  <div style={{ display: "flex", flexDirection: "column", gap: 6, marginTop: 6 }}>
                    {Object.entries(slotLabels).map(([slot, label]) => {
                      const m = docs[slot];
                      const fileId = m?.storage_key || (m as any)?.file_id;
                      return (
                        <div key={slot} style={{ display: "flex", gap: 10, alignItems: "center", fontSize: 13 }}>
                          <span style={{ minWidth: 260 }}>{label}</span>
                          {fileId ? (
                            <button type="button" onClick={() => void handleViewFile(application.id, String(fileId), m?.original_filename)} style={{ color: C.accent, background: "none", border: "none", cursor: "pointer" }}>
                              View {m?.original_filename ? `(${m.original_filename})` : ""}
                            </button>
                          ) : <span style={{ color: C.muted }}>Not uploaded (optional)</span>}
                        </div>
                      );
                    })}
                  </div>
                  <div style={{ marginTop: 12, fontSize: 12, color: C.muted }}>No truck or trailer is created by this application. Staff register the units in Assets after approval; Dispatch allocation follows the signed agreement and final hire (the signature workflow is not built yet).</div>
                </Panel>
              );
            })()}

            {application.notes && (
              <Panel title="Internal Notes" icon="📝">
                <div style={{ fontSize: 13, color: C.text, lineHeight: 1.6, whiteSpace: "pre-wrap" }}>{application.notes}</div>
              </Panel>
            )}
          </div>

          <div style={{ position: "sticky", top: 76 }}>
            <DeclinedOfferNotice offer={hiring?.offer} />
            <div style={{ background: C.surface, border: `1px solid ${C.border}`, borderRadius: 12, padding: "22px 24px", marginBottom: 12 }}>
              <div style={{ fontFamily: "'Bebas Neue', sans-serif", fontSize: 16, letterSpacing: 2, color: C.muted, marginBottom: 22 }}>Application Status</div>
              <div style={{ marginBottom: 18, fontFamily: "'Bebas Neue', sans-serif", letterSpacing: 1.5, fontSize: 14, color: cfg.color }}>● {cfg.label.toUpperCase()}</div>
              <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
                <Field label="Application ID" value={`#${application.id}`} mono />
                <Field label="Application Type" value={fmt(application.application_type) || "DRIVER"} />
                <Field label="Requested Role" value={fmt(application.requested_role_code) || "DRIVER"} />
                <Field label="Source" value={fmt(application.source)} />
                <Field label="Person ID" value={application.person_id ? `#${application.person_id}` : "—"} mono />
                <Field label="Created" value={fmtDT(application.created_at)} />
                <Field label="Submitted" value={fmtDT(application.submitted_at)} />
                <Field label="Last Updated" value={fmtDT(application.updated_at)} />
                <Field label="Setup status" value={fmt(application.setup_status) || "—"} mono />
                <Field label="Offer" value={hiring?.offer ? `${hiring.offer.number} v${hiring.offer.version} — ${hiring.offer.status}` : "—"} />
              </div>
            </div>

            {(application.reviewed_at || application.reviewed_by_user_id || application.approved_at || application.approved_by_user_id) && (
              <div style={{ background: C.surface, border: `1px solid ${C.border}`, borderRadius: 12, padding: "16px 18px", marginBottom: 10 }}>
                <div style={{ fontFamily: "'Bebas Neue', sans-serif", fontSize: 12, letterSpacing: 2, color: C.muted, marginBottom: 10 }}>Review Details</div>
                <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                  <Field label="Reviewed At" value={fmtDT(application.reviewed_at)} />
                  <Field label="Reviewed By (ID)" value={application.reviewed_by_user_id ? `#${application.reviewed_by_user_id}` : "—"} mono />
                  <Field label="Approved At" value={fmtDT(application.approved_at)} />
                  <Field label="Approved By (ID)" value={application.approved_by_user_id ? `#${application.approved_by_user_id}` : "—"} mono />
                </div>
              </div>
            )}

            <div style={{ background: "rgba(245,166,35,0.06)", border: `1px solid ${C.accent}44`, borderRadius: 12, padding: "16px 18px" }}>
              <div style={{ fontFamily: "'Bebas Neue', sans-serif", fontSize: 13, letterSpacing: 2, color: C.accent, marginBottom: 6 }}>Review Flow</div>
              <div style={{ fontSize: 12, color: C.muted, lineHeight: 1.6, marginBottom: isSubmitted ? 14 : 0 }}>
                Review and approve this person application. Invite-link onboarding is the only intake path.
              </div>
              {application.status === "APPROVED" && personSetupUiMode === "segmented" && (application.setup_status ?? "") === "pending_downstream" && (
                <div style={{ fontSize: 12, color: C.muted2, marginBottom: 12, lineHeight: 1.5 }}>
                  <strong style={{ color: C.text }}>Downstream setup pending.</strong> HR/Payroll will finish onboarding later; this page does not own those fields in segmented mode.
                </div>
              )}
              {showMarkOnboardingComplete && (
                <div style={{ marginBottom: 12 }}>
                  <Btn
                    label="MARK ONBOARDING COMPLETE"
                    variant="approve"
                    onClick={() => void markOnboardingComplete()}
                    loading={onboardingCompleteLoading}
                    title="Confirms required combined-mode setup is finished (separate from Approve)."
                  />
                </div>
              )}
              {isSubmitted && (
                <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                  <Btn label={showReject ? "CANCEL REJECT" : "REJECT APPLICATION"} variant={showReject ? "ghost" : "reject"} onClick={() => setShowReject((current) => !current)} disabled={actionLoading} />
                  {showReject && (
                    <>
                      <textarea
                        ref={rejectReasonRef}
                        value={rejectReason}
                        onChange={(event) => setRejectReason(event.target.value)}
                        placeholder="Reason the applicant should see"
                        rows={4}
                        style={{
                          width: "100%",
                          background: C.surf2,
                          border: `1px solid ${C.border}`,
                          borderRadius: 8,
                          padding: "10px 12px",
                          fontSize: 13,
                          color: C.text,
                          fontFamily: "inherit",
                          resize: "vertical",
                          outline: "none",
                          boxSizing: "border-box",
                        }}
                      />
                      <Btn
                        label="CONFIRM REJECT"
                        variant="reject"
                        onClick={reject}
                        disabled={!rejectReason.trim()}
                        loading={actionLoading}
                      />
                    </>
                  )}
                </div>
              )}
            </div>
          </div>
        </div>
        </>
        )}
      </div>
    </div>
  );
}
