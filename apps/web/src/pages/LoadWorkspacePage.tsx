/**
 * Single load workspace route — manual create, saved load edit, or intake verify/edit.
 * Field UI is only in LoadWorkspaceForm; this page owns layout, data, save, and side panel.
 * Slice 15A: commercial / readiness / save live here; movement assignment (driver/truck/trailer) on Trip workspace.
 */
import { useCallback, useEffect, useMemo, useRef, useState, type MutableRefObject, type ReactNode, type RefObject } from "react";
import { Link, useLocation, useNavigate, useParams, useSearchParams } from "react-router-dom";
import clsx from "clsx";
import Button from "@/components/Button";
import OperatorLoadStatusChip from "@/components/OperatorLoadStatusChip";
import FollowUpDispatchDialog from "@/components/FollowUpDispatchDialog";
import {
  addLoadNote,
  confirmLoadDocumentSnapshot,
  createPlannedTrip,
  createLoadWorkspaceDraft,
  getDriverAssignmentHints,
  getTruckAssignmentHints,
  discardLoadWorkspaceDraft,
  fetchLoadRateConfirmationPdfObjectUrl,
  fetchLoadWorkspaceDraftRateConfirmationPdfObjectUrl,
  getLoadWorkspaceDraft,
  parseLoadWorkspaceDraftDocument,
  duplicateLoadCandidatesFromParse,
  softRateConfirmationDuplicateFromParse,
  type DuplicateLoadCandidate,
  promoteLoadWorkspaceDraft,
  parseLoadWorkspaceDraftVersionConflict,
  updateLoadWorkspaceDraft,
  type LoadWorkspaceDraft,
  getEmailThread,
  getEmailThreadMessages,
  getLoad,
  getLoadNotes,
  getTrip,
  listBrokers,
  listBrokerContacts,
  listCustomsBrokers,
  listDrivers,
  listTrailers,
  listTrucks,
  listAuditEventsByEntity,
  cancelLoad,
  markLoadReady,
  parseLoadVersionConflict,
  parseLoadWorkspaceDocument,
  attachRevisedRateConfirmation,
  reparseLoadRateConfirmation,
  saveLoadReparse,
  updateLoad,
  type LoadReparseChange,
  type LoadReparseProposal,
  type Broker,
  type BrokerContact,
  type CustomsBroker,
  type Driver,
  type InboxMessageItem,
  type InboxThreadListItem,
  type Load,
  type LoadDocumentParseResponse,
  type LoadDocumentParseReference,
  type LoadNote,
  type AuditEventRow,
  type Trailer,
  type Truck,
} from "@/api";
import { useOperationalRefresh } from "@/core/concurrency/useOperationalRefresh";
import { loadWorkspaceRemountKey, OPS } from "@/routes";
import { sortedStops as sortStops } from "@/utils/loadStops";
import { LoadWorkspaceForm, LoadWorkspaceNotesPanel } from "@/loadWorkspace/LoadWorkspaceForm";
import {
  RateConfirmationPdfPanel,
  draftRateConfirmationPdfDownloadPath,
  loadRateConfirmationPdfDownloadPath,
  loadRevisedRateConfirmationPdfDownloadPath,
} from "@/loadWorkspace/RateConfirmationPdfPanel";
import { associatedTripNumber, cancelActorDisplayName } from "@/loadWorkspace/draftListPresentation";
import {
  baselineSignatureFromLoad,
  buildLoadPersistPayload,
  buildWorkspaceDraftJson,
  parseManualOverrideKeysFromDraftJson,
  workspaceFieldsFromDraftJson,
  workspaceFieldsFromLoadPersistParams,
  type WorkspaceDraftFields,
  buildVerificationTabIndexMap,
  docFocusForMoneyField,
  findBestDocLineIndex,
  findDocFocusHighlightRange,
  type DocFocusHighlightRange,
  type DocFocusOpts,
  type LoadPersistParams,
  emptyIntakeProposed,
  initialManualCreateStops,
  newDraftStop,
  reorderDraftStopsByKey,
  SECTION_CONFIG,
  stopsToDraft,
  wsSectionTitle,
  type DraftStop,
  type IntakeProposedFields,
  type LoadWorkspaceMode,
} from "@/loadWorkspace/loadWorkspaceShared";
import { buildParseEngineAttribution } from "@/loadWorkspace/loadParseEngineAttribution";
import { hydrateLoadWorkspaceFromParseResponse } from "@/loadWorkspace/loadParseHydration";
import { ReparseChangesDialog } from "@/loadWorkspace/ReparseChangesDialog";
import {
  DuplicateLoadParseGateDialog,
  type DuplicateLoadParseGateLocationState,
} from "@/loadWorkspace/DuplicateLoadParseGateDialog";
import {
  confidenceTierForAppliedLabel,
  parseConfidenceAppliedChipClasses,
  documentReviewTierLabel,
  parseConfidenceRcPanelClasses,
  type DocumentReviewTier,
} from "@/loadWorkspace/parseFieldConfidenceUi";
import {
  draftHasReadyRateConfirmationPdf,
  loadDocumentParseFromAcceptedJson,
  workspacePdfHydrationUxFromDraft,
  workspaceReferenceTextFromDraft,
} from "@/loadWorkspace/workspaceDraftPdfRestore";
import {
  applyEmptyWorkspaceFieldsFromParseResponse,
  buildLoadPersistParamsAfterParseApply,
  persistWorkspaceDraftAfterParse,
  type ApplyLoadDocumentParseCallbacks,
  type ApplyLoadDocumentParseSummary,
} from "@/loadWorkspace/applyLoadDocumentParseResponse";
import {
  commercialGatePrimaryActionLabel,
  draftHasParsedPdf,
  formatManualHardMissingLine,
  formatSoftNotProvidedLine,
  listCreateLoadSoftNotProvided,
  listManualCreateHardMissing,
  type WorkspaceCommercialGateOutcome,
  resolveWorkspaceCommercialGatePrompt,
} from "@/loadWorkspace/workspaceCreateLoadValidation";
import {
  createEmptyParseHydrationState,
  hydrationStateFromDraftAndParse,
  inferParseContactConfidenceManualKeys,
  isParseScalarFieldKey,
  markBrokerContactIdManuallySelected,
  markBrokerIdentityLocked,
  markOperatorEditedParseScalar,
  markStopsRouteManuallyEdited,
  registerManualContactFieldEdit,
  registerManualParseFieldEdit,
  type ParseHydrationState,
  type ParseScalarFieldKey,
} from "@/loadWorkspace/loadParseHydrationState";
import { validateDraftStopsClassifiedForSave } from "@/loadWorkspace/loadStopClassification";
import { SectionSettlement } from "@/components/load/SectionSettlement";

type WorkspaceToolbarTone = "success" | "warning" | "error" | "neutral";

type WorkspaceToolbarMessage = {
  text: string;
  tone: WorkspaceToolbarTone;
};

function workspaceToolbarToneClassName(tone: WorkspaceToolbarTone): string {
  switch (tone) {
    case "success":
      return "text-emerald-700";
    case "warning":
      return "text-amber-600 dark:text-amber-200/95";
    case "error":
      return "text-red-700";
    case "neutral":
    default:
      return "text-[var(--trk-text-muted)]";
  }
}

function formatWhen(iso: string | null | undefined): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "—";
  return d.toLocaleString();
}

function recipientPreview(raw: unknown): string {
  if (!raw) return "—";
  if (Array.isArray(raw)) {
    const values = raw
      .map((v) => {
        if (typeof v === "string") return v;
        if (v && typeof v === "object" && "email" in v) return String((v as { email?: unknown }).email ?? "");
        return "";
      })
      .filter(Boolean);
    return values.length ? values.join(", ") : "—";
  }
  return "—";
}

function IntakeEmailRail({
  threadId,
  loading,
  error,
  messages,
}: {
  threadId: number;
  loading: boolean;
  error: string | null;
  messages: InboxMessageItem[];
}) {
  const head = messages[0];
  return (
    <div className="flex h-full min-h-0 flex-col bg-[var(--trk-surface)]">
      <div className="flex shrink-0 items-center justify-between border-b border-[var(--trk-border)] px-3.5 py-2.5">
        <span className={wsSectionTitle}>Source email</span>
        <span className="text-[10px] text-[var(--trk-text-muted)]">Thread #{threadId}</span>
      </div>
      {head ? (
        <div className="shrink-0 border-b border-[var(--trk-border)] bg-[var(--trk-surface)] px-3.5 py-2.5">
          <div className="text-xs font-semibold text-[var(--trk-text)]">{head.from_email || "—"}</div>
          {head.subject ? <div className="line-clamp-2 text-[11px] text-[var(--trk-text-muted)]">{head.subject}</div> : null}
          <div className="text-[10px] text-[var(--trk-text-muted)]">
            {formatWhen(head.received_at || head.sent_at || head.created_at)}
          </div>
        </div>
      ) : null}
      <div className="min-h-0 flex-1 overflow-y-auto bg-[var(--trk-bg)] p-3">
        {loading ? <div className="text-xs text-[var(--trk-text-muted)]">Loading messages…</div> : null}
        {!loading && error ? <div className="text-xs text-red-400">{error}</div> : null}
        {!loading && !error && messages.length === 0 ? (
          <div className="text-xs text-[var(--trk-text-muted)]">No messages in this thread.</div>
        ) : null}
        {!loading && !error
          ? messages.map((m) => {
              const outbound = (m.direction || "").toLowerCase() === "outbound";
              return (
                <div key={m.id} className={`mb-3 flex ${outbound ? "justify-end" : "justify-start"}`}>
                  <article
                    className={`max-w-[min(100%,280px)] rounded-lg border px-2.5 py-2 text-[11px] leading-relaxed ${
                      outbound ? "border-[var(--trk-accent)]/30 bg-[var(--trk-surface-2)]" : "border-[var(--trk-border)] bg-[var(--trk-surface)]"
                    }`}
                  >
                    <div className="mb-1.5 space-y-0.5 text-[10px] text-[var(--trk-text-muted)]">
                      <div>From: {m.from_email || "—"}</div>
                      <div>{formatWhen(m.received_at || m.sent_at || m.created_at)}</div>
                      {m.subject ? <div className="text-[var(--trk-text)]">{m.subject}</div> : null}
                    </div>
                    <p className="whitespace-pre-wrap text-[var(--trk-text)]">{m.body_text || m.snippet || "—"}</p>
                    {m.attachments && m.attachments.length > 0 ? (
                      <ul className="mt-1.5 space-y-0.5 text-[10px] text-[var(--trk-text-muted)]">
                        {m.attachments.map((a) => (
                          <li key={a.id}>
                            {a.filename || a.external_attachment_id}
                            {a.mime_type ? ` · ${a.mime_type}` : ""}
                          </li>
                        ))}
                      </ul>
                    ) : null}
                  </article>
                </div>
              );
            })
          : null}
      </div>
    </div>
  );
}

function renderDocLineWithFindHighlight(
  line: string,
  highlight: DocFocusHighlightRange | null,
): ReactNode {
  if (
    !highlight ||
    highlight.start < 0 ||
    highlight.end > line.length ||
    highlight.start >= highlight.end
  ) {
    return line || " ";
  }
  return (
    <>
      {line.slice(0, highlight.start)}
      <mark className="rounded-sm bg-[rgb(250,204,21)] px-0.5 font-semibold text-[rgb(24,24,27)] ring-1 ring-[rgb(202,138,4)]">
        {line.slice(highlight.start, highlight.end)}
      </mark>
      {line.slice(highlight.end)}
    </>
  );
}

function ReferenceTextRail({
  title,
  hint,
  docLines,
  docScrollRef,
  docLineRefs,
  activeDocLine,
  activeDocHighlight,
}: {
  title: string;
  hint: ReactNode;
  docLines: string[];
  docScrollRef: RefObject<HTMLDivElement>;
  docLineRefs: MutableRefObject<Map<number, HTMLDivElement | null>>;
  activeDocLine: number | null;
  activeDocHighlight: DocFocusHighlightRange | null;
}) {
  return (
    <div data-doc-rail className="flex min-h-[180px] max-h-[min(36vh,320px)] flex-col bg-[var(--trk-surface)]">
      <div className="shrink-0 border-b border-[var(--trk-border)] px-3 py-2">
        <span className={wsSectionTitle}>{title}</span>
        <p className="mt-1 text-[11px] leading-snug text-[var(--trk-text-muted)]">{hint}</p>
      </div>
      <div ref={docScrollRef} className="min-h-0 flex-1 overflow-y-auto p-3">
        {docLines.length ? (
          <div
            className="rounded-md border border-[var(--trk-border)] bg-[var(--trk-bg)] p-2 font-mono text-[11px] leading-snug text-[var(--trk-text)]"
          >
            {docLines.map((line, i) => (
              <div
                key={i}
                ref={(el) => {
                  docLineRefs.current.set(i, el);
                }}
                className={`whitespace-pre-wrap break-words rounded px-1 py-0.5 ${
                  activeDocLine === i ? "bg-[rgba(245,158,11,0.12)] ring-1 ring-[var(--trk-heading)]/25" : ""
                }`}
              >
                {activeDocLine === i
                  ? renderDocLineWithFindHighlight(line, activeDocHighlight)
                  : line || " "}
              </div>
            ))}
          </div>
        ) : (
          <p className="rounded-md border border-dashed border-[var(--trk-border)] bg-[var(--trk-bg)]/50 px-3 py-6 text-center text-xs text-[var(--trk-text-muted)]">
            Nothing to show yet — add text in Notes below.
          </p>
        )}
      </div>
    </div>
  );
}

function ContextRow({
  label,
  value,
  mono,
}: {
  label: string;
  value: string;
  mono?: boolean;
}) {
  return (
    <div>
      <dt className="text-xs text-[var(--trk-text-muted)]">{label}</dt>
      <dd className={`mt-0.5 text-[var(--trk-text)] ${mono ? "font-mono text-xs break-all" : ""}`}>{value || "—"}</dd>
    </div>
  );
}

function formatPlannedTripCreateError(err: unknown): string {
  if (!(err instanceof Error)) return "Could not create trip. Try again.";
  const raw = err.message?.trim() || "";
  try {
    const parsed = JSON.parse(raw) as { detail?: unknown };
    const detail = parsed.detail;
    if (detail && typeof detail === "object" && detail !== null && !Array.isArray(detail)) {
      const code = (detail as { code?: string }).code;
      const msg =
        typeof (detail as { detail?: unknown }).detail === "string"
          ? (detail as { detail: string }).detail
          : null;
      switch (code) {
        case "TRIP_NUMBER_PREFIX_NOT_CONFIGURED":
          return `${msg ?? "Trip number prefix is not configured."} Set it under Admin → Dispatch numbering.`;
        case "LOAD_ACTIVE_ON_OTHER_TRIP":
          return msg ?? "This load is already on another trip. Remove it there or open that trip.";
        case "DUPLICATE_TRIP_LOAD_MEMBERSHIP":
          return msg ?? "This load is already on this trip.";
        default:
          if (msg) return msg;
          break;
      }
    }
    if (typeof detail === "string") return detail;
  } catch {
    /* use raw message */
  }
  if (raw.length > 0 && raw.length < 400) return raw;
  return "Could not create trip. Try again.";
}

/** Human-readable message from FastAPI-style JSON error body in Error.message. */
function workspaceDraftClosedMessage(status: string): string {
  switch (status) {
    case "discarded":
      return "This draft was discarded.";
    case "expired":
      return "This draft has expired.";
    case "promoted":
      return "This draft was already promoted to a load.";
    default:
      return "This draft is no longer editable.";
  }
}

function formatApiErrorMessage(err: unknown, fallback: string): string {
  if (!(err instanceof Error)) return fallback;
  const raw = err.message?.trim() || "";
  try {
    const parsed = JSON.parse(raw) as { detail?: unknown };
    const d = parsed.detail;
    if (typeof d === "string") return d;
    if (d && typeof d === "object" && !Array.isArray(d) && typeof (d as { detail?: unknown }).detail === "string") {
      return (d as { detail: string }).detail;
    }
  } catch {
    /* use raw */
  }
  if (raw.length > 0 && raw.length < 500) return raw;
  return fallback;
}

function LoadWorkspacePage() {
  const location = useLocation();
  const navigate = useNavigate();
  const { id: idParam, draftId: draftIdParam } = useParams<{ id?: string; draftId?: string }>();
  const [searchParams] = useSearchParams();

  const draftIdFromRoute = draftIdParam ?? null;
  const isDraftWorkspace = draftIdFromRoute != null;
  const isManualCreate =
    location.pathname === OPS.LOAD_NEW || location.pathname.endsWith("/loads/new");
  const isManual = isManualCreate || isDraftWorkspace;
  const intakeThreadRaw = searchParams.get(OPS.LOAD_INTAKE_THREAD_QUERY);
  const intakeThreadId =
    intakeThreadRaw != null && intakeThreadRaw !== "" ? Number(intakeThreadRaw) : Number.NaN;
  const hasIntakeThread = Number.isFinite(intakeThreadId) && intakeThreadId > 0;

  const loadIdFromRoute =
    !isManualCreate && !isDraftWorkspace && idParam ? Number(idParam) : Number.NaN;
  const modeParam = searchParams.get("mode");
  const workspaceMode: LoadWorkspaceMode = isManual
    ? "manual"
    : hasIntakeThread
      ? "intake"
      : modeParam === "payroll"
        ? "payroll"
        : modeParam === "audit"
          ? "audit"
          : "detail";

  const sectionConfig = SECTION_CONFIG[workspaceMode];

  const [customsBrokers, setCustomsBrokers] = useState<CustomsBroker[]>([]);
  const [freightBrokers, setFreightBrokers] = useState<Broker[]>([]);
  const [brokerContacts, setBrokerContacts] = useState<BrokerContact[]>([]);
  const [drivers, setDrivers] = useState<Driver[]>([]);
  const [trucks, setTrucks] = useState<Truck[]>([]);
  const [trailers, setTrailers] = useState<Trailer[]>([]);
  const [load, setLoad] = useState<Load | null>(null);

  const [loadNotes, setLoadNotes] = useState<LoadNote[]>([]);
  const [newNoteBody, setNewNoteBody] = useState("");

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [saveSucceeded, setSaveSucceeded] = useState(false);
  const [markReadyBusy, setMarkReadyBusy] = useState(false);
  const [cancelLoadBusy, setCancelLoadBusy] = useState(false);
  const [createPlannedTripBusy, setCreatePlannedTripBusy] = useState(false);
  const [createPlannedTripError, setCreatePlannedTripError] = useState<string | null>(null);
  const [followUpDispatchOpen, setFollowUpDispatchOpen] = useState(false);
  const commercialGateResolverRef = useRef<((outcome: WorkspaceCommercialGateOutcome) => void) | null>(
    null,
  );
  const [commercialGatePrompt, setCommercialGatePrompt] = useState<{
    message: string;
    mode: "create" | "save";
  } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [toolbarMessage, setToolbarMessage] = useState<WorkspaceToolbarMessage | null>(null);
  const [customsMessage, setCustomsMessage] = useState<string | null>(null);
  const [serverConflict, setServerConflict] = useState<{
    serverVersion: number | null;
    serverSnapshot: Load | null;
  } | null>(null);
  const [workspaceDraft, setWorkspaceDraft] = useState<LoadWorkspaceDraft | null>(null);
  const isLocalNewDraft = isManualCreate && !draftIdFromRoute;
  const isDraftEditable =
    isLocalNewDraft || (isDraftWorkspace && workspaceDraft?.status === "draft");
  const showManualDraftActions = workspaceMode === "manual" && (isDraftWorkspace || isManualCreate);
  /** Pre-promote driver/truck/trailer — editable only while the workspace draft row is still open. */
  const canEditDraftAssignment = workspaceMode === "manual" && isDraftEditable;
  const [draftConflict, setDraftConflict] = useState<{ serverVersion: number | null } | null>(null);
  const [baselineFormSignature, setBaselineFormSignature] = useState<string | null>(null);

  const onAssignmentDriverChange = useCallback(async (id: number | null) => {
    if (!id) {
      setTruckId(null);
      setTrailerId(null);
      setAssignmentWarnings([]);
      return;
    }
    try {
      const hints = await getDriverAssignmentHints(id);
      setAssignmentWarnings(hints.warnings ?? []);
      setTruckId(hints.truck_id ?? null);
      setTrailerId(hints.trailer_id ?? null);
    } catch {
      setAssignmentWarnings([]);
    }
  }, []);

  const onAssignmentTruckChange = useCallback(async (id: number | null) => {
    if (!id) {
      setTrailerId(null);
      setAssignmentWarnings([]);
      return;
    }
    try {
      const hints = await getTruckAssignmentHints(id);
      setAssignmentWarnings(hints.warnings ?? []);
      if (hints.driver_id != null) setDriverId(hints.driver_id);
      setTrailerId(hints.trailer_id ?? null);
    } catch {
      setAssignmentWarnings([]);
    }
  }, []);

  const onCreatePlannedTrip = useCallback(async () => {
    if (
      !load ||
      load.active_trip_id != null ||
      load.open_planned_trip_id != null ||
      load.open_future_movement_plan_id != null
    )
      return;
    const lid = load.id;
    setCreatePlannedTripBusy(true);
    setCreatePlannedTripError(null);
    try {
      const created = await createPlannedTrip({
        status: "planned",
        job_type: "freight_load",
        load_ids: [lid],
      });
      navigate(OPS.TRIP_DETAIL(created.id));
    } catch (e) {
      setCreatePlannedTripError(formatPlannedTripCreateError(e));
    } finally {
      setCreatePlannedTripBusy(false);
    }
  }, [load, navigate]);

  const [intakeMessages, setIntakeMessages] = useState<InboxMessageItem[]>([]);
  const [intakeThread, setIntakeThread] = useState<InboxThreadListItem | null>(null);
  const [intakeLoading, setIntakeLoading] = useState(false);
  const [intakeError, setIntakeError] = useState<string | null>(null);

  const [draftStops, setDraftStops] = useState<DraftStop[]>(() =>
    isManual ? initialManualCreateStops() : [],
  );

  const [status, setStatus] = useState(isManual ? "draft" : "");
  const [loadNumber, setLoadNumber] = useState("");
  const [brokerId, setBrokerId] = useState<number | null>(null);
  const [brokerContactId, setBrokerContactId] = useState<number | null>(null);
  const [brokerNameSnapshot, setBrokerNameSnapshot] = useState("");
  const [brokerContactNameSnapshot, setBrokerContactNameSnapshot] = useState("");
  const [brokerContactPhoneSnapshot, setBrokerContactPhoneSnapshot] = useState("");
  const [brokerContactExtensionSnapshot, setBrokerContactExtensionSnapshot] = useState("");
  const [brokerContactEmailSnapshot, setBrokerContactEmailSnapshot] = useState("");
  const [brokerLoadReference, setBrokerLoadReference] = useState("");
  const [loadReferences, setLoadReferences] = useState<LoadDocumentParseReference[]>([]);
  const [freightMode, setFreightMode] = useState("");
  const [equipmentType, setEquipmentType] = useState("");
  const [trailerType, setTrailerType] = useState("");
  const [trailerSize, setTrailerSize] = useState("");
  const [commodity, setCommodity] = useState("");
  const [estimatedWeight, setEstimatedWeight] = useState("");
  const [hazmat, setHazmat] = useState<"unset" | "yes" | "no">("unset");
  const [temperatureRequirement, setTemperatureRequirement] = useState("");
  const [palletCaseCount, setPalletCaseCount] = useState("");
  const [rate, setRate] = useState("");
  const [customerRate, setCustomerRate] = useState("");
  const [miles, setMiles] = useState("");
  const [driverId, setDriverId] = useState<number | null>(null);
  const [truckId, setTruckId] = useState<number | null>(null);
  const [trailerId, setTrailerId] = useState<number | null>(null);
  const [assignmentWarnings, setAssignmentWarnings] = useState<string[]>([]);
  const [customsBrokerId, setCustomsBrokerId] = useState<number | null>(null);
  const [internalNotes, setInternalNotes] = useState("");
  const [parseBusy, setParseBusy] = useState(false);
  const [reparseProposal, setReparseProposal] = useState<LoadReparseProposal | null>(null);
  const [reparseReason, setReparseReason] = useState("");
  const [reparseDialogOpen, setReparseDialogOpen] = useState(false);
  const [revisedPdfPaths, setRevisedPdfPaths] = useState<{ href: string; label: string }[]>([]);
  const [reparseFile, setReparseFile] = useState<File | null>(null);
  const reparseInputRef = useRef<HTMLInputElement | null>(null);
  const attachInputRef = useRef<HTMLInputElement | null>(null);
  const [attachBusy, setAttachBusy] = useState(false);
  const [attachRevisionEpoch, setAttachRevisionEpoch] = useState(0);
  const reparseFieldUndoRef = useRef<Map<string, () => void>>(new Map());
  const queuedReparseFileRef = useRef<File | null>(null);
  const [parseElapsedSec, setParseElapsedSec] = useState(0);
  const [parseWarnings, setParseWarnings] = useState<string[]>([]);
  const [duplicateReview, setDuplicateReview] = useState<{
    file: File;
    candidates: DuplicateLoadCandidate[];
  } | null>(null);
  const [softDuplicateReview, setSoftDuplicateReview] = useState<{
    candidates: DuplicateLoadCandidate[];
  } | null>(null);
  const [acknowledgeSoftDuplicate, setAcknowledgeSoftDuplicate] = useState(false);
  /** Labels for field groups applied by the latest successful PDF parse (read-only summary). */
  const [lastParseAppliedLabels, setLastParseAppliedLabels] = useState<string[] | null>(null);
  const [lastParseFieldConfidence, setLastParseFieldConfidence] = useState<Record<string, string>>({});
  const [lastParseConfidenceTier, setLastParseConfidenceTier] = useState<DocumentReviewTier | null>(
    null,
  );
  const [lastParseEngineAttribution, setLastParseEngineAttribution] = useState<string | null>(null);
  const [workspaceReferenceText, setWorkspaceReferenceText] = useState("");
  const [workspacePdfPreviewUrl, setWorkspacePdfPreviewUrl] = useState<string | null>(null);
  const parseHydrationRef = useRef<ParseHydrationState>(createEmptyParseHydrationState());
  const brokerIdRef = useRef<number | null>(null);
  const [parseManualOverrideKeys, setParseManualOverrideKeys] = useState<Set<ParseScalarFieldKey>>(
    () => new Set(),
  );
  const [parseConfidenceManualKeys, setParseConfidenceManualKeys] = useState<Set<string>>(
    () => new Set(),
  );
  const [stopsRouteConfidenceSuppressed, setStopsRouteConfidenceSuppressed] = useState(false);
  const pdfInputRef = useRef<HTMLInputElement | null>(null);
  const docScrollRef = useRef<HTMLDivElement | null>(null);
  const docLineRefs = useRef<Map<number, HTMLDivElement | null>>(new Map());
  const [activeDocLine, setActiveDocLine] = useState<number | null>(null);
  const [activeDocHighlight, setActiveDocHighlight] = useState<DocFocusHighlightRange | null>(null);
  const loadConcurrencyRef = useRef<number | null>(null);
  const formDirtyRef = useRef(false);
  /** Stable per create-load attempt so retries do not mint duplicate loads/trips. */
  const createLoadPromotionIdempotencyKeyRef = useRef<string | null>(null);
  /** Parsed PDF kept in-browser on /loads/new until Save for later or Create load. */
  const pendingWorkspaceParseRef = useRef<{
    file: File;
    res: LoadDocumentParseResponse;
    summary: ApplyLoadDocumentParseSummary;
    workspaceAtParseStart: WorkspaceDraftFields;
    status: string;
    seed: {
      loadNumber: string;
      hazmat: LoadPersistParams["hazmat"];
      palletCaseCount: string;
      customsBrokerId: number | null;
      existingInternalNotes: string;
      driverId: number | null;
      truckId: number | null;
      trailerAssetId: number | null;
    };
  } | null>(null);
  const draftSavedForLaterRef = useRef(false);
  const workspaceDraftRef = useRef<LoadWorkspaceDraft | null>(null);
  workspaceDraftRef.current = workspaceDraft;

  useEffect(() => {
    loadConcurrencyRef.current = load?.concurrency_version ?? null;
  }, [load?.concurrency_version]);

  useEffect(() => {
    if (isLocalNewDraft) {
      draftSavedForLaterRef.current = false;
      pendingWorkspaceParseRef.current = null;
    }
  }, [isLocalNewDraft]);

  useEffect(() => {
    return () => {
      const draft = workspaceDraftRef.current;
      if (!draft?.id || draftSavedForLaterRef.current) return;
      if (draftHasReadyRateConfirmationPdf(draft)) return;
      void discardLoadWorkspaceDraft(draft.id, { discard_reason: "operator_abandoned" }).catch(() => undefined);
    };
  }, []);

  useEffect(() => {
    if (!parseBusy) {
      setParseElapsedSec(0);
      return;
    }
    const started = Date.now();
    setParseElapsedSec(0);
    const id = window.setInterval(() => {
      setParseElapsedSec(Math.max(0, Math.floor((Date.now() - started) / 1000)));
    }, 1000);
    return () => window.clearInterval(id);
  }, [parseBusy]);

  useEffect(() => {
    setCreatePlannedTripError(null);
  }, [load?.id]);

  const docLines = useMemo(() => {
    const raw = workspaceReferenceText.trim() ? workspaceReferenceText : internalNotes || "";
    if (!raw.trim()) return [];
    return raw.split(/\r?\n/);
  }, [workspaceReferenceText, internalNotes]);

  const replaceWorkspacePdfPreviewUrl = useCallback((next: string | null) => {
    setWorkspacePdfPreviewUrl((prev) => {
      if (prev) URL.revokeObjectURL(prev);
      return next;
    });
  }, []);

  const rateConPdfOpenInNewTabPath = useMemo(() => {
    if (workspaceMode === "detail" && load?.id) {
      return loadRateConfirmationPdfDownloadPath(load.id);
    }
    if (isDraftWorkspace && draftIdFromRoute) {
      return draftRateConfirmationPdfDownloadPath(draftIdFromRoute);
    }
    return null;
  }, [workspaceMode, load?.id, isDraftWorkspace, draftIdFromRoute]);

  useEffect(() => {
    return () => {
      if (workspacePdfPreviewUrl) URL.revokeObjectURL(workspacePdfPreviewUrl);
    };
  }, [workspacePdfPreviewUrl]);

  useEffect(() => {
    if (workspaceMode !== "detail" || !Number.isFinite(loadIdFromRoute)) {
      return;
    }
    let cancelled = false;
    void fetchLoadRateConfirmationPdfObjectUrl(loadIdFromRoute).then((result) => {
      if (cancelled) return;
      replaceWorkspacePdfPreviewUrl(result.url);
      setRevisedPdfPaths(
        Array.from({ length: result.revisedCount }, (_, index) => ({
          href: loadRevisedRateConfirmationPdfDownloadPath(loadIdFromRoute, index + 1),
          label: `Revised RC ${index + 1}`,
        })),
      );
    });
    return () => {
      cancelled = true;
    };
  }, [workspaceMode, loadIdFromRoute, replaceWorkspacePdfPreviewUrl, attachRevisionEpoch]);

  const restoreDraftPdfArtifacts = useCallback(
    async (draft: LoadWorkspaceDraft) => {
      setWorkspaceReferenceText(workspaceReferenceTextFromDraft(draft));
      const ux = workspacePdfHydrationUxFromDraft(draft);
      setParseWarnings(ux.warnings);
      setLastParseAppliedLabels(ux.appliedLabels);
      setLastParseFieldConfidence(ux.fieldConfidence);
      setLastParseConfidenceTier(ux.parseConfidenceTier);
      const accepted = loadDocumentParseFromAcceptedJson(draft.accepted_parse_json ?? null);
      if (accepted) {
        const fields = workspaceFieldsFromDraftJson(draft.draft_json ?? {});
        const persisted = parseManualOverrideKeysFromDraftJson(draft.draft_json ?? {});
        parseHydrationRef.current = hydrationStateFromDraftAndParse(
          fields,
          accepted.extracted,
          persisted,
        );
        setParseManualOverrideKeys(new Set(parseHydrationRef.current.manualOverrideKeys));
        setParseConfidenceManualKeys(inferParseContactConfidenceManualKeys(fields, accepted.extracted));
        setStopsRouteConfidenceSuppressed(parseHydrationRef.current.stopsRouteManuallyEdited);
      }
      if (draftHasReadyRateConfirmationPdf(draft)) {
        const url = await fetchLoadWorkspaceDraftRateConfirmationPdfObjectUrl(draft.id);
        replaceWorkspacePdfPreviewUrl(url);
      } else {
        replaceWorkspacePdfPreviewUrl(null);
      }
    },
    [replaceWorkspacePdfPreviewUrl],
  );

  const focusDoc = useCallback(
    (opts: DocFocusOpts) => {
      const bestIdx = findBestDocLineIndex(docLines, opts);
      if (bestIdx < 0) {
        setActiveDocLine(null);
        setActiveDocHighlight(null);
        return;
      }
      const lineText = docLines[bestIdx] ?? "";
      setActiveDocLine(bestIdx);
      setActiveDocHighlight(findDocFocusHighlightRange(lineText, opts));
      requestAnimationFrame(() => {
        const lineEl = docLineRefs.current.get(bestIdx);
        const scrollEl = docScrollRef.current;
        scrollEl?.closest("[data-doc-rail]")?.scrollIntoView({ block: "nearest", behavior: "smooth" });
        if (!lineEl) return;
        if (scrollEl) {
          const lineRect = lineEl.getBoundingClientRect();
          const scrollRect = scrollEl.getBoundingClientRect();
          const lineHeight = lineRect.height;
          const viewHeight = scrollEl.clientHeight;
          const relativeTop = lineRect.top - scrollRect.top + scrollEl.scrollTop;
          scrollEl.scrollTo({
            top: Math.max(0, relativeTop - viewHeight / 2 + lineHeight / 2),
            behavior: "smooth",
          });
        } else {
          lineEl.scrollIntoView({ block: "center", behavior: "smooth" });
        }
      });
    },
    [docLines],
  );

  const rateDocFocusKeyRef = useRef<string | null>(null);
  useEffect(() => {
    const textKey = `${load?.id ?? "new"}:${workspaceReferenceText.length}`;
    if (!rate.trim() || docLines.length === 0) return;
    if (rateDocFocusKeyRef.current === textKey) return;
    rateDocFocusKeyRef.current = textKey;
    focusDoc(docFocusForMoneyField(rate, "linehaul"));
  }, [load?.id, workspaceReferenceText, docLines, rate, focusDoc]);

  const hydrateFromWorkspaceFields = useCallback((fields: WorkspaceDraftFields) => {
    setStatus(fields.status);
    setLoadNumber(fields.loadNumber);
    setBrokerId(fields.brokerId);
    setBrokerContactId(fields.brokerContactId);
    setBrokerNameSnapshot(fields.brokerNameSnapshot);
    setBrokerContactNameSnapshot(fields.brokerContactNameSnapshot);
    setBrokerContactPhoneSnapshot(fields.brokerContactPhoneSnapshot);
    setBrokerContactExtensionSnapshot(fields.brokerContactExtensionSnapshot);
    setBrokerContactEmailSnapshot(fields.brokerContactEmailSnapshot);
    setBrokerLoadReference(fields.brokerLoadReference);
    setLoadReferences(fields.loadReferences);
    setFreightMode(fields.freightMode);
    setEquipmentType(fields.equipmentType);
    setTrailerType(fields.trailerType);
    setTrailerSize(fields.trailerSize);
    setCommodity(fields.commodity);
    setEstimatedWeight(fields.estimatedWeight);
    setHazmat(fields.hazmat);
    setTemperatureRequirement(fields.temperatureRequirement);
    setPalletCaseCount(fields.palletCaseCount);
    setRate(fields.rate);
    setCustomerRate(fields.customerRate);
    setMiles(fields.miles);
    setDriverId(fields.driverId);
    setTruckId(fields.truckId);
    setTrailerId(fields.trailerAssetId);
    setCustomsBrokerId(fields.customsBrokerId);
    setInternalNotes(fields.internalNotes);
    setDraftStops(fields.draftStops);
  }, []);

  const getParseHydrationCallbacks = useCallback(
    (): ApplyLoadDocumentParseCallbacks => ({
      setBrokerNameSnapshot,
      setBrokerId,
      setBrokerContactId,
      setBrokerContacts,
      setBrokerContactNameSnapshot,
      setBrokerContactPhoneSnapshot,
      setBrokerContactEmailSnapshot,
      setBrokerLoadReference,
      setLoadReferences,
      setFreightMode,
      setEquipmentType,
      setTrailerType,
      setTrailerSize,
      setCommodity,
      setEstimatedWeight,
      setTemperatureRequirement,
      setRate,
      setCustomerRate,
      setMiles,
      setInternalNotes,
      existingInternalNotes: internalNotes,
      setDraftStops,
    }),
    [internalNotes],
  );

  const applyWorkspaceDraft = useCallback(
    (draft: LoadWorkspaceDraft, opts?: { restorePdf?: boolean }) => {
      setWorkspaceDraft(draft);
      const fields = workspaceFieldsFromDraftJson(draft.draft_json ?? {});
      hydrateFromWorkspaceFields(fields);
      if (opts?.restorePdf) {
        void restoreDraftPdfArtifacts(draft);
      }
      const accepted = loadDocumentParseFromAcceptedJson(draft.accepted_parse_json ?? null);
      if (accepted) {
        applyEmptyWorkspaceFieldsFromParseResponse(
          fields,
          accepted,
          getParseHydrationCallbacks(),
          draft.draft_json ?? {},
        );
        const persisted = parseManualOverrideKeysFromDraftJson(draft.draft_json ?? {});
        parseHydrationRef.current = hydrationStateFromDraftAndParse(
          fields,
          accepted.extracted,
          persisted,
        );
        setParseManualOverrideKeys(new Set(parseHydrationRef.current.manualOverrideKeys));
        setParseConfidenceManualKeys(inferParseContactConfidenceManualKeys(fields, accepted.extracted));
        setStopsRouteConfidenceSuppressed(parseHydrationRef.current.stopsRouteManuallyEdited);
        if (accepted.raw_text) {
          setWorkspaceReferenceText(accepted.raw_text);
        }
      }
    },
    [hydrateFromWorkspaceFields, restoreDraftPdfArtifacts, getParseHydrationCallbacks],
  );

  const hydrateFromLoad = useCallback((l: Load) => {
    setStatus(l.status);
    setLoadNumber(l.load_number || "");
    setBrokerId(l.broker_id ?? null);
    setBrokerContactId(l.broker_contact_id ?? null);
    if (l.broker_contact) {
      setBrokerContacts([{
        id: l.broker_contact.id,
        broker_id: l.broker_contact.broker_id,
        name: l.broker_contact.name,
        first_name: null,
        last_name: null,
        role: null,
        department: null,
        phone: l.broker_contact.phone ?? null,
        extension: l.broker_contact.extension ?? null,
        fax: null,
        email: l.broker_contact.email ?? null,
        is_primary: false,
        notes: null,
        is_active: true,
        archived_at: null,
        created_at: "",
        updated_at: "",
      }]);
    }
    setBrokerNameSnapshot(l.broker_name_snapshot ?? "");
    setBrokerContactNameSnapshot(l.broker_contact_name_snapshot ?? "");
    setBrokerContactPhoneSnapshot(l.broker_contact_phone_snapshot ?? "");
    setBrokerContactExtensionSnapshot(l.broker_contact_extension_snapshot ?? "");
    setBrokerContactEmailSnapshot(l.broker_contact_email_snapshot ?? "");
    setBrokerLoadReference(l.broker_load_reference ?? "");
    setLoadReferences(Array.isArray(l.references) ? l.references : []);
    setFreightMode(l.mode ?? "");
    setEquipmentType(l.equipment_type ?? "");
    setTrailerType(l.trailer_type ?? "");
    setTrailerSize(l.trailer_size ?? "");
    setCommodity(l.commodity ?? "");
    setEstimatedWeight(l.estimated_weight != null ? String(l.estimated_weight) : "");
    if (l.hazmat_flag === true) setHazmat("yes");
    else if (l.hazmat_flag === false) setHazmat("no");
    else setHazmat("unset");
    setTemperatureRequirement(l.temperature_requirement ?? "");
    setPalletCaseCount(l.pallet_case_count ?? "");
    setRate(l.rate != null ? String(l.rate) : "");
    setCustomerRate(l.customer_rate != null ? String(l.customer_rate) : "");
    const extracted = (l.verification_extracted_text ?? "").trim();
    if (extracted) setWorkspaceReferenceText(extracted);
    setMiles(l.miles != null ? String(l.miles) : "");
    setDriverId(l.driver_id ?? null);
    setTruckId(l.truck_id ?? null);
    setTrailerId(l.trailer_id ?? null);
    setCustomsBrokerId(l.customs_broker_id ?? null);
    setInternalNotes(l.internal_notes ?? "");
    setDraftStops(stopsToDraft(l.stops));
  }, []);

  /** Movement assignment is stored on Trip; mirror open planned/active trip onto workspace display state. */
  const syncMovementAssignmentFromLoad = useCallback(async (l: Load) => {
    const tripId = l.open_planned_trip_id ?? l.active_trip_id ?? null;
    if (tripId == null || tripId <= 0) {
      setDriverId(l.driver_id ?? null);
      setTruckId(l.truck_id ?? null);
      setTrailerId(l.trailer_id ?? null);
      return;
    }
    try {
      const trip = await getTrip(tripId);
      setDriverId(trip.driver_id ?? null);
      setTruckId(trip.truck_id ?? null);
      setTrailerId(trip.trailer_id ?? null);
    } catch {
      setDriverId(l.driver_id ?? null);
      setTruckId(l.truck_id ?? null);
      setTrailerId(l.trailer_id ?? null);
    }
  }, []);

  const applyParseManualOverridesFromLoad = useCallback((l: Load) => {
    const keys = l.parse_manual_override_keys ?? [];
    if (keys.length === 0) return;
    for (const key of keys) {
      if (isParseScalarFieldKey(key)) {
        parseHydrationRef.current.manualOverrideKeys.add(key);
      }
    }
    setParseManualOverrideKeys(new Set(parseHydrationRef.current.manualOverrideKeys));
  }, []);

  const applyLoadDetailToWorkspace = useCallback(
    async (l: Load) => {
      hydrateFromLoad(l);
      applyParseManualOverridesFromLoad(l);
      await syncMovementAssignmentFromLoad(l);
    },
    [hydrateFromLoad, applyParseManualOverridesFromLoad, syncMovementAssignmentFromLoad],
  );

  const currentFormSignature = useMemo(
    () =>
      JSON.stringify(
        buildLoadPersistPayload({
          loadNumber,
          brokerId,
          brokerContactId,
          brokerNameSnapshot,
          brokerContactNameSnapshot,
          brokerContactPhoneSnapshot,
          brokerContactExtensionSnapshot,
          brokerContactEmailSnapshot,
          brokerLoadReference,
          loadReferences,
          mode: freightMode,
          equipmentType,
          trailerType,
          trailerSize,
          commodity,
          estimatedWeight,
          hazmat,
          temperatureRequirement,
          palletCaseCount,
          rate,
          customerRate,
          miles,
          customsBrokerId,
          internalNotes,
          draftStops,
        }),
      ),
    [
      loadNumber,
      brokerId,
      brokerContactId,
      brokerNameSnapshot,
      brokerContactNameSnapshot,
      brokerContactPhoneSnapshot,
      brokerContactExtensionSnapshot,
      brokerContactEmailSnapshot,
      brokerLoadReference,
      loadReferences,
      freightMode,
      equipmentType,
      trailerType,
      trailerSize,
      commodity,
      estimatedWeight,
      hazmat,
      temperatureRequirement,
      palletCaseCount,
      rate,
      customerRate,
      miles,
      customsBrokerId,
      internalNotes,
      draftStops,
    ],
  );

  const formDirty =
    workspaceMode !== "manual" &&
    baselineFormSignature !== null &&
    currentFormSignature !== baselineFormSignature;

  useEffect(() => {
    formDirtyRef.current = formDirty;
  }, [formDirty]);

  useEffect(() => {
    if (formDirty) setSaveSucceeded(false);
  }, [formDirty]);

  useEffect(() => {
    if (workspaceMode === "manual") {
      setBaselineFormSignature(null);
      return;
    }
    if (!load || loading) return;
    setBaselineFormSignature(baselineSignatureFromLoad(load));
  }, [workspaceMode, load, loading]);

  const refreshLoadFromServer = useCallback(async () => {
    if (workspaceMode === "manual" || !Number.isFinite(loadIdFromRoute)) return;
    const lid = loadIdFromRoute;
    try {
      const remote = await getLoad(lid);
      const localVer = loadConcurrencyRef.current;
      if (
        formDirtyRef.current &&
        localVer != null &&
        remote.concurrency_version != null &&
        remote.concurrency_version !== localVer
      ) {
        setServerConflict({
          serverVersion: remote.concurrency_version ?? null,
          serverSnapshot: remote,
        });
        return;
      }
      if (!formDirtyRef.current) {
        const notes = await getLoadNotes(lid).catch(() => [] as LoadNote[]);
        setLoad(remote);
        await applyLoadDetailToWorkspace(remote);
        setLoadNotes(Array.isArray(notes) ? notes : []);
        setServerConflict(null);
        setToolbarMessage(null);
      }
    } catch {
      /* background refresh — ignore */
    }
  }, [workspaceMode, loadIdFromRoute, applyLoadDetailToWorkspace]);

  const loadIsCancelled =
    (load?.status || "").toLowerCase() === "cancelled" || status.toLowerCase() === "cancelled";

  const canWorkspaceParsePdf =
    !loadIsCancelled && (workspaceMode === "manual" || workspaceMode === "intake");

  const trackParseManualScalar = useCallback((key: ParseScalarFieldKey, value: string) => {
    const before = parseHydrationRef.current.manualOverrideKeys.size;
    registerManualParseFieldEdit(parseHydrationRef.current, key, value);
    if (parseHydrationRef.current.manualOverrideKeys.size !== before) {
      setParseManualOverrideKeys(new Set(parseHydrationRef.current.manualOverrideKeys));
    }
  }, []);

  const markParseConfidenceFieldEdited = useCallback((fieldConfidenceKey: string) => {
    setParseConfidenceManualKeys((prev) => {
      if (prev.has(fieldConfidenceKey)) return prev;
      const next = new Set(prev);
      next.add(fieldConfidenceKey);
      return next;
    });
  }, []);

  const syncParseProvenanceFromMerged = useCallback(
    (
      res: LoadDocumentParseResponse,
      summary: ApplyLoadDocumentParseSummary,
      workspaceAtParseStart: WorkspaceDraftFields,
      seed: {
        loadNumber: string;
        hazmat: LoadPersistParams["hazmat"];
        palletCaseCount: string;
        customsBrokerId: number | null;
        existingInternalNotes: string;
        driverId: number | null;
        truckId: number | null;
        trailerAssetId: number | null;
      },
    ) => {
      const merged = buildLoadPersistParamsAfterParseApply(workspaceAtParseStart, res, summary, seed);
      const mergedFields = workspaceFieldsFromLoadPersistParams(merged, {
        status,
        driverId: seed.driverId,
        truckId: seed.truckId,
        trailerAssetId: seed.trailerAssetId,
      });
      const persisted = new Set(merged.parseManualOverrideKeys ?? []);
      parseHydrationRef.current = hydrationStateFromDraftAndParse(
        mergedFields,
        res.extracted,
        persisted,
      );
      setParseManualOverrideKeys(new Set(parseHydrationRef.current.manualOverrideKeys));
      setParseConfidenceManualKeys(inferParseContactConfidenceManualKeys(mergedFields, res.extracted));
      setStopsRouteConfidenceSuppressed(parseHydrationRef.current.stopsRouteManuallyEdited);
    },
    [status],
  );

  const markStopsRouteEdited = useCallback(() => {
    markStopsRouteManuallyEdited(parseHydrationRef.current);
    setStopsRouteConfidenceSuppressed(true);
  }, []);

  const setBrokerContactNameSnapshotTracked = useCallback(
    (v: string) => {
      registerManualContactFieldEdit(parseHydrationRef.current, "brokerContactName", v);
      markParseConfidenceFieldEdited("broker_contact_name_snapshot");
      setBrokerContactNameSnapshot(v);
    },
    [markParseConfidenceFieldEdited],
  );
  const setBrokerContactPhoneSnapshotTracked = useCallback(
    (v: string) => {
      registerManualContactFieldEdit(parseHydrationRef.current, "brokerContactPhone", v);
      markParseConfidenceFieldEdited("broker_contact_phone_snapshot");
      setBrokerContactPhoneSnapshot(v);
    },
    [markParseConfidenceFieldEdited],
  );
  const setBrokerContactEmailSnapshotTracked = useCallback(
    (v: string) => {
      registerManualContactFieldEdit(parseHydrationRef.current, "brokerContactEmail", v);
      markParseConfidenceFieldEdited("broker_contact_email_snapshot");
      setBrokerContactEmailSnapshot(v);
    },
    [markParseConfidenceFieldEdited],
  );

  const setBrokerIdTracked = useCallback(
    (id: number | null) => {
      markBrokerIdentityLocked(parseHydrationRef.current);
      const prevId = brokerId;
      setBrokerId(id);
      if (id !== prevId) {
        parseHydrationRef.current.brokerContactIdManuallySelected = false;
        setBrokerContactId(null);
      }
    },
    [brokerId],
  );

  const setBrokerContactIdTracked = useCallback(
    (id: number | null) => {
      if (id != null) {
        if (!brokerContacts.some((c) => c.id === id)) return;
        markBrokerContactIdManuallySelected(parseHydrationRef.current);
      }
      setBrokerContactId(id);
    },
    [brokerContacts],
  );

  const setBrokerNameSnapshotTracked = useCallback(
    (v: string) => {
      trackParseManualScalar("brokerNameSnapshot", v);
      setBrokerNameSnapshot(v);
    },
    [trackParseManualScalar],
  );
  const setBrokerLoadReferenceTracked = useCallback(
    (v: string) => {
      trackParseManualScalar("brokerLoadReference", v);
      setBrokerLoadReference(v);
    },
    [trackParseManualScalar],
  );
  const setFreightModeTracked = useCallback(
    (v: string) => {
      trackParseManualScalar("freightMode", v);
      setFreightMode(v);
    },
    [trackParseManualScalar],
  );
  const setEquipmentTypeTracked = useCallback(
    (v: string) => {
      trackParseManualScalar("equipmentType", v);
      setEquipmentType(v);
    },
    [trackParseManualScalar],
  );
  const setTrailerTypeTracked = useCallback(
    (v: string) => {
      trackParseManualScalar("trailerType", v);
      setTrailerType(v);
    },
    [trackParseManualScalar],
  );
  const setTrailerSizeTracked = useCallback(
    (v: string) => {
      trackParseManualScalar("trailerSize", v);
      setTrailerSize(v);
    },
    [trackParseManualScalar],
  );
  const setCommodityTracked = useCallback(
    (v: string) => {
      trackParseManualScalar("commodity", v);
      setCommodity(v);
    },
    [trackParseManualScalar],
  );
  const setEstimatedWeightTracked = useCallback(
    (v: string) => {
      trackParseManualScalar("estimatedWeight", v);
      setEstimatedWeight(v);
    },
    [trackParseManualScalar],
  );
  const setTemperatureRequirementTracked = useCallback(
    (v: string) => {
      trackParseManualScalar("temperatureRequirement", v);
      setTemperatureRequirement(v);
    },
    [trackParseManualScalar],
  );
  const setRateTracked = useCallback(
    (v: string) => {
      trackParseManualScalar("rate", v);
      setRate(v);
    },
    [trackParseManualScalar],
  );
  const setCustomerRateTracked = useCallback((v: string) => {
    markOperatorEditedParseScalar(parseHydrationRef.current, "customerRate");
    setParseManualOverrideKeys(new Set(parseHydrationRef.current.manualOverrideKeys));
    setCustomerRate(v);
  }, []);
  const setMilesTracked = useCallback(
    (v: string) => {
      trackParseManualScalar("miles", v);
      setMiles(v);
    },
    [trackParseManualScalar],
  );

  const onParseWorkspacePdf = useCallback(
    async (file: File, continueAnyway = false) => {
      if (!canWorkspaceParsePdf || loadIsCancelled) return;
      if (workspaceMode !== "manual" && isDraftWorkspace && (!draftIdFromRoute || !workspaceDraft)) return;
      // Local PDF duplicate review must complete BEFORE semantic AI and form hydration.
      if (!continueAnyway) setDuplicateReview(null);
      // Load Lab / parser: hydrate commercial fields only — no trip creation, assignment, dispatch_trips, or dispatched status.
      setParseBusy(true);
      if (!continueAnyway) setToolbarMessage(null);
      const workspaceAtParseStart = currentWorkspaceFieldsRef.current();
      const parseSeed = {
        loadNumber,
        hazmat,
        palletCaseCount,
        customsBrokerId,
        existingInternalNotes: internalNotes,
        driverId,
        truckId,
        trailerAssetId: trailerId,
      };
      const parseWallStarted = performance.now();
      try {
        if (workspaceMode === "manual") {
          const parseRequestMsAfterFetch = () => performance.now() - parseWallStarted;
          const applySuccessfulParse = async (res: LoadDocumentParseResponse) => {
            const parseRequestMs = parseRequestMsAfterFetch();
            const hydration = await hydrateLoadWorkspaceFromParseResponse(
              res,
              getParseHydrationCallbacks(),
              parseHydrationRef.current,
              workspaceAtParseStart,
            );
            parseHydrationRef.current = hydration.parseHydrationState;
            syncParseProvenanceFromMerged(res, hydration.summary, workspaceAtParseStart, parseSeed);
            setParseWarnings(hydration.warnings);
            const engineLine =
              buildParseEngineAttribution(res.context ?? undefined, {
                parseRequestMs,
                totalMs: performance.now() - parseWallStarted,
              }) ?? hydration.engineAttribution;
            setLastParseEngineAttribution(engineLine);
            setToolbarMessage({
              text: engineLine ? `${hydration.toolbar.text} — ${engineLine}` : hydration.toolbar.text,
              tone: hydration.toolbar.tone,
            });
            setLastParseAppliedLabels(hydration.appliedLabels);
            setLastParseFieldConfidence(hydration.fieldConfidence);
            setLastParseConfidenceTier(hydration.parseConfidenceTier);
            setDraftConflict(null);
            return hydration;
          };

          // /loads/new — parse in memory only until Save for later or Create load.
          if (!draftIdFromRoute) {
            const res = await parseLoadWorkspaceDocument(file, { continueAnyway });
            const duplicateCandidates = duplicateLoadCandidatesFromParse(res);
            if (duplicateCandidates !== null) {
              setDuplicateReview({ file, candidates: duplicateCandidates });
              setSoftDuplicateReview(null);
              setAcknowledgeSoftDuplicate(false);
              pendingWorkspaceParseRef.current = null;
              return;
            }
            setDuplicateReview(null);
            const softDup = softRateConfirmationDuplicateFromParse(res);
            setSoftDuplicateReview(softDup ? { candidates: softDup } : null);
            setAcknowledgeSoftDuplicate(false);
            setWorkspaceReferenceText(res.raw_text || "");
            replaceWorkspacePdfPreviewUrl(URL.createObjectURL(file));
            const hydration = await applySuccessfulParse(res);
            pendingWorkspaceParseRef.current = {
              file,
              res,
              summary: hydration.summary,
              workspaceAtParseStart,
              status,
              seed: parseSeed,
            };
            return;
          }

          const { id: manualDraftId, draft: manualDraft } = await ensureServerDraft({
            syncRoute: false,
          });
          const persisted = await parseLoadWorkspaceDraftDocument(manualDraftId, file, {
            expectedConcurrencyVersion: manualDraft.concurrency_version,
            continueAnyway,
          });
          const res = persisted.parse;
          const duplicateCandidates = duplicateLoadCandidatesFromParse(res);
          if (duplicateCandidates !== null) {
            setDuplicateReview({ file, candidates: duplicateCandidates });
            setSoftDuplicateReview(null);
            setAcknowledgeSoftDuplicate(false);
            return;
          }
          setDuplicateReview(null);
          const softDup = softRateConfirmationDuplicateFromParse(res);
          setSoftDuplicateReview(softDup ? { candidates: softDup } : null);
          setAcknowledgeSoftDuplicate(false);
          setWorkspaceDraft(persisted.draft);
          setWorkspaceReferenceText(res.raw_text || "");
          replaceWorkspacePdfPreviewUrl(URL.createObjectURL(file));
          const hydration = await applySuccessfulParse(res);
          const saved = await persistWorkspaceDraftAfterParse({
            draftId: manualDraftId,
            draftVersion: persisted.draft.concurrency_version,
            res,
            summary: hydration.summary,
            workspaceAtParseStart,
            status,
            seed: parseSeed,
            updateDraft: updateLoadWorkspaceDraft,
            buildDraftJson: buildWorkspaceDraftJson,
          });
          setWorkspaceDraft({
            ...persisted.draft,
            concurrency_version: saved.concurrency_version,
            draft_json: saved.draft_json ?? persisted.draft.draft_json,
          });
          if (draftIdFromRoute !== manualDraftId) {
            navigate(OPS.LOAD_DRAFT(manualDraftId), { replace: true });
          }
          return;
        }

        const res = await parseLoadWorkspaceDocument(file, {
          emailThreadId: hasIntakeThread ? intakeThreadId : undefined,
          loadId: !isManual && Number.isFinite(loadIdFromRoute) ? loadIdFromRoute : undefined,
          continueAnyway,
        });
        const duplicateCandidates = duplicateLoadCandidatesFromParse(res);
        if (duplicateCandidates !== null) {
          setDuplicateReview({ file, candidates: duplicateCandidates });
          setSoftDuplicateReview(null);
          setAcknowledgeSoftDuplicate(false);
          return; // Do not hydrate the form from an empty review-only parse.
        }
        setDuplicateReview(null);
        const softDup = softRateConfirmationDuplicateFromParse(res);
        setSoftDuplicateReview(softDup ? { candidates: softDup } : null);
        setAcknowledgeSoftDuplicate(false);
        const parseRequestMs = performance.now() - parseWallStarted;
        const hydration = await hydrateLoadWorkspaceFromParseResponse(
          res,
          getParseHydrationCallbacks(),
          parseHydrationRef.current,
          workspaceAtParseStart,
        );
        parseHydrationRef.current = hydration.parseHydrationState;
        syncParseProvenanceFromMerged(res, hydration.summary, workspaceAtParseStart, parseSeed);
        setParseWarnings(hydration.warnings);
        const engineLine =
          buildParseEngineAttribution(res.context ?? undefined, {
            parseRequestMs,
            totalMs: performance.now() - parseWallStarted,
          }) ?? hydration.engineAttribution;
        setLastParseEngineAttribution(engineLine);
        const tone: WorkspaceToolbarTone = hydration.toolbar.tone;
        setToolbarMessage({
          text: engineLine ? `${hydration.toolbar.text} — ${engineLine}` : hydration.toolbar.text,
          tone,
        });
        setLastParseAppliedLabels(hydration.appliedLabels);
        setLastParseFieldConfidence(hydration.fieldConfidence);
        setLastParseConfidenceTier(hydration.parseConfidenceTier);
      } catch (e: unknown) {
        const c = parseLoadWorkspaceDraftVersionConflict(e);
        if (c && isDraftWorkspace) {
          setDraftConflict({ serverVersion: c.server_version });
          setToolbarMessage({
            text: "Draft was modified elsewhere — reload before parsing again.",
            tone: "warning",
          });
        } else {
          const msg = e instanceof Error ? e.message : "PDF parse failed";
          setToolbarMessage({ text: msg, tone: "error" });
        }
      } finally {
        setParseBusy(false);
      }
    },
    [
      canWorkspaceParsePdf,
      loadIsCancelled,
      hasIntakeThread,
      intakeThreadId,
      internalNotes,
      isManual,
      loadIdFromRoute,
      isDraftWorkspace,
      draftIdFromRoute,
      workspaceDraft,
      replaceWorkspacePdfPreviewUrl,
      getParseHydrationCallbacks,
      loadNumber,
      hazmat,
      palletCaseCount,
      customsBrokerId,
      status,
      navigate,
      driverId,
      truckId,
      trailerId,
      syncParseProvenanceFromMerged,
    ],
  );

  useOperationalRefresh({
    intervalMs: null,
    enabled: workspaceMode !== "manual" && Number.isFinite(loadIdFromRoute) && !loading,
    isDirty: formDirty || reparseDialogOpen || Boolean(reparseProposal),
    onRefresh: () => void refreshLoadFromServer(),
  });

  useEffect(() => {
    if (workspaceMode === "manual" && isManualCreate && !draftIdFromRoute) {
      let cancelled = false;
      setLoading(true);
      setError(null);
      Promise.all([
        listCustomsBrokers({ page: 1, size: 200, include_inactive: false }),
        listBrokers({ page: 1, size: 200, sort: "name_asc" }),
        listDrivers({ limit: 500, include_inactive: false }),
        listTrucks({ page: 1, size: 200, status: ["active"] }),
        listTrailers({ page: 1, size: 200, status: ["active"] }),
      ])
        .then(([customsPaged, brPaged, dr, trk, trl]) => {
          if (cancelled) return;
          setCustomsBrokers(customsPaged.items || []);
          setFreightBrokers(brPaged.items || []);
          setDrivers(dr);
          setTrucks(trk.items || []);
          setTrailers(trl.items || []);
        })
        .catch((e) => {
          if (!cancelled) {
            setError((e as Error)?.message || "Failed to load workspace catalogs");
          }
        })
        .finally(() => {
          if (!cancelled) setLoading(false);
        });
      return () => {
        cancelled = true;
      };
    }

    if (workspaceMode === "manual" && isDraftWorkspace && draftIdFromRoute) {
      let cancelled = false;
      setLoading(true);
      setError(null);
      const draftId = draftIdFromRoute;
      Promise.all([
        getLoadWorkspaceDraft(draftId),
        listCustomsBrokers({ page: 1, size: 200, include_inactive: false }),
        listBrokers({ page: 1, size: 200, sort: "name_asc" }),
        listDrivers({ limit: 500, include_inactive: false }),
        listTrucks({ page: 1, size: 200, status: ["active"] }),
        listTrailers({ page: 1, size: 200, status: ["active"] }),
      ])
        .then(([draft, customsPaged, brPaged, dr, trk, trl]) => {
          if (cancelled) return;
          if (draft.status !== "draft") {
            setError(workspaceDraftClosedMessage(draft.status));
            setWorkspaceDraft(draft);
            return;
          }
          applyWorkspaceDraft(draft, { restorePdf: true });
          setCustomsBrokers(customsPaged.items || []);
          setFreightBrokers(brPaged.items || []);
          setDrivers(dr);
          setTrucks(trk.items || []);
          setTrailers(trl.items || []);
        })
        .catch((e) => {
          if (!cancelled) setError((e as Error)?.message || "Failed to load workspace draft");
        })
        .finally(() => {
          if (!cancelled) setLoading(false);
        });
      return () => {
        cancelled = true;
      };
    }

    if (!Number.isFinite(loadIdFromRoute)) {
      setLoading(false);
      setError("Invalid load ID");
      return;
    }

    let cancelled = false;
    setLoading(true);
    setError(null);
    const lid = loadIdFromRoute;
    Promise.all([
      getLoad(lid),
      listCustomsBrokers({ page: 1, size: 200, include_inactive: false }),
      listBrokers({ page: 1, size: 200, sort: "name_asc" }),
      listDrivers({ limit: 500, include_inactive: false }),
      listTrucks({ page: 1, size: 200, status: ["active"] }),
      listTrailers({ page: 1, size: 200, status: ["active"] }),
      getLoadNotes(lid).catch(() => [] as LoadNote[]),
    ])
      .then(([l, customsPaged, brPaged, dr, trk, trl, notes]) => {
        if (cancelled) return;
        setLoad(l);
        void applyLoadDetailToWorkspace(l);
        setCustomsBrokers(customsPaged.items || []);
        setFreightBrokers(brPaged.items || []);
        setDrivers(dr);
        setTrucks(trk.items || []);
        setTrailers(trl.items || []);
        setLoadNotes(Array.isArray(notes) ? notes : []);
      })
      .catch((e) => {
        if (!cancelled) setError(e?.message || "Failed to load");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [
    workspaceMode,
    loadIdFromRoute,
    hydrateFromLoad,
    isManualCreate,
    isDraftWorkspace,
    draftIdFromRoute,
    navigate,
    applyWorkspaceDraft,
    applyLoadDetailToWorkspace,
  ]);

  useEffect(() => {
    createLoadPromotionIdempotencyKeyRef.current = null;
  }, [draftIdFromRoute]);

  useEffect(() => {
    if (workspaceMode !== "intake" || !hasIntakeThread) {
      setIntakeMessages([]);
      setIntakeThread(null);
      setIntakeError(null);
      setIntakeLoading(false);
      return;
    }
    let cancelled = false;
    setIntakeLoading(true);
    setIntakeError(null);
    Promise.all([
      getEmailThreadMessages(intakeThreadId),
      getEmailThread(intakeThreadId),
    ])
      .then(([msgs, thread]) => {
        if (cancelled) return;
        setIntakeMessages(msgs ?? []);
        setIntakeThread(thread);
      })
      .catch((err: unknown) => {
        if (!cancelled) setIntakeError(err instanceof Error ? err.message : "Failed to load thread");
      })
      .finally(() => {
        if (!cancelled) setIntakeLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [workspaceMode, hasIntakeThread, intakeThreadId]);

  useEffect(() => {
    brokerIdRef.current = brokerId;
    if (!brokerId) {
      setBrokerContacts([]);
      return;
    }
    const requestedBrokerId = brokerId;
    let active = true;
    listBrokerContacts(requestedBrokerId, { page: 1, size: 200, include_archived: false })
      .then((p) => {
        if (!active || brokerIdRef.current !== requestedBrokerId) return;
        setBrokerContacts(p.items || []);
      })
      .catch(() => {
        if (!active || brokerIdRef.current !== requestedBrokerId) return;
        setBrokerContacts([]);
      });
    return () => {
      active = false;
    };
  }, [brokerId]);

  const intakeProposed = useMemo((): IntakeProposedFields | null => {
    if (workspaceMode !== "intake" || !intakeThread) return null;
    return {
      ...emptyIntakeProposed(),
      brokerNameSnapshot: intakeThread.linked_broker_name ?? null,
      pickupDeliverySummary: intakeThread.pickup_delivery_summary ?? null,
    };
  }, [workspaceMode, intakeThread]);

  const contextSummary = useMemo(() => {
    if (!load) return "";
    return [
      load.broker_match_method && `Match: ${load.broker_match_method.replace(/_/g, " ")}`,
      load.broker_match_confidence_tier && `Tier ${load.broker_match_confidence_tier}`,
    ]
      .filter(Boolean)
      .join(" · ");
  }, [load]);

  const contextStops = useMemo(() => {
    if (!load?.stops?.length) return [];
    return sortStops(load.stops);
  }, [load]);

  const sortedDraftStops = useMemo(
    () => [...draftStops].sort((a, b) => (a.sequence ?? 0) - (b.sequence ?? 0)),
    [draftStops],
  );

  const verificationTabIndex = useMemo(
    () => buildVerificationTabIndexMap(sortedDraftStops),
    [sortedDraftStops],
  );

  const workspacePersistParams = (): LoadPersistParams => ({
    loadNumber,
    brokerId,
    brokerContactId,
    brokerNameSnapshot,
    brokerContactNameSnapshot,
    brokerContactPhoneSnapshot,
    brokerContactExtensionSnapshot,
    brokerContactEmailSnapshot,
    brokerLoadReference,
    loadReferences,
    mode: freightMode,
    equipmentType,
    trailerType,
    trailerSize,
    commodity,
    estimatedWeight,
    hazmat,
    temperatureRequirement,
    palletCaseCount,
    rate,
    customerRate,
    miles,
    driverId,
    truckId,
    trailerAssetId: trailerId,
    customsBrokerId,
    internalNotes,
    draftStops,
    parseManualOverrideKeys: [...parseHydrationRef.current.manualOverrideKeys],
  });

  const buildWorkspacePersistPayload = () => buildLoadPersistPayload(workspacePersistParams());

  function currentWorkspaceFields(): WorkspaceDraftFields {
    const p = workspacePersistParams();
    return {
      status,
      loadNumber: p.loadNumber,
      brokerId: p.brokerId,
      brokerContactId: p.brokerContactId,
      brokerNameSnapshot: p.brokerNameSnapshot,
      brokerContactNameSnapshot: p.brokerContactNameSnapshot,
      brokerContactPhoneSnapshot: p.brokerContactPhoneSnapshot,
      brokerContactExtensionSnapshot: p.brokerContactExtensionSnapshot,
      brokerContactEmailSnapshot: p.brokerContactEmailSnapshot,
      brokerLoadReference: p.brokerLoadReference,
      loadReferences: p.loadReferences ?? [],
      freightMode: p.mode,
      equipmentType: p.equipmentType,
      trailerType: p.trailerType,
      trailerSize: p.trailerSize,
      commodity: p.commodity,
      estimatedWeight: p.estimatedWeight,
      hazmat: p.hazmat,
      temperatureRequirement: p.temperatureRequirement,
      palletCaseCount: p.palletCaseCount,
      rate: p.rate,
      customerRate: p.customerRate,
      miles: p.miles,
      driverId: p.driverId ?? null,
      truckId: p.truckId ?? null,
      trailerAssetId: p.trailerAssetId ?? null,
      customsBrokerId: p.customsBrokerId,
      internalNotes: p.internalNotes,
      draftStops: p.draftStops,
    };
  }

  /** Always read latest form state — gate must not use a stale useCallback closure after parse hydration. */
  const currentWorkspaceFieldsRef = useRef(currentWorkspaceFields);
  currentWorkspaceFieldsRef.current = currentWorkspaceFields;

  const hasParsedPdfIntoDraft = draftHasParsedPdf(workspaceDraft, parseHydrationRef.current);
  const manualCreateHardMissing = listManualCreateHardMissing(currentWorkspaceFields());
  const createSoftNotProvided = listCreateLoadSoftNotProvided(
    currentWorkspaceFields(),
    freightBrokers,
  );
  const createUnderButtonLine = hasParsedPdfIntoDraft
    ? formatSoftNotProvidedLine(createSoftNotProvided)
    : formatManualHardMissingLine(manualCreateHardMissing);
  const createLoadBlockedByHardGate =
    !hasParsedPdfIntoDraft && manualCreateHardMissing.length > 0;
  const createLoadBlockedByDuplicate =
    duplicateReview !== null || (softDuplicateReview !== null && !acknowledgeSoftDuplicate);

  async function discardEphemeralWorkspaceDraft() {
    const id = workspaceDraft?.id;
    if (!id || draftSavedForLaterRef.current) return;
    if (draftHasReadyRateConfirmationPdf(workspaceDraft)) return;
    try {
      await discardLoadWorkspaceDraft(id, { discard_reason: "duplicate_review_dismissed" });
    } catch {
      /* best effort — list may still show draft until refresh if discard failed */
    }
    setWorkspaceDraft(null);
    if (draftIdFromRoute === id) {
      navigate(OPS.LOAD_NEW, { replace: true });
    }
  }

  function closeDuplicateLoadGate() {
    setDuplicateReview(null);
    pendingWorkspaceParseRef.current = null;
    void discardEphemeralWorkspaceDraft();
    setToolbarMessage(null);
  }

  function startReparseOnExistingLoad(match: DuplicateLoadCandidate, file: File) {
    setDuplicateReview(null);
    pendingWorkspaceParseRef.current = null;
    void discardEphemeralWorkspaceDraft();
    setToolbarMessage(null);
    navigate(OPS.LOAD_DETAIL(match.load_id), {
      state: { reparseRateConfirmationFile: file } satisfies DuplicateLoadParseGateLocationState,
    });
  }

  async function flushPendingWorkspaceParseToDraft(
    draftId: string,
    draft: LoadWorkspaceDraft,
    continueAnyway = false,
  ): Promise<LoadWorkspaceDraft> {
    const pending = pendingWorkspaceParseRef.current;
    if (!pending) return draft;
    const persisted = await parseLoadWorkspaceDraftDocument(draftId, pending.file, {
      expectedConcurrencyVersion: draft.concurrency_version,
      continueAnyway,
    });
    const duplicateCandidates = duplicateLoadCandidatesFromParse(persisted.parse);
    if (duplicateCandidates !== null) {
      setDuplicateReview({ file: pending.file, candidates: duplicateCandidates });
      throw new Error("LOAD_RATE_CONFIRMATION_DUPLICATE");
    }
    const saved = await persistWorkspaceDraftAfterParse({
      draftId,
      draftVersion: persisted.draft.concurrency_version,
      res: pending.res,
      summary: pending.summary,
      workspaceAtParseStart: pending.workspaceAtParseStart,
      status: pending.status,
      seed: pending.seed,
      updateDraft: updateLoadWorkspaceDraft,
      buildDraftJson: buildWorkspaceDraftJson,
    });
    pendingWorkspaceParseRef.current = null;
    setWorkspaceReferenceText(pending.res.raw_text || "");
    return {
      ...persisted.draft,
      concurrency_version: saved.concurrency_version,
      draft_json: saved.draft_json ?? persisted.draft.draft_json,
    };
  }

  async function ensureServerDraft(
    options: { syncRoute?: boolean } = {},
  ): Promise<{ id: string; draft: LoadWorkspaceDraft }> {
    const syncRoute = options.syncRoute !== false;
    if (workspaceDraft?.status === "draft" && workspaceDraft.id) {
      const id = workspaceDraft.id;
      if (syncRoute && draftIdFromRoute !== id) {
        navigate(OPS.LOAD_DRAFT(id), { replace: true });
      }
      return { id, draft: workspaceDraft };
    }
    if (draftIdFromRoute && workspaceDraft) {
      return { id: draftIdFromRoute, draft: workspaceDraft };
    }
    const created = await createLoadWorkspaceDraft({
      source_channel: "manual",
      draft_json: buildWorkspaceDraftJson({ ...workspacePersistParams(), status }),
    });
    setWorkspaceDraft(created);
    if (syncRoute) {
      navigate(OPS.LOAD_DRAFT(created.id), { replace: true });
    }
    return { id: created.id, draft: created };
  }

  const closeCommercialGate = useCallback((outcome: WorkspaceCommercialGateOutcome) => {
    setCommercialGatePrompt(null);
    const resolve = commercialGateResolverRef.current;
    commercialGateResolverRef.current = null;
    resolve?.(outcome);
  }, []);

  const requestWorkspaceCommercialGate = useCallback(
    (mode: "create" | "save"): Promise<WorkspaceCommercialGateOutcome> => {
      const prompt = resolveWorkspaceCommercialGatePrompt(
        currentWorkspaceFieldsRef.current(),
        freightBrokers,
        mode,
      );
      if (prompt.outcome === "blocked") {
        window.alert(prompt.alertMessage);
        return Promise.resolve("blocked");
      }
      return new Promise((resolve) => {
        commercialGateResolverRef.current = resolve;
        setCommercialGatePrompt({ message: prompt.message, mode: prompt.mode });
      });
    },
    [freightBrokers],
  );

  const showMarkReadyAction =
    load != null &&
    (workspaceMode === "detail" || workspaceMode === "intake") &&
    (load.status || "").toLowerCase() === "draft";

  const showCancelLoadAction =
    load != null &&
    (workspaceMode === "detail" || workspaceMode === "intake") &&
    ["draft", "ready"].includes((load.status || "").toLowerCase());

  function formatLoadCancelError(err: unknown): string {
    if (!(err instanceof Error)) return "Could not cancel load.";
    const raw = err.message?.trim() || "";
    try {
      const parsed = JSON.parse(raw) as { detail?: unknown };
      const detail = parsed.detail;
      if (detail && typeof detail === "object" && detail !== null && !Array.isArray(detail)) {
        const code = (detail as { code?: string }).code;
        switch (code) {
          case "LOAD_CANCEL_ACTIVE_TRIP_EXECUTION":
            return "This load is active on an assigned or in-progress trip. Close custody on the trip before cancelling commercially.";
          case "LOAD_CANCEL_UNRESOLVED_CUSTODY":
            return "Custody must be resolved (unknown or delivered) before commercial cancel.";
          case "LOAD_CANCEL_STATUS_NOT_ALLOWED":
            return "This load status cannot be cancelled from here.";
          default:
            break;
        }
        const msg =
          typeof (detail as { detail?: unknown }).detail === "string"
            ? (detail as { detail: string }).detail
            : null;
        if (msg) return msg;
      }
    } catch {
      /* use raw */
    }
    if (raw.length > 0 && raw.length < 400) return raw;
    return "Could not cancel load.";
  }

  async function onCancelLoad() {
    if (!load) return;
    const reason = window.prompt("Cancellation reason (required):");
    if (reason == null) return;
    const trimmed = reason.trim();
    if (!trimmed) {
      setToolbarMessage({ text: "Cancellation reason is required.", tone: "warning" });
      return;
    }
    const ok = window.confirm(
      "Cancel this commercial load?\n\nThe load record, trip memberships, and custody history are preserved. This does not delete the load or post payroll adjustments.\n\nContinue?",
    );
    if (!ok) return;
    const expectedVersion = load.concurrency_version ?? 1;
    setCancelLoadBusy(true);
    setToolbarMessage(null);
    setError(null);
    try {
      await cancelLoad(load.id, expectedVersion, trimmed);
      navigate(OPS.LOADS, { replace: true });
    } catch (e: unknown) {
      const mc = parseLoadVersionConflict(e);
      if (mc) {
        setServerConflict({
          serverVersion: mc.server_version,
          serverSnapshot: mc.server_snapshot,
        });
        setToolbarMessage({ text: "Cancel conflicted — reload and retry.", tone: "warning" });
        if (mc.server_snapshot) {
          setLoad(mc.server_snapshot);
          await applyLoadDetailToWorkspace(mc.server_snapshot);
        }
      } else {
        setToolbarMessage({ text: formatLoadCancelError(e), tone: "error" });
      }
    } finally {
      setCancelLoadBusy(false);
    }
  }

  async function onDiscardDraft() {
    if (!isDraftEditable) return;
    if (isLocalNewDraft) {
      navigate(OPS.LOADS, { replace: true });
      return;
    }
    if (!draftIdFromRoute) return;
    const confirmed = window.confirm(
      "Discard this draft? Saved data and the PDF will be removed. This cannot be undone.",
    );
    if (!confirmed) return;
    setSaving(true);
    setToolbarMessage(null);
    try {
      await discardLoadWorkspaceDraft(draftIdFromRoute, { discard_reason: "operator_discard" });
      navigate(OPS.LOADS, { replace: true });
    } catch (e: unknown) {
      setToolbarMessage({ text: formatApiErrorMessage(e, "Could not discard draft"), tone: "error" });
    } finally {
      setSaving(false);
    }
  }

  async function onSaveDraft() {
    if (!isDraftEditable) return;
    setSaving(true);
    setToolbarMessage(null);
    setDraftConflict(null);
    try {
      const { id, draft } = await ensureServerDraft();
      let activeDraft = draft;
      try {
        activeDraft = await flushPendingWorkspaceParseToDraft(id, draft);
      } catch (e: unknown) {
        if (e instanceof Error && e.message === "LOAD_RATE_CONFIRMATION_DUPLICATE") {
          setToolbarMessage({ text: "This PDF matches an existing load.", tone: "warning" });
          return;
        }
        throw e;
      }
      setWorkspaceDraft(activeDraft);
      const updated = await updateLoadWorkspaceDraft(id, {
        expected_concurrency_version: activeDraft.concurrency_version,
        draft_json: buildWorkspaceDraftJson({ ...workspacePersistParams(), status }),
      });
      applyWorkspaceDraft(updated, { restorePdf: true });
      draftSavedForLaterRef.current = true;
      if (draftIdFromRoute !== id) {
        navigate(OPS.LOAD_DRAFT(id), { replace: true });
      }
      setToolbarMessage({
        text: "Draft saved for later. Use Create load when you are ready to assign it.",
        tone: "success",
      });
    } catch (e: unknown) {
      const c = parseLoadWorkspaceDraftVersionConflict(e);
      if (c) {
        setDraftConflict({ serverVersion: c.server_version });
        setToolbarMessage({
          text: "Draft was modified elsewhere — see conflict details above.",
          tone: "warning",
        });
      } else {
        setToolbarMessage({ text: formatApiErrorMessage(e, "Could not save draft"), tone: "error" });
      }
    } finally {
      setSaving(false);
    }
  }

  async function onReloadDraftVersion() {
    if (!draftIdFromRoute) return;
    const confirmed = window.confirm(
      "Reload the server draft? Unsaved changes in this tab will be replaced with the server version.",
    );
    if (!confirmed) return;
    setSaving(true);
    setToolbarMessage(null);
    setDraftConflict(null);
    try {
      const remote = await getLoadWorkspaceDraft(draftIdFromRoute);
      if (remote.status !== "draft") {
        setError("This workspace draft is no longer editable.");
        return;
      }
      applyWorkspaceDraft(remote, { restorePdf: true });
      setToolbarMessage({ text: "Loaded latest draft from server.", tone: "neutral" });
    } catch (e: unknown) {
      setToolbarMessage({ text: formatApiErrorMessage(e, "Could not reload draft"), tone: "error" });
    } finally {
      setSaving(false);
    }
  }

  async function onPromoteDraft() {
    if (!isDraftEditable) return;
    if (createLoadBlockedByHardGate) {
      setToolbarMessage({
        text: createUnderButtonLine ?? "Complete required fields before creating a load.",
        tone: "warning",
      });
      return;
    }
    if (!hasParsedPdfIntoDraft) {
      const createGate = await requestWorkspaceCommercialGate("create");
      if (createGate === "cancelled") return;
    }
    setSaving(true);
    setToolbarMessage(null);
    setDraftConflict(null);
    try {
      const { id, draft } = await ensureServerDraft({ syncRoute: false });
      let activeDraft = draft;
      try {
        activeDraft = await flushPendingWorkspaceParseToDraft(id, draft, acknowledgeSoftDuplicate);
      } catch (e: unknown) {
        if (e instanceof Error && e.message === "LOAD_RATE_CONFIRMATION_DUPLICATE") {
          setToolbarMessage({ text: "This PDF matches an existing load.", tone: "warning" });
          return;
        }
        throw e;
      }
      setWorkspaceDraft(activeDraft);
      const saved = await updateLoadWorkspaceDraft(id, {
        expected_concurrency_version: activeDraft.concurrency_version,
        draft_json: buildWorkspaceDraftJson({ ...workspacePersistParams(), status }),
      });
      applyWorkspaceDraft(saved);
      if (!createLoadPromotionIdempotencyKeyRef.current) {
        createLoadPromotionIdempotencyKeyRef.current = crypto.randomUUID();
      }
      const result = await promoteLoadWorkspaceDraft(id, {
        expected_concurrency_version: saved.concurrency_version,
        promotion_idempotency_key: createLoadPromotionIdempotencyKeyRef.current,
        acknowledge_soft_rate_confirmation_duplicate: acknowledgeSoftDuplicate,
      });
      const loadId = Number(result.load_id);
      if (!Number.isFinite(loadId) || loadId <= 0) {
        throw new Error("Create load succeeded but the server did not return a load id.");
      }
      navigate(OPS.DASHBOARD, { replace: true });
    } catch (e: unknown) {
      const c = parseLoadWorkspaceDraftVersionConflict(e);
      if (c) {
        setDraftConflict({ serverVersion: c.server_version });
        setToolbarMessage({
          text: "Draft was modified elsewhere — save or reload before creating the load.",
          tone: "warning",
        });
      } else if (e instanceof Error) {
        let duplicateCode: string | null = null;
        let duplicateCandidates: DuplicateLoadCandidate[] = [];
        try {
          const parsed = JSON.parse(e.message || "") as {
            detail?: { code?: string; candidates?: DuplicateLoadCandidate[] };
          };
          const detail = parsed.detail;
          if (detail && typeof detail === "object") {
            duplicateCode = typeof detail.code === "string" ? detail.code : null;
            duplicateCandidates = Array.isArray(detail.candidates) ? detail.candidates : [];
          }
        } catch {
          /* not a structured API error */
        }
        if (duplicateCode === "LOAD_RATE_CONFIRMATION_DUPLICATE_SOFT") {
          setSoftDuplicateReview({ candidates: duplicateCandidates });
          setAcknowledgeSoftDuplicate(false);
          setToolbarMessage({
            text: "Another load uses this broker reference. Open the existing load or confirm this is a different load.",
            tone: "warning",
          });
        } else if (duplicateCode === "LOAD_RATE_CONFIRMATION_DUPLICATE") {
          setToolbarMessage({
            text: "This load already exists. Open the existing load from the list.",
            tone: "error",
          });
        } else {
          setToolbarMessage({ text: formatApiErrorMessage(e, "Could not create load"), tone: "error" });
        }
      } else {
        setToolbarMessage({ text: formatApiErrorMessage(e, "Could not create load"), tone: "error" });
      }
    } finally {
      setSaving(false);
    }
  }

  async function onReloadServerVersion() {
    if (!load) return;
    setSaving(true);
    setToolbarMessage(null);
    setServerConflict(null);
    try {
      const [remote, notes] = await Promise.all([
        getLoad(load.id),
        getLoadNotes(load.id).catch(() => [] as LoadNote[]),
      ]);
      setLoad(remote);
      await applyLoadDetailToWorkspace(remote);
      setLoadNotes(Array.isArray(notes) ? notes : []);
      setToolbarMessage({ text: "Loaded latest from server.", tone: "neutral" });
    } catch (e: unknown) {
      setToolbarMessage({ text: (e as Error)?.message || "Could not reload", tone: "error" });
    } finally {
      setSaving(false);
    }
  }

  function rememberReparseUndo(field: string, restore: () => void) {
    if (!reparseFieldUndoRef.current.has(field)) reparseFieldUndoRef.current.set(field, restore);
  }

  function dismissReparseReview() {
    setReparseDialogOpen(false);
  }

  function cancelReparseReview() {
    for (const restore of reparseFieldUndoRef.current.values()) restore();
    reparseFieldUndoRef.current.clear();
    setReparseDialogOpen(false);
    setReparseProposal(null);
    setReparseFile(null);
    setReparseReason("");
    setToolbarMessage({ text: "Re-parse cancelled. Nothing was changed.", tone: "neutral" });
  }

  function applyReparseChange(change: LoadReparseChange) {
    if (change.editable !== true) return;
    const field = change.field.replace(/^extracted\./, "");
    const text =
      change.revised_value == null
        ? ""
        : typeof change.revised_value === "object"
          ? JSON.stringify(change.revised_value)
          : String(change.revised_value);
    const stop = field.match(/^stops\[(\d+)\]\.([a-z0-9_]+)$/);
    const reference = field.match(/^references\[(\d+)\]\.(kind|value)$/);
    const stopKeys = new Set([
      "stop_type",
      "facility_name",
      "street",
      "city",
      "state_or_province",
      "postal_code",
      "country",
      "reference_number",
      "appointment_type",
      "appointment_date",
      "appointment_time_text",
      "notes",
    ]);
    if (stop) {
      const index = Number(stop[1]);
      const key = stop[2];
      if (!stopKeys.has(key) || !draftStops[index]) return;
      const previousStopValue = draftStops[index][key as keyof (typeof draftStops)[number]];
      rememberReparseUndo(change.field, () =>
        setDraftStops((prev) =>
          prev.map((row, i) => (i === index ? ({ ...row, [key]: previousStopValue } as typeof row) : row)),
        ),
      );
      setDraftStops((prev) =>
        prev.map((row, i) => (i === index ? ({ ...row, [key]: text || null } as typeof row) : row)),
      );
    } else if (reference) {
      const index = Number(reference[1]);
      const key = reference[2] as "kind" | "value";
      if (!loadReferences[index]) return;
      const previousReferenceValue = loadReferences[index][key];
      rememberReparseUndo(change.field, () =>
        setLoadReferences((prev) => prev.map((row, i) => (i === index ? { ...row, [key]: previousReferenceValue } : row))),
      );
      setLoadReferences((prev) => prev.map((row, i) => (i === index ? { ...row, [key]: text } : row)));
    } else if (field === "rate") {
      const previous = rate;
      rememberReparseUndo(change.field, () => setRateTracked(previous));
      setRateTracked(text);
    } else if (field === "customer_rate") {
      return;
    } else if (field === "broker_load_reference") {
      const previous = brokerLoadReference;
      rememberReparseUndo(change.field, () => setBrokerLoadReference(previous));
      setBrokerLoadReference(text);
    } else if (field === "temperature_requirement") {
      const previous = temperatureRequirement;
      rememberReparseUndo(change.field, () => setTemperatureRequirement(previous));
      setTemperatureRequirement(text);
    } else if (field === "mode") {
      const previous = freightMode;
      rememberReparseUndo(change.field, () => setFreightMode(previous));
      setFreightMode(text);
    } else if (field === "equipment_type") {
      const previous = equipmentType;
      rememberReparseUndo(change.field, () => setEquipmentType(previous));
      setEquipmentType(text);
    } else if (field === "trailer_type") {
      const previous = trailerType;
      rememberReparseUndo(change.field, () => setTrailerType(previous));
      setTrailerType(text);
    } else if (field === "trailer_size") {
      const previous = trailerSize;
      rememberReparseUndo(change.field, () => setTrailerSize(previous));
      setTrailerSize(text);
    } else if (field === "commodity") {
      const previous = commodity;
      rememberReparseUndo(change.field, () => setCommodity(previous));
      setCommodity(text);
    } else if (field === "estimated_weight") {
      const previous = estimatedWeight;
      rememberReparseUndo(change.field, () => setEstimatedWeight(previous));
      setEstimatedWeight(text);
    } else if (field === "miles") {
      const previous = miles;
      rememberReparseUndo(change.field, () => setMilesTracked(previous));
      setMilesTracked(text);
    } else if (field === "broker_name_snapshot") {
      const previous = brokerNameSnapshot;
      rememberReparseUndo(change.field, () => setBrokerNameSnapshot(previous));
      setBrokerNameSnapshot(text);
    } else if (field === "broker_contact_name_snapshot") {
      const previous = brokerContactNameSnapshot;
      rememberReparseUndo(change.field, () => setBrokerContactNameSnapshot(previous));
      setBrokerContactNameSnapshot(text);
    } else if (field === "broker_contact_phone_snapshot") {
      const previous = brokerContactPhoneSnapshot;
      rememberReparseUndo(change.field, () => setBrokerContactPhoneSnapshot(previous));
      setBrokerContactPhoneSnapshot(text);
    } else if (field === "broker_contact_extension_snapshot") {
      const previous = brokerContactExtensionSnapshot;
      rememberReparseUndo(change.field, () => setBrokerContactExtensionSnapshot(previous));
      setBrokerContactExtensionSnapshot(text);
    } else if (field === "broker_contact_email_snapshot") {
      const previous = brokerContactEmailSnapshot;
      rememberReparseUndo(change.field, () => setBrokerContactEmailSnapshot(previous));
      setBrokerContactEmailSnapshot(text);
    } else if (field === "pallet_case_count") {
      const previous = palletCaseCount;
      rememberReparseUndo(change.field, () => setPalletCaseCount(previous));
      setPalletCaseCount(text);
    }
    else if (field === "hazmat_flag") {
      const normalized = text.trim().toLowerCase();
      const next = normalized === "true" || normalized === "yes" ? "yes" : normalized === "false" || normalized === "no" ? "no" : null;
      if (next == null) return;
      const previous = hazmat;
      rememberReparseUndo(change.field, () => setHazmat(previous));
      setHazmat(next);
    } else return;
  }

  function undoReparseField(change: LoadReparseChange) {
    const restore = reparseFieldUndoRef.current.get(change.field);
    if (!restore) return;
    restore();
    reparseFieldUndoRef.current.delete(change.field);
  }

  async function onAttachRevisedPdf(file: File) {
    if (!load || loadIsCancelled) return;
    setAttachBusy(true);
    setToolbarMessage(null);
    try {
      const result = await attachRevisedRateConfirmation(load.id, file);
      setAttachRevisionEpoch((n) => n + 1);
      const pdf = await fetchLoadRateConfirmationPdfObjectUrl(load.id);
      setRevisedPdfPaths(
        Array.from({ length: pdf.revisedCount }, (_, index) => ({
          href: loadRevisedRateConfirmationPdfDownloadPath(load.id, index + 1),
          label: `Revised RC ${index + 1}`,
        })),
      );
      setToolbarMessage({
        text: result.stored_new
          ? `${result.message} (revision ${result.revision_index ?? result.revised_count})`
          : result.message,
        tone: result.stored_new ? "success" : "neutral",
      });
    } catch (e: unknown) {
      setToolbarMessage({
        text: formatApiErrorMessage(e, "Could not attach that PDF"),
        tone: "error",
      });
    } finally {
      setAttachBusy(false);
    }
  }

  async function onReparsePdf(file: File) {
    if (!load || loadIsCancelled) return;
    // A new attempt invalidates the previous PDF proposal, even if parsing fails.
    for (const restore of reparseFieldUndoRef.current.values()) restore();
    reparseFieldUndoRef.current.clear();
    setReparseProposal(null);
    setReparseFile(null);
    setReparseReason("");
    setReparseDialogOpen(false);
    setParseBusy(true);
    setToolbarMessage(null);
    try {
      const proposal = await reparseLoadRateConfirmation(load.id, file);
      setReparseFile(file);
      setReparseProposal(proposal);
      setReparseReason("");
      setReparseDialogOpen(true);
    } catch (e: unknown) {
      setToolbarMessage({ text: formatApiErrorMessage(e, "Could not re-parse that PDF"), tone: "error" });
    } finally {
      setParseBusy(false);
    }
  }

  useEffect(() => {
    const st = location.state as DuplicateLoadParseGateLocationState | null;
    const file = st?.reparseRateConfirmationFile;
    if (!file) return;
    queuedReparseFileRef.current = file;
    navigate(`${location.pathname}${location.search}`, { replace: true, state: null });
  }, [location.pathname, location.search, location.state, navigate]);

  useEffect(() => {
    if (workspaceMode !== "detail" || !load || loadIsCancelled) return;
    const file = queuedReparseFileRef.current;
    if (!file) return;
    queuedReparseFileRef.current = null;
    void onReparsePdf(file);
  }, [workspaceMode, load, loadIsCancelled, load?.id]);

  async function onSave() {
    if (!load || loadIsCancelled) return;
    const stopErr = validateDraftStopsClassifiedForSave(draftStops);
    if (stopErr) {
      setToolbarMessage({ text: stopErr, tone: "warning" });
      return;
    }
    const expectedVersion = load.concurrency_version ?? 1;
    const reason = reparseReason.trim();
    const storeRevisedPdf = Boolean(
      reparseProposal &&
        reparseFile &&
        (!reparseProposal.acknowledgement_required || reason.length >= 3),
    );
    const reparseSavedFormOnly =
      Boolean(reparseProposal && reparseFile) && !storeRevisedPdf;
    setSaving(true);
    setSaveSucceeded(false);
    setToolbarMessage(null);
    setError(null);
    try {
      const payload = {
        ...buildWorkspacePersistPayload(),
        expected_concurrency_version: expectedVersion,
      };
      const updated = storeRevisedPdf
        ? await saveLoadReparse(
            load.id,
            reparseFile!,
            reparseProposal!.revised_parse,
            payload,
            reparseProposal!.integrity,
            reparseProposal!.expires_at,
            Boolean(reparseProposal!.acknowledgement_required),
            reason,
          )
        : await updateLoad(load.id, payload);
      setReparseProposal(null);
      setReparseFile(null);
      setReparseReason("");
      setReparseDialogOpen(false);
      if (storeRevisedPdf) {
        setRevisedPdfPaths((prev) => [
          ...prev,
          {
            href: loadRevisedRateConfirmationPdfDownloadPath(load.id, prev.length + 1),
            label: `Revised PDF ${prev.length + 1}`,
          },
        ]);
      }
      setLoad(updated);
      await applyLoadDetailToWorkspace(updated);
      setSaveSucceeded(true);
      setServerConflict(null);
      if (reparseSavedFormOnly) {
        setToolbarMessage({
          text:
            "Load saved from the form and verified JSON was updated. Enter a reason (3+ characters) in the re-parse dialog before saving if you also need to store this PDF revision.",
          tone: "warning",
        });
      }
    } catch (e: unknown) {
      setSaveSucceeded(false);
      const c = parseLoadVersionConflict(e);
      if (c) {
        setServerConflict({
          serverVersion: c.server_version,
          serverSnapshot: c.server_snapshot,
        });
        setToolbarMessage({
          text: "Load was modified elsewhere — see conflict details above.",
          tone: "warning",
        });
      } else {
        setToolbarMessage({ text: formatApiErrorMessage(e, "Save failed"), tone: "error" });
      }
    } finally {
      setSaving(false);
    }
  }

  async function onMarkReady() {
    if (!load || loadIsCancelled) return;
    const expectedVersion = load.concurrency_version ?? 1;
    setMarkReadyBusy(true);
    setToolbarMessage(null);
    setError(null);
    try {
      const afterSave = await updateLoad(load.id, {
        ...buildWorkspacePersistPayload(),
        expected_concurrency_version: expectedVersion,
      });
      setLoad(afterSave);
      await applyLoadDetailToWorkspace(afterSave);
      setServerConflict(null);
      try {
        const ready = await markLoadReady(load.id, afterSave.concurrency_version ?? 1);
        setLoad(ready);
        await applyLoadDetailToWorkspace(ready);
        setToolbarMessage({ text: "Load marked ready.", tone: "success" });
        setServerConflict(null);
      } catch (me: unknown) {
        const mc = parseLoadVersionConflict(me);
        if (mc) {
          setServerConflict({
            serverVersion: mc.server_version,
            serverSnapshot: mc.server_snapshot,
          });
          setToolbarMessage({
            text: "Saved, but mark ready conflicted — see details above.",
            tone: "warning",
          });
          if (mc.server_snapshot) {
            setLoad(mc.server_snapshot);
            await applyLoadDetailToWorkspace(mc.server_snapshot);
          }
        } else {
          setToolbarMessage({
            text: formatApiErrorMessage(me, "Could not mark load ready."),
            tone: "error",
          });
        }
      }
    } catch (e: unknown) {
      const c = parseLoadVersionConflict(e);
      if (c) {
        setServerConflict({
          serverVersion: c.server_version,
          serverSnapshot: c.server_snapshot,
        });
        setToolbarMessage({
          text: "Load was modified elsewhere — see conflict details above.",
          tone: "warning",
        });
      } else {
        setToolbarMessage({ text: formatApiErrorMessage(e, "Save failed"), tone: "error" });
      }
    } finally {
      setMarkReadyBusy(false);
    }
  }

  async function onCustomsBrokerSelect(ev: React.ChangeEvent<HTMLSelectElement>) {
    if (!load || load.document_snapshot_confirmed_at) return;
    const v = ev.target.value;
    const next = v === "" ? null : Number(v);
    const prev = load.customs_broker_id ?? null;
    const expectedVersion = load.concurrency_version ?? 1;
    setCustomsBrokerId(next);
    setSaving(true);
    setCustomsMessage(null);
    try {
      const updated = await updateLoad(load.id, {
        customs_broker_id: next,
        expected_concurrency_version: expectedVersion,
      });
      setLoad(updated);
      setCustomsBrokerId(updated.customs_broker_id ?? null);
      setCustomsMessage("Customs broker updated.");
      setServerConflict(null);
    } catch (e: unknown) {
      setCustomsBrokerId(prev);
      const c = parseLoadVersionConflict(e);
      if (c) {
        setServerConflict({
          serverVersion: c.server_version,
          serverSnapshot: c.server_snapshot,
        });
        setCustomsMessage("Load was modified elsewhere — see conflict details above.");
      } else {
        setCustomsMessage((e as Error)?.message || "Could not update customs broker");
      }
    } finally {
      setSaving(false);
    }
  }

  async function onConfirmSnapshot() {
    if (!load) return;
    const expectedVersion = load.concurrency_version ?? 1;
    setSaving(true);
    setCustomsMessage(null);
    try {
      const updated = await confirmLoadDocumentSnapshot(load.id, expectedVersion);
      setLoad(updated);
      await applyLoadDetailToWorkspace(updated);
      setCustomsMessage("Document snapshot confirmed.");
      setServerConflict(null);
    } catch (e: unknown) {
      const c = parseLoadVersionConflict(e);
      if (c) {
        setServerConflict({
          serverVersion: c.server_version,
          serverSnapshot: c.server_snapshot,
        });
        setCustomsMessage("Load was modified elsewhere — see conflict details above.");
      } else {
        setCustomsMessage((e as Error)?.message || "Confirm failed");
      }
    } finally {
      setSaving(false);
    }
  }

  async function onAddNote() {
    if (!load || !newNoteBody.trim()) return;
    setSaving(true);
    try {
      await addLoadNote(load.id, newNoteBody.trim());
      setNewNoteBody("");
      const notes = await getLoadNotes(load.id);
      setLoadNotes(notes);
    } catch (e: unknown) {
      setToolbarMessage({ text: (e as Error)?.message || "Could not add note", tone: "error" });
    } finally {
      setSaving(false);
    }
  }

  function updateStop(key: string, patch: Partial<DraftStop>) {
    markStopsRouteEdited();
    setDraftStops((rows) => rows.map((r) => (r._key === key ? { ...r, ...patch } : r)));
  }

  function removeStop(key: string) {
    markStopsRouteEdited();
    setDraftStops((rows) => rows.filter((r) => r._key !== key));
  }

  function addStop() {
    markStopsRouteEdited();
    const maxSeq =
      draftStops.length === 0 ? 0 : Math.max(...draftStops.map((s) => s.sequence ?? 0)) + 1;
    setDraftStops((rows) => [...rows, newDraftStop(maxSeq)]);
  }

  function moveStop(key: string, dir: -1 | 1) {
    markStopsRouteEdited();
    setDraftStops((rows) => reorderDraftStopsByKey(rows, key, dir));
  }

  const onCustomsBrokerChangeManual = (e: React.ChangeEvent<HTMLSelectElement>) => {
    const v = e.target.value;
    setCustomsBrokerId(v === "" ? null : Number(v));
  };

  if (!isManual && !isDraftWorkspace && (!idParam || !Number.isFinite(loadIdFromRoute))) {
    return (
      <div className="p-4">
        <p className="text-sm text-red-600">Invalid load ID</p>
      </div>
    );
  }

  if (loading) {
    return (
      <div className="flex min-h-[40vh] flex-col items-center justify-center gap-2 p-4 text-[var(--trk-text-muted)]">
        <div
          className="h-9 w-9 animate-spin rounded-full border-2 border-[var(--trk-border)] border-t-[var(--trk-accent)]"
          aria-hidden
        />
        <p className="text-sm">Loading…</p>
      </div>
    );
  }

  if (workspaceMode === "manual" && error) {
    return (
      <div className="p-4">
        <p className="text-sm text-red-600">{error}</p>
        <Button variant="secondary" onClick={() => navigate(OPS.LOADS)} className="mt-2">
          Back to Loads
        </Button>
      </div>
    );
  }

  if (workspaceMode !== "manual" && error) {
    return (
      <div className="p-4">
        <p className="text-sm text-red-600">{error}</p>
        <Button variant="secondary" onClick={() => navigate(OPS.LOADS)} className="mt-2">
          Back to Loads
        </Button>
      </div>
    );
  }

  if (workspaceMode !== "manual" && !load) {
    return (
      <div className="p-4">
        <p className="text-sm text-[var(--trk-text-muted)]">Load not found</p>
        <Button variant="secondary" onClick={() => navigate(OPS.LOADS)} className="mt-2">
          Back to Loads
        </Button>
      </div>
    );
  }

  const confirmed = Boolean(load?.document_snapshot_confirmed_at);
  const hasActiveDispatchTrip = load?.active_dispatch_trip_id != null;

  const lidLabel = load ? `#${load.id}` : "#—";
  const intakeQueueUrl = hasIntakeThread ? `${OPS.INTAKE}?thread=${intakeThreadId}` : OPS.INTAKE;
  const toolBtnSecondary =
    "inline-flex items-center justify-center rounded-md border border-[var(--trk-border)] bg-[var(--trk-surface)] px-3 py-1.5 text-sm font-semibold text-[var(--trk-text)] shadow-sm hover:border-[var(--trk-border-strong)] hover:bg-[var(--trk-border)] disabled:cursor-not-allowed disabled:opacity-50";
  const toolBtnPrimary =
    "inline-flex items-center justify-center rounded-md bg-[var(--trk-btn-primary)] px-3 py-1.5 text-sm font-semibold text-[var(--trk-btn-text)] shadow-sm hover:brightness-110 disabled:cursor-not-allowed disabled:opacity-50";

  /** Compare the server snapshot against the current form state; return human-readable diffs. */
  function getConflictDiffs(snap: Load): Array<{ label: string; server: string; yours: string }> {
    const f = buildWorkspacePersistPayload() as Record<string, unknown>;

    const fmt = (v: unknown, money = false): string => {
      if (v == null || v === "") return "—";
      return money ? `$${v}` : String(v);
    };

    const checks: Array<{ label: string; snapKey: keyof Load; formKey: string; money?: boolean }> = [
      { label: "TruckERP ID",   snapKey: "load_number",            formKey: "load_number" },
      { label: "Broker",        snapKey: "broker_name_snapshot",   formKey: "broker_name_snapshot" },
      { label: "Load Number",   snapKey: "broker_load_reference",  formKey: "broker_load_reference" },
      { label: "Rate",          snapKey: "rate",                   formKey: "rate",          money: true },
      { label: "Customer rate", snapKey: "customer_rate",          formKey: "customer_rate", money: true },
      { label: "Miles",         snapKey: "miles",                  formKey: "miles" },
      { label: "Equipment",     snapKey: "equipment_type",         formKey: "equipment_type" },
      { label: "Trailer type",  snapKey: "trailer_type",           formKey: "trailer_type" },
      { label: "Commodity",     snapKey: "commodity",              formKey: "commodity" },
      { label: "Est. weight",   snapKey: "estimated_weight",       formKey: "estimated_weight" },
    ];

    const diffs: Array<{ label: string; server: string; yours: string }> = [];
    for (const { label, snapKey, formKey, money } of checks) {
      const serverVal = snap[snapKey];
      const formVal = f[formKey];
      if (String(serverVal ?? "") !== String(formVal ?? "")) {
        diffs.push({ label, server: fmt(serverVal, money), yours: fmt(formVal, money) });
      }
    }
    const serverRefs = JSON.stringify(snap.references ?? []);
    const formRefs = JSON.stringify(f.references ?? []);
    if (serverRefs !== formRefs) {
      diffs.push({ label: "References", server: serverRefs, yours: formRefs });
    }
    return diffs;
  }

  return (
    <div className="flex min-h-screen flex-col bg-[var(--trk-bg)] text-[var(--trk-text)]">
      {duplicateReview ? (
        <DuplicateLoadParseGateDialog
          file={duplicateReview.file}
          candidates={duplicateReview.candidates}
          busy={parseBusy}
          onClose={closeDuplicateLoadGate}
          onReparseExistingLoad={startReparseOnExistingLoad}
        />
      ) : null}
      {softDuplicateReview && !duplicateReview ? (
        <div className="border-b border-amber-600/40 bg-amber-950/30 px-4 py-3 text-xs text-[var(--trk-text)]">
          <p className="font-semibold">Another load may use this broker reference number</p>
          <p className="mt-1 text-[var(--trk-text-muted)]">
            This is not a hard block when the broker differs or is unknown. Open the existing load or
            confirm this is a different load before Create load.
          </p>
          {softDuplicateReview.candidates.map((match) => (
            <div key={match.load_id} className="mt-2">
              <Link className="underline" to={OPS.LOAD_DETAIL(match.load_id)}>
                Open load {match.load_number}
              </Link>
              <span className="ml-2 text-[var(--trk-text-muted)]">
                Broker ref: {match.broker_load_reference || "—"}
              </span>
            </div>
          ))}
          <div className="mt-3 flex flex-wrap gap-2">
            <button
              type="button"
              className={toolBtnSecondary}
              onClick={() => setAcknowledgeSoftDuplicate(true)}
            >
              This is a different load, continue
            </button>
          </div>
        </div>
      ) : null}
      <header className="z-10 shrink-0 border-b border-[var(--trk-border)] bg-[var(--trk-surface)]">
        <div className="flex flex-wrap items-center gap-3 px-4 py-2.5">
            <button type="button" onClick={() => navigate(OPS.LOADS)} className={toolBtnSecondary}>
              ← Loads
            </button>
            {workspaceMode !== "manual" ? (
              <div className="flex min-w-0 items-center gap-2">
                <span className="font-mono text-sm text-[var(--trk-text-muted)]">{lidLabel}</span>
                <h1 className="truncate text-sm font-semibold tracking-tight text-[var(--trk-heading)]">
                  {loadNumber || load?.load_number || "Load"}
                </h1>
                {load ? (
                  <OperatorLoadStatusChip
                    load={{
                      status: load.status,
                      active_trip_id: load.active_trip_id,
                      open_planned_trip_id: load.open_planned_trip_id,
                      open_future_movement_plan_id: load.open_future_movement_plan_id,
                      custody_owner: load.custody_owner,
                    }}
                  />
                ) : null}
              </div>
            ) : null}
            <div className="ml-auto flex flex-wrap items-center gap-2">
          <button type="button" className={toolBtnSecondary} onClick={() => navigate(OPS.LOADS)}>
            Load directory
          </button>
          <button
            type="button"
            className={toolBtnSecondary}
            data-testid="load-workspace-dispatch-nav"
            onClick={() => navigate(OPS.TRIP_CONTAINER)}
          >
            Dispatch
          </button>
          {workspaceMode === "intake" ? (
            <button type="button" className={toolBtnSecondary} onClick={() => navigate(intakeQueueUrl)}>
              Intake queue
            </button>
          ) : null}
          <input
            ref={pdfInputRef}
            type="file"
            accept="application/pdf,.pdf"
            className="hidden"
            aria-hidden
            onChange={(e) => {
              const f = e.target.files?.[0];
              e.target.value = "";
              if (f) void onParseWorkspacePdf(f);
            }}
          />
          {workspaceMode === "manual" && canWorkspaceParsePdf ? (
            <button
              type="button"
              className={toolBtnSecondary}
              disabled={
                saving ||
                markReadyBusy ||
                cancelLoadBusy ||
                parseBusy ||
                loading ||
                (isDraftWorkspace && !isDraftEditable)
              }
              onClick={() => pdfInputRef.current?.click()}
            >
              {parseBusy
                ? parseElapsedSec > 0
                  ? `Parsing… ${parseElapsedSec}s`
                  : "Parsing…"
                : "Upload & parse PDF"}
            </button>
          ) : null}
          {showManualDraftActions ? (
            <>
              <button
                type="button"
                className={toolBtnSecondary}
                disabled={saving || markReadyBusy || !isDraftEditable}
                onClick={() => void onDiscardDraft()}
              >
                Discard
              </button>
              <button
                type="button"
                className={toolBtnSecondary}
                disabled={saving || markReadyBusy || parseBusy || !isDraftEditable}
                onClick={() => void onSaveDraft()}
              >
                {saving ? "Saving…" : "Save for later"}
              </button>
              <button
                type="button"
                className={toolBtnPrimary}
                disabled={
                  saving ||
                  markReadyBusy ||
                  parseBusy ||
                  !isDraftEditable ||
                  createLoadBlockedByHardGate ||
                  createLoadBlockedByDuplicate
                }
                title={duplicateReview ? undefined : createUnderButtonLine ?? undefined}
                onClick={() => void onPromoteDraft()}
              >
                {saving ? "Creating…" : "Create load"}
              </button>
              {createUnderButtonLine ? (
                <p className="w-full text-[11px] text-amber-400/90 sm:w-auto">{createUnderButtonLine}</p>
              ) : null}
            </>
          ) : workspaceMode === "manual" || loadIsCancelled ? null : (
            <>
              <input
                ref={attachInputRef}
                type="file"
                accept="application/pdf,.pdf"
                className="hidden"
                aria-hidden
                onChange={(e) => {
                  const f = e.target.files?.[0];
                  e.target.value = "";
                  if (f) void onAttachRevisedPdf(f);
                }}
              />
              <input
                ref={reparseInputRef}
                type="file"
                accept="application/pdf,.pdf"
                className="hidden"
                aria-hidden
                onChange={(e) => {
                  const f = e.target.files?.[0];
                  e.target.value = "";
                  if (f) void onReparsePdf(f);
                }}
              />
              <button
                type="button"
                className={toolBtnSecondary}
                disabled={saving || markReadyBusy || cancelLoadBusy || parseBusy || attachBusy}
                onClick={() => attachInputRef.current?.click()}
              >
                {attachBusy ? "Attaching…" : "Attach revised PDF"}
              </button>
              {reparseDialogOpen ? null : (
                <button
                  type="button"
                  className={toolBtnSecondary}
                  disabled={saving || markReadyBusy || cancelLoadBusy || parseBusy || attachBusy}
                  onClick={() => reparseInputRef.current?.click()}
                >
                  {parseBusy ? "Reading PDF…" : "Re-parse load"}
                </button>
              )}
              <button
                type="button"
                className={clsx(
                  toolBtnPrimary,
                  saveSucceeded &&
                    !saving &&
                    !formDirty &&
                    "bg-emerald-700 hover:brightness-100",
                )}
                disabled={saving || markReadyBusy || cancelLoadBusy}
                onClick={() => void onSave()}
              >
                {saving ? "Saving…" : saveSucceeded && !formDirty ? "Saved" : "Save load"}
              </button>
              {showMarkReadyAction ? (
                <button
                  type="button"
                  className={toolBtnPrimary}
                  disabled={saving || markReadyBusy || cancelLoadBusy || loading || parseBusy}
                  title="Saves your edits, then marks this load ready when broker, load reference, and pickup + delivery stops are set."
                  onClick={() => void onMarkReady()}
                >
                  {markReadyBusy ? "Marking ready…" : "Mark ready"}
                </button>
              ) : null}
              {showCancelLoadAction ? (
                <button
                  type="button"
                  className={toolBtnSecondary}
                  data-testid="load-workspace-cancel-load"
                  disabled={saving || markReadyBusy || cancelLoadBusy || loading}
                  onClick={() => void onCancelLoad()}
                >
                  {cancelLoadBusy ? "Cancelling…" : "Cancel load"}
                </button>
              ) : null}
            </>
          )}
          {toolbarMessage ? (
            <span
              className={clsx(
                "max-w-full text-[11px] sm:max-w-md",
                workspaceToolbarToneClassName(toolbarMessage.tone),
              )}
            >
              {toolbarMessage.text}
            </span>
          ) : null}
            </div>
        </div>
        {workspaceMode === "detail" && load ? (
          <div className="flex flex-wrap items-center gap-x-2 gap-y-0.5 border-t border-[var(--trk-border)] bg-[var(--trk-bg)] px-4 py-1.5 text-[11.5px] text-[var(--trk-text-muted)]">
            <span>
              <span className="font-medium text-[var(--trk-text)]">Trip</span>{" "}
              {associatedTripNumber(load) ? (
                <span className="font-mono">{associatedTripNumber(load)}</span>
              ) : (
                "No trip number"
              )}
            </span>
            <span className="text-[var(--trk-border-strong)]">·</span>
            {load.open_future_movement_plan_id != null ? (
              <Link
                to={OPS.FUTURE_MOVEMENT_PLAN_DETAIL(load.open_future_movement_plan_id)}
                className="font-semibold text-[var(--trk-heading)] hover:underline"
              >
                Open future movement plan →
              </Link>
            ) : null}
            {load.open_future_movement_plan_id != null ? (
              <span className="text-[var(--trk-border-strong)]">·</span>
            ) : null}
            {load.active_trip_id != null ? (
              <>
                <Link
                  to={OPS.TRIP_DETAIL(load.active_trip_id)}
                  className="font-semibold text-[var(--trk-heading)] hover:underline"
                >
                  View / Assign on Trip →
                </Link>
                {load.status === "ready" &&
                load.open_planned_trip_id == null &&
                load.open_future_movement_plan_id == null ? (
                  <>
                    <span className="text-[var(--trk-border-strong)]">·</span>
                    <button
                      type="button"
                      className="font-semibold text-[var(--trk-heading)] hover:underline"
                      onClick={() => setFollowUpDispatchOpen(true)}
                    >
                      Follow-up dispatch →
                    </button>
                  </>
                ) : null}
              </>
            ) : load.open_planned_trip_id != null ? (
              <Link
                to={OPS.TRIP_DETAIL(load.open_planned_trip_id)}
                className="font-semibold text-[var(--trk-heading)] hover:underline"
              >
                Open planned trip
                {load.open_planned_trip_number?.trim()
                  ? ` (${load.open_planned_trip_number.trim()})`
                  : ""}{" "}
                →
              </Link>
            ) : (
              <button
                type="button"
                disabled={createPlannedTripBusy}
                title="Creates the trip container and opens the trip workspace to assign equipment."
                onClick={() => void onCreatePlannedTrip()}
                className="font-semibold text-[var(--trk-heading)] hover:underline disabled:cursor-not-allowed disabled:opacity-50"
              >
                {createPlannedTripBusy ? "Creating trip…" : "Create Planned Trip →"}
              </button>
            )}
            <span className="text-[var(--trk-border-strong)]">·</span>
            <span>{hasActiveDispatchTrip ? "Dispatch linked" : "No dispatch trip"}</span>
            {(load.created_at || load.updated_at) && (
              <>
                <span className="text-[var(--trk-border-strong)]">·</span>
                <span>
                  {load.created_at ? `Created ${new Date(load.created_at).toLocaleString()}` : ""}
                  {load.created_at && load.updated_at ? " · " : ""}
                  {load.updated_at ? `Updated ${new Date(load.updated_at).toLocaleString()}` : ""}
                </span>
              </>
            )}
          </div>
        ) : null}
        {workspaceMode === "detail" && load && createPlannedTripError ? (
          <p className="border-t border-[var(--trk-border)] px-4 py-1 text-[11px] text-red-700">{createPlannedTripError}</p>
        ) : null}
        {workspaceMode === "detail" && load && followUpDispatchOpen ? (
          <FollowUpDispatchDialog
            load={load}
            drivers={drivers}
            trucks={trucks}
            trailers={trailers}
            onClose={() => setFollowUpDispatchOpen(false)}
            onSaved={() => {
              void getLoad(load.id).then((fresh) => setLoad(fresh));
            }}
          />
        ) : null}
        {commercialGatePrompt ? (
          <div
            className="fixed inset-0 z-[60] flex items-center justify-center bg-black/50 p-4"
            role="dialog"
            aria-modal="true"
            aria-labelledby="workspace-commercial-gate-title"
          >
            <div className="max-w-md rounded-lg border border-[var(--trk-border)] bg-[var(--trk-surface)] p-4 shadow-lg">
              <h2
                id="workspace-commercial-gate-title"
                className="text-sm font-semibold text-[var(--trk-heading)]"
              >
                {commercialGatePrompt.mode === "save" ? "Save for later" : "Create load"}
              </h2>
              <p className="mt-2 whitespace-pre-wrap text-sm text-[var(--trk-text)]">
                {commercialGatePrompt.message}
              </p>
              <div className="mt-4 flex flex-wrap justify-end gap-2">
                <Button type="button" variant="secondary" onClick={() => closeCommercialGate("cancelled")}>
                  Cancel
                </Button>
                <Button type="button" onClick={() => closeCommercialGate("proceed")}>
                  {commercialGatePrimaryActionLabel(commercialGatePrompt.mode)}
                </Button>
              </div>
            </div>
          </div>
        ) : null}
        {draftConflict && isDraftWorkspace ? (
          <div className="border-t border-amber-900/50 bg-amber-950/25 px-4 py-2.5">
            <div className="mx-auto flex max-w-[1600px] flex-wrap items-start justify-between gap-3">
              <p className="flex-1 text-xs text-amber-100/95">
                <span className="font-semibold">Conflict:</span> Workspace draft was modified elsewhere
                {draftConflict.serverVersion != null ? (
                  <span className="text-amber-200/85"> (server version {draftConflict.serverVersion})</span>
                ) : null}. Your open edits were not overwritten.
              </p>
              <div className="flex shrink-0 flex-wrap gap-2">
                <Button type="button" variant="secondary" onClick={() => setDraftConflict(null)}>
                  Dismiss
                </Button>
                <Button type="button" onClick={() => void onReloadDraftVersion()}>
                  Reload server draft
                </Button>
              </div>
            </div>
          </div>
        ) : null}
        {serverConflict && workspaceMode !== "manual" ? (
          <div className="border-t border-amber-900/50 bg-amber-950/25 px-4 py-2.5">
            <div className="mx-auto flex max-w-[1600px] flex-wrap items-start justify-between gap-3">
              <div className="flex-1 space-y-1.5">
                <p className="text-xs text-amber-100/95">
                  <span className="font-semibold">Conflict:</span> Load was modified elsewhere
                  {serverConflict.serverVersion != null ? (
                    <span className="text-amber-200/85"> (server version {serverConflict.serverVersion})</span>
                  ) : null}.{" "}
                  Your open edits were not overwritten. Reload to align with the server, or dismiss to keep editing (a save
                  may return 409 until you reload).
                </p>
                {serverConflict.serverSnapshot ? (() => {
                  const diffs = getConflictDiffs(serverConflict.serverSnapshot);
                  return diffs.length > 0 ? (
                    <ul className="space-y-0.5">
                      {diffs.map((d) => (
                        <li key={d.label} className="text-[11px] text-amber-200/80">
                          Server has: {d.label}={d.server}, your version: {d.label}={d.yours}
                        </li>
                      ))}
                    </ul>
                  ) : null;
                })() : null}
              </div>
              <div className="flex shrink-0 flex-wrap gap-2">
                <Button type="button" variant="secondary" onClick={() => setServerConflict(null)}>
                  Dismiss
                </Button>
                <Button type="button" onClick={() => void onReloadServerVersion()}>
                  Reload server version
                </Button>
              </div>
            </div>
          </div>
        ) : null}
      </header>

      {lastParseEngineAttribution ||
      parseWarnings.length > 0 ||
      (lastParseAppliedLabels && lastParseAppliedLabels.length > 0) ? (
      <div className="shrink-0 border-b border-[var(--trk-border)] bg-[var(--trk-surface)]">
        {lastParseEngineAttribution ? (
          <div className="mx-auto max-w-[1600px] border-b border-[var(--trk-border)] bg-sky-50/80 px-4 py-2 dark:bg-sky-950/30">
            <div className="text-[10px] font-semibold uppercase tracking-wide text-sky-800 dark:text-sky-200/90">
              Parse engine
            </div>
            <p className="mt-0.5 font-mono text-[11px] leading-snug text-sky-950 dark:text-sky-100">
              {lastParseEngineAttribution}
            </p>
          </div>
        ) : null}
        {parseWarnings.length > 0 ? (
          <details className="mx-auto max-w-[1600px] border-b border-[var(--trk-border)] px-4 py-2">
            <summary className="cursor-pointer list-none text-[10px] font-semibold uppercase tracking-wide text-amber-600 marker:content-none dark:text-amber-200/90 [&::-webkit-details-marker]:hidden">
              Parse notes ({parseWarnings.length}) — expand for detail
            </summary>
            <ul className="mt-1 max-h-32 list-disc space-y-0.5 overflow-y-auto pl-4 text-[11px] leading-snug text-[var(--trk-text)]">
              {parseWarnings.map((w, i) => (
                <li key={i}>{w}</li>
              ))}
            </ul>
          </details>
        ) : null}
        {lastParseAppliedLabels && lastParseAppliedLabels.length > 0 ? (
          <div className="mx-auto max-w-[1600px] border-t border-[var(--trk-border)] px-4 py-2.5">
            {lastParseConfidenceTier ? (
              <div
                className={`mb-2 rounded-md border px-2.5 py-1.5 text-[11px] font-semibold ${parseConfidenceAppliedChipClasses(lastParseConfidenceTier)}`}
              >
                RC parse — {documentReviewTierLabel(lastParseConfidenceTier)}
                {lastParseConfidenceTier === "high"
                  ? " · Spot-check stops and rate before create load."
                  : lastParseConfidenceTier === "neutral"
                    ? " · Confidence not available for this draft — verify fields against the PDF."
                    : " · Open the RC PDF and verify or edit fields before dispatch."}
              </div>
            ) : null}
            <div
              className={`text-[11px] font-bold uppercase tracking-wide ${
                lastParseConfidenceTier
                  ? parseConfidenceRcPanelClasses(lastParseConfidenceTier).title
                  : "text-[var(--trk-text-muted)]"
              }`}
            >
              Parsed fields applied
            </div>
            <div className="mt-1.5 flex flex-wrap gap-1.5">
              {lastParseAppliedLabels.map((label, i) => {
                const chipTier = confidenceTierForAppliedLabel(label, lastParseFieldConfidence);
                return (
                  <span
                    key={`${i}-${label}`}
                    className={`rounded border px-2 py-0.5 text-[11px] font-medium ${parseConfidenceAppliedChipClasses(chipTier)}`}
                  >
                    {label}
                  </span>
                );
              })}
            </div>
          </div>
        ) : null}
      </div>
      ) : null}

      {reparseDialogOpen && reparseProposal ? (
        <ReparseChangesDialog
          changes={reparseProposal.changes}
          summary={reparseProposal.summary}
          reasons={reparseProposal.reasons}
          verdict={reparseProposal.verdict}
          acknowledgementRequired={Boolean(reparseProposal.acknowledgement_required)}
          acknowledgementReason={reparseReason}
          onAcknowledgementReason={setReparseReason}
          busy={saving || parseBusy}
          onApplyField={applyReparseChange}
          onUndoField={undoReparseField}
          onCloseWrongFile={cancelReparseReview}
          onDoneBackToLoad={dismissReparseReview}
          onCancelReparse={cancelReparseReview}
        />
      ) : null}
      <div className="mx-auto grid min-h-0 w-full max-w-[1600px] flex-1 grid-cols-1 overflow-hidden lg:grid-cols-[260px_minmax(0,1fr)]">
        <aside className="flex max-h-[42vh] min-h-0 flex-col gap-3 overflow-y-auto border-b border-[var(--trk-border)] bg-[var(--trk-bg)] p-3 lg:sticky lg:top-0 lg:max-h-[calc(100vh-7rem)] lg:border-b-0 lg:border-r lg:border-[var(--trk-border)]">
          {workspaceMode === "intake" && hasIntakeThread ? (
            <div className="min-h-[160px] overflow-hidden rounded-lg border border-[var(--trk-border)]">
            <IntakeEmailRail
              threadId={intakeThreadId}
              loading={intakeLoading}
              error={intakeError}
              messages={intakeMessages}
            />
            </div>
          ) : (
            <div className="space-y-2">
            {workspacePdfPreviewUrl ? (
              <RateConfirmationPdfPanel
                objectUrl={workspacePdfPreviewUrl}
                openInNewTabPath={rateConPdfOpenInNewTabPath}
                revisedPdfPaths={revisedPdfPaths}
                parseConfidenceTier={lastParseConfidenceTier}
              />
            ) : null}
            <div className="overflow-hidden rounded-lg border border-[var(--trk-border)]">
            <ReferenceTextRail
              title={workspaceMode === "manual" ? "Rate confirmation" : "Source document"}
              hint={
                workspaceMode === "manual" ? (
                  workspaceReferenceText.trim() ? (
                    <>
                      Extracted PDF text for verification. Click or tab a field to find the value (like Ctrl+F) and
                      highlight it here.
                    </>
                  ) : (
                    <>
                      Mirrors <code className="rounded bg-[var(--trk-border)] px-1 text-[10px]">internal_notes</code>. Edit in Notes below.
                      Click or tab fields to highlight lines.
                    </>
                  )
                ) : (
                  <>
                    Text from <code className="rounded bg-[var(--trk-border)] px-1 text-[10px]">internal_notes</code>. Edit in Notes below.
                  </>
                )
              }
              docLines={docLines}
              docScrollRef={docScrollRef}
              docLineRefs={docLineRefs}
              activeDocLine={activeDocLine}
              activeDocHighlight={activeDocHighlight}
            />
            </div>
            </div>
          )}
          {sectionConfig.visible.includes("Notes") ? (
            <LoadWorkspaceNotesPanel
              internalNotes={internalNotes}
              setInternalNotes={setInternalNotes}
              showOperationalNotesTimeline={workspaceMode !== "manual"}
              loadNotes={workspaceMode === "manual" ? [] : loadNotes}
              newNoteBody={workspaceMode === "manual" ? "" : newNoteBody}
              setNewNoteBody={workspaceMode === "manual" ? () => {} : setNewNoteBody}
              onAddNote={workspaceMode === "manual" ? () => {} : () => void onAddNote()}
              saving={saving || markReadyBusy}
            />
          ) : null}
        </aside>

        <main className="min-h-0 flex-1 overflow-y-auto bg-[var(--trk-bg)] p-3 lg:p-4">
          {workspaceMode !== "manual" && load?.review_required ? (
            <div className="mb-3 flex items-start gap-2 rounded-md border border-amber-500/30 bg-amber-500/10 px-3 py-2">
              <span className="mt-1 h-1.5 w-1.5 shrink-0 rounded-full bg-amber-500" aria-hidden />
              <p className="text-[11px] leading-snug text-amber-300">
                Review required — verify intake / broker match before relying on this load.
              </p>
            </div>
          ) : null}

          {workspaceMode !== "manual" && load ? (
            <details className="mb-3 rounded-lg border border-[var(--trk-border)] bg-[var(--trk-surface)] shadow-sm">
              <summary className="cursor-pointer list-none px-3 py-2 text-[10px] font-bold uppercase tracking-wide text-[var(--trk-text-muted)] marker:content-none [&::-webkit-details-marker]:hidden">
                System context · trip, match, resolved labels
              </summary>
              <div className="border-t border-[var(--trk-border)] px-3 py-3 text-xs">
                <dl className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  <ContextRow label="Trip number" value={associatedTripNumber(load) || "—"} mono />
                  <ContextRow label="Dispatch trip" value={hasActiveDispatchTrip ? "Linked" : "—"} />
                  <ContextRow label="Match method" value={load.broker_match_method?.replace(/_/g, " ") || "—"} />
                  <ContextRow label="Confidence tier" value={load.broker_match_confidence_tier || "—"} />
                </dl>
                {load.broker_match_explanation?.trim() ? (
                  <p className="mt-3 whitespace-pre-wrap text-xs text-[var(--trk-text-muted)]">{load.broker_match_explanation.trim()}</p>
                ) : null}
                {load.is_duplicate_of_load_id != null ? (
                  <p className="mt-3 text-xs">
                    <span className="text-[var(--trk-text-muted)]">Possible duplicate — </span>
                    <Link
                      to={OPS.LOAD_DETAIL(load.is_duplicate_of_load_id)}
                      className="font-medium text-indigo-600 hover:underline"
                    >
                      Open linked load
                    </Link>
                  </p>
                ) : null}
                <div className="mt-4 border-t border-[var(--trk-border)] pt-3">
                  <p className="mb-2 text-[10px] font-semibold uppercase tracking-wide text-[var(--trk-text-muted)]">Resolved labels</p>
                  <dl className="grid grid-cols-1 gap-2 sm:grid-cols-2 text-sm">
                    <ContextRow label="Broker" value={load.broker?.name || "—"} />
                    <ContextRow label="Broker contact" value={load.broker_contact?.name || "—"} />
                    <ContextRow
                      label="Driver"
                      value={load.driver ? `${load.driver.first_name} ${load.driver.last_name}`.trim() : "—"}
                    />
                    <ContextRow label="Truck" value={load.truck ? load.truck.unit_number : "—"} />
                    <ContextRow
                      label="Trailer"
                      value={
                        load.trailer
                          ? [load.trailer.unit_number, load.trailer.trailer_type].filter(Boolean).join(" · ")
                          : "—"
                      }
                    />
                    <ContextRow label="Customs broker" value={load.customs_broker?.legal_name || "—"} />
                  </dl>
                </div>
                {contextStops.length > 0 ? (
                  <div className="mt-4 border-t border-[var(--trk-border)] pt-3">
                    <p className="mb-2 text-[10px] font-semibold uppercase tracking-wide text-[var(--trk-text-muted)]">
                      Stop schedules (read-only)
                    </p>
                    <ul className="space-y-1 text-xs text-[var(--trk-text-muted)]">
                      {contextStops.map((s, i) => (
                        <li key={s.id || `ctx-${i}`}>
                          Stop {(s.sequence ?? i) + 1}
                          {s.scheduled_at
                            ? ` — ${new Date(s.scheduled_at).toLocaleString(undefined, {
                                dateStyle: "short",
                                timeStyle: "short",
                              })}`
                            : " — —"}
                        </li>
                      ))}
                    </ul>
                  </div>
                ) : null}
                {(load.document_snapshot_confirmed_at || load.customs_snapshot) && (
                  <div className="mt-4 border-t border-[var(--trk-border)] pt-3">
                    <p className="mb-2 text-[10px] font-semibold uppercase tracking-wide text-[var(--trk-text-muted)]">Customs snapshot</p>
                    <dl className="space-y-1 text-xs">
                      <ContextRow
                        label="Confirmed at"
                        value={
                          load.document_snapshot_confirmed_at
                            ? new Date(load.document_snapshot_confirmed_at).toLocaleString()
                            : "—"
                        }
                      />
                      <ContextRow label="Snapshot version" value={String(load.document_snapshot_version ?? 0)} />
                    </dl>
                    {load.customs_snapshot && (
                      <ul className="mt-2 space-y-0.5 text-xs text-[var(--trk-text-muted)]">
                        <li>{load.customs_snapshot.legal_name_snapshot || "—"}</li>
                        <li>{load.customs_snapshot.phone_primary_snapshot || ""}</li>
                        <li>{load.customs_snapshot.generic_email_snapshot || ""}</li>
                      </ul>
                    )}
                  </div>
                )}
              </div>
              {contextSummary ? (
                <p className="mt-2 border-t border-[var(--trk-border)] pt-2 text-[11px] text-amber-400/85">{contextSummary}</p>
              ) : null}
            </details>
          ) : null}

          {loadIsCancelled ? (
            <div className="mb-3 rounded-md border border-red-500/40 bg-red-500/10 px-3 py-2 text-[12px] text-red-100">
              <p className="font-semibold text-red-200">Cancelled — audit only. This cannot be dispatched or saved again.</p>
              <p className="mt-1">
                Cancelled by <span className="font-semibold text-[var(--trk-text)]">{cancelActorDisplayName(load?.cancelled_by)}</span>
                {load?.cancelled_at ? ` on ${new Date(load.cancelled_at).toLocaleString()}` : ""}.
              </p>
              <p className="mt-1">
                Reason: <span className="font-semibold text-[var(--trk-text)]">{load?.cancel_reason || "No reason recorded"}</span>
              </p>
            </div>
          ) : null}
          <LoadWorkspaceForm
            mode={workspaceMode}
            readOnly={loadIsCancelled}
            visibleSections={sectionConfig.visible}
            editableSections={sectionConfig.editable}
            intakeProposed={intakeProposed}
            saving={saving || markReadyBusy}
            freightBrokers={freightBrokers}
            brokerContacts={brokerContacts}
            drivers={drivers}
            trucks={trucks}
            trailers={trailers}
            customsBrokers={customsBrokers}
            customsMessage={workspaceMode === "manual" ? null : customsMessage}
            customsBrokerLocked={workspaceMode === "manual" ? false : confirmed}
            onCustomsBrokerChange={
              workspaceMode === "manual"
                ? onCustomsBrokerChangeManual
                : (e) => void onCustomsBrokerSelect(e)
            }
            onConfirmSnapshot={workspaceMode === "manual" ? undefined : onConfirmSnapshot}
            showOperationalNotesTimeline={workspaceMode !== "manual"}
            loadNotes={workspaceMode === "manual" ? [] : loadNotes}
            newNoteBody={workspaceMode === "manual" ? "" : newNoteBody}
            setNewNoteBody={workspaceMode === "manual" ? () => {} : setNewNoteBody}
            onAddNote={workspaceMode === "manual" ? () => {} : () => void onAddNote()}
            renderNotes={false}
            focusDoc={focusDoc}
            verificationTabIndex={verificationTabIndex}
            status={status}
            loadNumber={loadNumber}
            setLoadNumber={setLoadNumber}
            brokerId={brokerId}
            setBrokerId={setBrokerIdTracked}
            brokerContactId={brokerContactId}
            setBrokerContactId={setBrokerContactIdTracked}
            brokerNameSnapshot={brokerNameSnapshot}
            setBrokerNameSnapshot={setBrokerNameSnapshotTracked}
            brokerContactNameSnapshot={brokerContactNameSnapshot}
            setBrokerContactNameSnapshot={setBrokerContactNameSnapshotTracked}
            brokerContactPhoneSnapshot={brokerContactPhoneSnapshot}
            setBrokerContactPhoneSnapshot={setBrokerContactPhoneSnapshotTracked}
            brokerContactExtensionSnapshot={brokerContactExtensionSnapshot}
            setBrokerContactExtensionSnapshot={setBrokerContactExtensionSnapshot}
            brokerContactEmailSnapshot={brokerContactEmailSnapshot}
            setBrokerContactEmailSnapshot={setBrokerContactEmailSnapshotTracked}
            brokerLoadReference={brokerLoadReference}
            setBrokerLoadReference={setBrokerLoadReferenceTracked}
            loadReferences={loadReferences}
            freightMode={freightMode}
            setFreightMode={setFreightModeTracked}
            equipmentType={equipmentType}
            setEquipmentType={setEquipmentTypeTracked}
            trailerType={trailerType}
            setTrailerType={setTrailerTypeTracked}
            trailerSize={trailerSize}
            setTrailerSize={setTrailerSizeTracked}
            commodity={commodity}
            setCommodity={setCommodityTracked}
            estimatedWeight={estimatedWeight}
            setEstimatedWeight={setEstimatedWeightTracked}
            hazmat={hazmat}
            setHazmat={setHazmat}
            temperatureRequirement={temperatureRequirement}
            setTemperatureRequirement={setTemperatureRequirementTracked}
            palletCaseCount={palletCaseCount}
            setPalletCaseCount={setPalletCaseCount}
            rate={rate}
            setRate={setRateTracked}
            customerRate={customerRate}
            setCustomerRate={setCustomerRateTracked}
            miles={miles}
            setMiles={setMilesTracked}
            driverId={driverId}
            truckId={truckId}
            trailerAssetId={trailerId}
            setDriverId={canEditDraftAssignment ? setDriverId : undefined}
            setTruckId={canEditDraftAssignment ? setTruckId : undefined}
            setTrailerAssetId={canEditDraftAssignment ? setTrailerId : undefined}
            assignmentWarnings={assignmentWarnings}
            onAssignmentDriverChange={canEditDraftAssignment ? onAssignmentDriverChange : undefined}
            onAssignmentTruckChange={canEditDraftAssignment ? onAssignmentTruckChange : undefined}
            activeTripId={
              workspaceMode === "detail" && load
                ? load.active_trip_id ?? load.open_planned_trip_id ?? null
                : null
            }
            customsBrokerId={customsBrokerId}
            internalNotes={internalNotes}
            setInternalNotes={setInternalNotes}
            draftStops={draftStops}
            sortedDraftStops={sortedDraftStops}
            updateStop={updateStop}
            removeStop={removeStop}
            addStop={addStop}
            moveStop={moveStop}
            fieldConfidence={lastParseFieldConfidence}
            parseManualOverrideKeys={parseManualOverrideKeys}
            parseConfidenceManualKeys={parseConfidenceManualKeys}
            suppressStopsRouteConfidence={stopsRouteConfidenceSuppressed}
          />

          {/* Settlement — visible in payroll and audit modes */}
          {sectionConfig.visible.includes("Settlement") && load ? (
            <SectionSettlement load={load} />
          ) : null}

          {/* AuditTimeline — visible in audit mode */}
          {sectionConfig.visible.includes("AuditTimeline") ? (
            <section className="mt-2.5 rounded-lg border border-[var(--trk-border)] bg-[var(--trk-surface)] shadow-sm overflow-hidden">
              <div className="flex items-center justify-between gap-2 border-b border-[var(--trk-border)] bg-[var(--trk-surface)] px-3.5 py-2">
                <span className="text-[10px] font-bold uppercase tracking-[0.08em] text-[var(--trk-text-muted)]">Audit timeline</span>
              </div>
              <LoadAuditTimeline loadId={load?.id ?? null} />
            </section>
          ) : null}
        </main>
      </div>
    </div>
  );
}

function formatAuditValue(v: unknown): string {
  if (v === null) return "null";
  if (v === undefined) return "—";
  if (typeof v === "string") return v;
  if (typeof v === "number" || typeof v === "boolean") return String(v);
  try {
    return JSON.stringify(v);
  } catch {
    return String(v);
  }
}

function loadAuditActionLabel(action: string): string {
  switch (action) {
    case "load_created":
      return "Load created";
    case "load_updated":
      return "Load updated";
    case "load_status_changed":
      return "Status changed";
    case "load_assigned":
      return "Driver assignment changed";
    case "load_dispatched":
      return "Load dispatched";
    case "document_snapshot_confirmed":
      return "Document snapshot confirmed";
    case "customs_broker_changed":
      return "Customs broker changed";
    case "note_added":
      return "Note added";
    default:
      return action;
  }
}

function LoadAuditTimeline({ loadId }: { loadId: number | null }) {
  const [rows, setRows] = useState<AuditEventRow[] | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const fetchRows = useCallback(async () => {
    if (!loadId) return;
    try {
      setErr(null);
      const r = await listAuditEventsByEntity("load", String(loadId), { limit: 100 });
      setRows(r);
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Failed to load audit");
      setRows([]);
    }
  }, [loadId]);

  useEffect(() => {
    void fetchRows();
  }, [fetchRows]);

  if (!loadId) {
    return <div className="px-3.5 py-6 text-center text-xs text-[var(--trk-text-muted)]">Select a load to view audit history.</div>;
  }
  if (err) {
    return <div className="px-3.5 py-6 text-center text-xs text-[var(--trk-danger)]">{err}</div>;
  }
  if (rows === null) {
    return <div className="px-3.5 py-6 text-center text-xs text-[var(--trk-text-muted)]">Loading…</div>;
  }
  if (rows.length === 0) {
    return <div className="px-3.5 py-6 text-center text-xs text-[var(--trk-text-muted)]">No audit events.</div>;
  }

  return (
    <div className="px-3.5 py-2">
      <ul className="space-y-2">
        {rows.map((r) => (
          <li key={r.id} className="rounded border border-[var(--trk-border)] bg-[var(--trk-surface)] px-3 py-2">
            <div className="flex items-baseline justify-between gap-2">
              <div className="text-xs text-[var(--trk-text)]">
                <span className="font-semibold">{loadAuditActionLabel(r.action)}</span>
                <span className="ml-2 text-[11px] text-[var(--trk-text-muted)]">{r.source}</span>
                {r.visibility && r.visibility !== "normal" ? (
                  <span className="ml-2 text-[11px] text-[var(--trk-text-muted)]">{r.visibility}</span>
                ) : null}
              </div>
              <div className="text-[11px] text-[var(--trk-text-muted)]">{new Date(r.event_at).toLocaleString()}</div>
            </div>

            {r.changed_fields && Object.keys(r.changed_fields).length > 0 ? (
              <details className="mt-1">
                <summary className="cursor-pointer text-[11px] text-[var(--trk-text-muted)]">Show changes</summary>
                <div className="mt-2 space-y-1 text-[11px] text-[var(--trk-text-muted)]">
                  {Object.entries(r.changed_fields).map(([k, v]) => (
                    <div key={k}>
                      <span className="text-[var(--trk-text)]">{k}</span>:{" "}
                      {(v as any)?.redacted ? (
                        <span className="text-[var(--trk-danger)]">redacted</span>
                      ) : (
                        <>
                          {formatAuditValue((v as any)?.before)} → {formatAuditValue((v as any)?.after)}
                        </>
                      )}
                    </div>
                  ))}
                </div>
              </details>
            ) : null}
          </li>
        ))}
      </ul>
    </div>
  );
}

/** Remount when switching between /loads/new, /loads/draft/:id, and /loads/:id (Task 12). */
export default function LoadWorkspacePageRoute() {
  const location = useLocation();
  return <LoadWorkspacePage key={loadWorkspaceRemountKey(location.pathname)} />;
}
