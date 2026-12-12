import { Fragment, useCallback, useEffect, useMemo, useRef, useState, type Dispatch, type SetStateAction } from "react";
import { useSearchParams } from "react-router-dom";
import {
  getPersonApplicationByOnboardingToken,
  isApplicationClosedApiError,
  getPersonApplicationFileThumbnail,
  buildApplicantApplicationEventsUrl,
  uploadPersonApplicationDlFile,
  uploadPersonApplicationDocument,
  readApplicantRegistration,
  submitPersonApplication,
  savePersonApplicationIntake,
  resetPersonApplicationDraft,
  type PersonApplication,
} from "../api";
import DLUploadStep from "../components/DLUploadStep";
import { documentSlots, isHidden, licenceClassRequired, roleLabel, taxIdRequired } from "../core/applicationRoleConfig";
import DlParserWarnings from "../components/DlParserWarnings";
import PersonPhoneNumbersEditor from "../components/PersonPhoneNumbersEditor";
import {
  applicantIntakePhonesFromRows,
  firstNonEmptyPhone,
  phoneRowsFromIntake,
  type PersonPhoneRow,
} from "../components/personPhoneNumbers";
import {
  cleanIntakeText,
  hydrateOnboardingFormFromIntake,
  mergeIntakeForSave,
} from "../core/hydrateOnboardingFormFromIntake";
import { confirmPersonApplicationDlSide } from "../lib/applicantDlConfirm";
import { applyNoReferrerPolicy } from "../lib/dlCaptureHandoff";
import { formatPhone } from "../lib/formatPhone";

type Step = 0 | 1 | 2 | 3;
type DlUiState = "IDLE" | "UPLOADING" | "SCANNING" | "SUCCESS" | "FAILED";
type DocType = "CDL_FRONT" | "CDL_BACK";

type JobEntry = {
  company_name: string; position_title: string; start_date: string; end_date: string;
  reason_for_leaving: string; supervisor_name: string; supervisor_phone: string;
  equipment_operated: string; city_state: string; subject_to_fmcsa: string;
};

type RefEntry = {
  full_name: string; relationship: string; company: string;
  phone: string; email: string; known_duration: string;
};

const STEPS = ["LICENSE UPLOAD", "PERSONAL INFO", "WORK HISTORY & REFS", "DOCUMENTS"] as const;

const EMPTY_JOB: JobEntry = {
  company_name: "", position_title: "", start_date: "", end_date: "",
  reason_for_leaving: "", supervisor_name: "", supervisor_phone: "",
  equipment_operated: "", city_state: "", subject_to_fmcsa: "",
};

const EMPTY_REF: RefEntry = {
  full_name: "", relationship: "", company: "", phone: "", email: "", known_duration: "",
};

const EMPTY_FORM = {
  first_name: "", middle_name: "", last_name: "", date_of_birth: "",
  ssn: "", nationality: "", email: "", phone: "", address_street: "",
  address_city: "", address_region: "", address_postal: "", zip_code: "", address_country: "US",
  driver_license_number: "", license_region: "", license_issuing_country: "", license_expiry: "", license_issue_date: "",
  cdl_class: "", endorsements: "", restrictions: "", conditions: "",
  sex: "", height: "",
  years_experience: "", total_miles: "",
  equipment_types: "", accidents_last_3_years: "", violations_last_3_years: "",
  dot_medical_card_expiry: "", driver_pay_type: "", corporation_legal_name: "", business_number: "", hst_number: "",
  equipment_truck_year: "", equipment_truck_make: "", equipment_truck_model: "", equipment_truck_odometer: "", equipment_truck_odometer_unit: "",
  equipment_supplies_trailer: "", equipment_trailer_year: "", equipment_trailer_make: "", equipment_trailer_model: "", emergency_contact_name: "",
  emergency_contact_relationship: "", emergency_contact_phone: "",
  no_drivers_licence: "", photo_id_type: "", photo_id_issued_by: "", photo_id_number: "", photo_id_expiry: "",
  dispatch_years_experience: "", dispatch_systems_used: "",
};

const US_STATES: Record<string, string> = {
  AL:"Alabama",AK:"Alaska",AZ:"Arizona",AR:"Arkansas",CA:"California",CO:"Colorado",
  CT:"Connecticut",DE:"Delaware",FL:"Florida",GA:"Georgia",HI:"Hawaii",ID:"Idaho",
  IL:"Illinois",IN:"Indiana",IA:"Iowa",KS:"Kansas",KY:"Kentucky",LA:"Louisiana",
  ME:"Maine",MD:"Maryland",MA:"Massachusetts",MI:"Michigan",MN:"Minnesota",
  MS:"Mississippi",MO:"Missouri",MT:"Montana",NE:"Nebraska",NV:"Nevada",
  NH:"New Hampshire",NJ:"New Jersey",NM:"New Mexico",NY:"New York",
  NC:"North Carolina",ND:"North Dakota",OH:"Ohio",OK:"Oklahoma",OR:"Oregon",
  PA:"Pennsylvania",RI:"Rhode Island",SC:"South Carolina",SD:"South Dakota",
  TN:"Tennessee",TX:"Texas",UT:"Utah",VT:"Vermont",VA:"Virginia",
  WA:"Washington",WV:"West Virginia",WI:"Wisconsin",WY:"Wyoming",
};

const CA_PROVINCES: Record<string, string> = {
  AB:"Alberta",BC:"British Columbia",MB:"Manitoba",NB:"New Brunswick",
  NL:"Newfoundland and Labrador",NS:"Nova Scotia",NT:"Northwest Territories",
  NU:"Nunavut",ON:"Ontario",PE:"Prince Edward Island",QC:"Quebec",
  SK:"Saskatchewan",YT:"Yukon",
};

/** US for a US state code, CA for a Canadian province/territory code, "" otherwise. */
function regionCountry(region: string | undefined): string {
  const code = (region || "").trim().toUpperCase();
  if (code && code in US_STATES) return "US";
  if (code && code in CA_PROVINCES) return "CA";
  return "";
}

/** The licence issuing country shown on the form: the saved/PDF417 value, else the one implied by the licence region. */
function licenceIssuingCountryOf(issuingCountry: string | undefined, licenceRegion: string | undefined): string {
  const cc = (issuingCountry || "").trim().toUpperCase();
  if (cc === "US" || cc === "CA") return cc;
  return regionCountry(licenceRegion);
}


function confidenceLabel(conf: unknown): "High" | "Med" | "Low" | null {
  const n = typeof conf === "number" ? conf : Number(conf);
  if (!Number.isFinite(n)) return null;
  if (n >= 0.9) return "High";
  if (n >= 0.75) return "Med";
  return "Low";
}

function getIntake(app: PersonApplication | null): Record<string, any> {
  return (app?.intake_payload as any) || {};
}

/** Match `uploadPersonApplicationDlFile` — which `file_id` to pass to `/application/file` for previews. */
function resolveDlThumbFileId(docType: DocType, intake: Record<string, any>): string | null {
  const files = intake.files as Record<string, any> | undefined;
  if (!files || typeof files !== "object") return null;
  const fileMeta = files[docType];
  if (!fileMeta || typeof fileMeta !== "object") return null;
  const processedMeta = files[`${docType}_PROCESSED`];
  const fileId = fileMeta.file_id ?? fileMeta.storage_key;
  const id =
    fileMeta.enh_file_id ??
    processedMeta?.enh_file_id ??
    processedMeta?.file_id ??
    processedMeta?.storage_key ??
    fileId;
  return typeof id === "string" && id.length > 0 ? id : null;
}

function hasStoredDlSide(docType: DocType, intake: Record<string, any>): boolean {
  return resolveDlThumbFileId(docType, intake) != null;
}

function dlUiStateFromIntake(intake: Record<string, any>, docType: DocType): DlUiState {
  const meta = intake.files?.[docType];
  if (meta?.dl_preprocess_status === "PROCESSED") return "SUCCESS";
  if (meta?.dl_preprocess_status === "FAILED") return "FAILED";
  if (hasStoredDlSide(docType, intake)) return "SUCCESS";
  return "IDLE";
}

function dlSideConfirmed(intake: Record<string, any>, docType: DocType): boolean {
  return intake?.files?.[docType]?.dl_user_confirmed === true;
}

function applyApplicationDlRefresh(
  data: PersonApplication,
  token: string,
  setPreviewUrl: Dispatch<SetStateAction<Record<DocType, string | null>>>,
): { intake: Record<string, any>; dlState: Record<DocType, DlUiState> } {
  const intake = (data.intake_payload as Record<string, any>) || {};
  const dlState: Record<DocType, DlUiState> = {
    CDL_FRONT: dlUiStateFromIntake(intake, "CDL_FRONT"),
    CDL_BACK: dlUiStateFromIntake(intake, "CDL_BACK"),
  };
  void (async () => {
    const updates: Partial<Record<DocType, string>> = {};
    for (const docType of ["CDL_FRONT", "CDL_BACK"] as DocType[]) {
      const fid = resolveDlThumbFileId(docType, intake);
      if (!fid) continue;
      try {
        const url = await getPersonApplicationFileThumbnail({ appId: data.id, fileId: fid, onboardingToken: token });
        updates[docType] = url;
      } catch {
        /* preview optional */
      }
    }
    if (Object.keys(updates).length > 0) {
      setPreviewUrl((prev) => {
        const next = { ...prev };
        (["CDL_FRONT", "CDL_BACK"] as DocType[]).forEach((d) => {
          const u = updates[d];
          if (u != null) {
            const old = prev[d];
            if (old?.startsWith("blob:")) URL.revokeObjectURL(old);
            next[d] = u;
          }
        });
        return next;
      });
    }
  })();
  return { intake, dlState };
}

function parseOnboardingStep(raw: unknown): Step | null {
  if (typeof raw === "number" && Number.isInteger(raw) && raw >= 0 && raw <= 3) return raw as Step;
  if (typeof raw === "string" && /^[0-3]$/.test(raw)) return Number(raw) as Step;
  return null;
}

function formatDateAsTyped(raw: string): string {
  const digits = raw.replace(/\D/g, "").slice(0, 8);
  if (digits.length <= 4) return digits;
  if (digits.length <= 6) return `${digits.slice(0, 4)}-${digits.slice(4)}`;
  return `${digits.slice(0, 4)}-${digits.slice(4, 6)}-${digits.slice(6, 8)}`;
}

function hasReadableValue(value: unknown): boolean {
  return cleanIntakeText(value).length > 0;
}

function shouldShowDlSource(source: unknown, edited: boolean | undefined, value: unknown): boolean {
  return Boolean(source) && !edited && hasReadableValue(value);
}

function dlSourceConfidence(source: unknown): unknown {
  if (!source || typeof source !== "object") return undefined;
  return (source as { confidence?: unknown }).confidence;
}

/** Left-edge accent for unedited DL-filled fields that need review (Low confidence only). */
function dlReviewAccent(source: unknown, edited: boolean | undefined, value: unknown): string {
  if (!shouldShowDlSource(source, edited, value)) return "";
  if (confidenceLabel(dlSourceConfidence(source)) !== "Low") return "";
  return "border-l-4 border-l-orange-500";
}

function dlReviewAccentAny(
  entries: Array<{ source: unknown; edited?: boolean; value: unknown }>,
): string {
  for (const { source, edited, value } of entries) {
    const accent = dlReviewAccent(source, edited, value);
    if (accent) return accent;
  }
  return "";
}

type SubmittedInfo = {
  message: string;
  applicant_name?: string | null;
  application_number?: number | null;
  company_name?: string | null;
  company_email?: string | null;
  company_phone?: string | null;
};

function parseApiDetailMessage(raw: string): string | null {
  if (!raw.trim()) return null;
  try {
    const parsed = JSON.parse(raw) as { detail?: string | { code?: string; message?: string } };
    const d = parsed.detail;
    if (typeof d === "string" && d.trim()) return d;
    if (d && typeof d === "object" && typeof d.message === "string" && d.message.trim()) {
      return d.message;
    }
  } catch {
    /* not JSON */
  }
  return null;
}

function userFacingErrorMessage(error: unknown, fallback: string): string {
  const raw = typeof error === "string" ? error : (error as any)?.message;
  const status = Number((error as any)?.status);
  const parsedDetail = typeof raw === "string" ? parseApiDetailMessage(raw) : null;
  const message = parsedDetail || (typeof raw === "string" ? raw.trim() : "");
  if (status === 413) {
    return "This image file is too large. Please upload a smaller image.";
  }
  if (!message) return fallback;

  const lower = message.toLowerCase();
  if (
    lower.includes("413") ||
    lower.includes("request entity too large") ||
    lower.includes("payload too large") ||
    lower.includes("too large body")
  ) {
    return "This image file is too large. Please upload a smaller image.";
  }
  if (
    lower.includes("<html") ||
    lower.includes("<!doctype") ||
    lower.includes("504") ||
    lower.includes("gateway time-out") ||
    lower.includes("gateway timeout") ||
    lower.includes("timed out")
  ) {
    return "This upload is taking longer than expected. Please wait a moment and try again.";
  }
  if (lower.includes("failed to fetch") || lower.includes("networkerror")) {
    return "We could not reach the server. Please check your connection and try again.";
  }
  if (lower.includes("invalid or expired invite")) {
    return "This onboarding link has expired. Please request a new one.";
  }
  if (lower.includes("application already submitted")) {
    return "This application has already been submitted.";
  }
  if (
    lower.includes("could not read license") ||
    lower.includes("cannot read") ||
    lower.includes("license_extract_error") ||
    lower.includes("traceback") ||
    message.startsWith("{") ||
    message.startsWith("<")
  ) {
    return fallback;
  }
  return message.length > 180 ? fallback : message;
}

function ProgressBar({ step }: { step: Step }) {
  return (
    <div className="flex items-start gap-0 mb-10 relative">
      <div className="absolute top-5 left-5 right-5 h-0.5 bg-gray-700 z-0" />
      <div
        className="absolute top-5 left-5 h-0.5 bg-gradient-to-r from-orange-500 to-red-600 z-10 transition-all duration-500"
        style={{ width: step === 0 ? "0%" : step === 1 ? "33%" : step === 2 ? "66%" : "99%" }}
      />
      {STEPS.map((label, i) => (
        <div key={i} className="flex-1 flex flex-col items-center gap-2 relative z-20">
          <div className={`w-10 h-10 rounded-full flex items-center justify-center text-sm font-bold transition-all duration-300 ${
            i < step ? "bg-green-500 text-black" : i === step ? "bg-orange-500 text-black shadow-lg shadow-orange-500/40" : "bg-gray-800 border border-gray-600 text-gray-400"
          }`}>
            {i < step ? "✓" : i + 1}
          </div>
          <span className={`text-center text-xs font-semibold tracking-wide uppercase ${
            i === step ? "text-orange-400" : i < step ? "text-green-400" : "text-gray-500"
          }`} style={{ fontSize: 10 }}>{label}</span>
        </div>
      ))}
    </div>
  );
}

function SectionTitle({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex items-center gap-2 mb-4">
      <div className="w-1 h-5 bg-orange-500 rounded" />
      <h3 className="text-orange-400 font-bold uppercase tracking-widest text-sm">{children}</h3>
    </div>
  );
}

function Field({ label, children, half }: { label: string; children: React.ReactNode; half?: boolean }) {
  return (
    <div className={half ? "col-span-1" : "col-span-2 sm:col-span-1"}>
      <label className="block text-xs font-semibold uppercase tracking-widest text-gray-400 mb-1">{label}</label>
      {children}
    </div>
  );
}

const inp = "w-full rounded-lg border border-gray-600 bg-gray-700/50 px-3 py-2 text-sm text-white placeholder-gray-500 focus:outline-none focus:ring-2 focus:ring-orange-500 focus:border-orange-500";
const inpErr = "border-rose-500 ring-2 ring-rose-500/50 focus:ring-rose-500 focus:border-rose-500";
const sel = inp + " appearance-none";

function TypedDateInput({
  value,
  onChange,
  className,
}: {
  value: string;
  onChange: (value: string) => void;
  className: string;
}) {
  return (
    <input
      className={className}
      type="text"
      inputMode="numeric"
      maxLength={10}
      placeholder="YYYY-MM-DD"
      value={value}
      onChange={(e) => onChange(formatDateAsTyped(e.target.value))}
    />
  );
}

/** Values read from the licence that could not be accepted as read (intake_payload.needs_fix). */
function NeedsFixNotice({ intake }: { intake: unknown }) {
  const marks = Object.values((intake as { needs_fix?: Record<string, string> } | null | undefined)?.needs_fix ?? {});
  if (!marks.length) return null;
  return (
    <div className="mb-4 rounded-lg border border-amber-500/40 bg-amber-500/10 px-4 py-3 text-sm text-amber-300">
      Please correct your address: {[...new Set(marks)].join(" ")}
    </div>
  );
}

export default function OnboardingApplicantPage() {
  const [searchParams] = useSearchParams();
  const token = (searchParams.get("token") || "").trim();

  const [loading, setLoading] = useState(true);
  const [applicationClosed, setApplicationClosed] = useState(false);
  const [closedMessage, setClosedMessage] = useState<string | null>(null);
  const [submittedInfo, setSubmittedInfo] = useState<SubmittedInfo | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [app, setApp] = useState<PersonApplication | null>(null);
  const [step, setStep] = useState<Step>(0);
  const [saving, setSaving] = useState(false);
  const [submitted, setSubmitted] = useState(false);
  const [documentResumeActive, setDocumentResumeActive] = useState(false);

  const [dlState, setDlState] = useState<Record<DocType, DlUiState>>({ CDL_FRONT: "IDLE", CDL_BACK: "IDLE" });
  const [dlMessage, setDlMessage] = useState<Record<DocType, string>>({ CDL_FRONT: "", CDL_BACK: "" });
  const [previewUrl, setPreviewUrl] = useState<Record<DocType, string | null>>({ CDL_FRONT: null, CDL_BACK: null });
  const previewRef = useRef(previewUrl);
  previewRef.current = previewUrl;

  // Step 2 local state
  const [form, setForm] = useState({ ...EMPTY_FORM });
  const [phoneRows, setPhoneRows] = useState<PersonPhoneRow[]>(() => phoneRowsFromIntake({ phone: "" }));
  const [taxIdOnFile, setTaxIdOnFile] = useState(false);
  const [taxIdOnFileLast4, setTaxIdOnFileLast4] = useState<string | null>(null);

  // Step 3 local state
  const [jobs, setJobs] = useState<JobEntry[]>([{ ...EMPTY_JOB }]);
  const [refs, setRefs] = useState<RefEntry[]>([{ ...EMPTY_REF }, { ...EMPTY_REF }]);

  // Step 4 local state
  const [docUploaded, setDocUploaded] = useState<Record<string, string>>({});
  const [docUploading, setDocUploading] = useState<string | null>(null);
  const [eqBusy, setEqBusy] = useState<string | null>(null);
  const [eqNote, setEqNote] = useState<Record<string, string>>({});
  const isOO = app?.application_type === "OWNER_OPERATOR";
  // The role config (server: APPLICATION_ROLE_FIELDS) decides what this application type is asked. No config = DRIVER.
  const rc = app?.role_config ?? null;
  const noLicence = !!rc?.no_licence_option && form.no_drivers_licence === "yes";
  const photoIdIsPassport = form.photo_id_type === "passport";
  // A role limited to one country (DISPATCHER: Canada) is not asked for it: the country is set from the config.
  const onlyLicenceCountry = rc && rc.licence_countries.length === 1 ? rc.licence_countries[0] : "";
  const onlyAddressCountry = rc && rc.address_countries.length === 1 ? rc.address_countries[0] : "";
  useEffect(() => {
    if (!onlyLicenceCountry && !onlyAddressCountry) return;
    setForm((f) => {
      const next = { ...f };
      if (onlyLicenceCountry && f.license_issuing_country !== onlyLicenceCountry) next.license_issuing_country = onlyLicenceCountry;
      if (onlyAddressCountry && f.address_country !== onlyAddressCountry) next.address_country = onlyAddressCountry;
      return next;
    });
  }, [onlyLicenceCountry, onlyAddressCountry, form.license_issuing_country, form.address_country]);
  const [agree1, setAgree1] = useState(false);
  const [agree2, setAgree2] = useState(false);
  const [agree3, setAgree3] = useState(false);

  const resumeDocsOnly = documentResumeActive && submitted;

  // When Next is clicked and validation fails, show red borders on missing/wrong fields
  const [showValidationStep0, setShowValidationStep0] = useState(false);
  const [showValidationStep1, setShowValidationStep1] = useState(false);
  const [showValidationStep2, setShowValidationStep2] = useState(false);

  useEffect(() => {
    return () => {
      (["CDL_FRONT", "CDL_BACK"] as DocType[]).forEach((d) => {
        const u = previewRef.current[d];
        if (u?.startsWith("blob:")) URL.revokeObjectURL(u);
      });
    };
  }, []);

  useEffect(() => applyNoReferrerPolicy(), []);

  useEffect(() => {
    if (!token) { setLoading(false); setError("No token in URL. Use the link from your invite."); return; }
    let cancelled = false;
    (async () => {
      try {
        const data = await getPersonApplicationByOnboardingToken(token);
        if (cancelled) return;
        setApp(data);
        applyTaxIdFromApplication(data);
        const intake = (data.intake_payload as any) || {};
        const hydrated = hydrateOnboardingFormFromIntake(
          {
            ...EMPTY_FORM,
            email: data.email || cleanIntakeText(intake.email) || "",
            phone: data.phone || cleanIntakeText(intake.phone) || "",
          },
          intake,
          "initial",
        );
        setForm(hydrated);
        setPhoneRows(
          phoneRowsFromIntake({
            phone: hydrated.phone || cleanIntakeText(intake.phone) || data.phone,
            mobile_phone: cleanIntakeText(intake.mobile_phone),
            home_phone: cleanIntakeText(intake.home_phone),
            work_phone: cleanIntakeText(intake.work_phone),
            whatsapp_phone: cleanIntakeText(intake.whatsapp_phone),
          }),
        );
        setPreviewUrl((prev) => {
          (["CDL_FRONT", "CDL_BACK"] as DocType[]).forEach((docType) => {
            const old = prev[docType];
            if (old?.startsWith("blob:")) URL.revokeObjectURL(old);
          });
          return { CDL_FRONT: null, CDL_BACK: null };
        });
        setDlState({
          CDL_FRONT: dlUiStateFromIntake(intake, "CDL_FRONT"),
          CDL_BACK: dlUiStateFromIntake(intake, "CDL_BACK"),
        });
        setDlMessage({ CDL_FRONT: "", CDL_BACK: "" });
        if (typeof intake.agree_info_accurate === "boolean") setAgree1(intake.agree_info_accurate);
        if (typeof intake.agree_background_check === "boolean") setAgree2(intake.agree_background_check);
        if (typeof intake.agree_dot_compliance === "boolean") setAgree3(intake.agree_dot_compliance);
        if (intake.jobs) setJobs(intake.jobs);
        if (intake.refs) setRefs(intake.refs);
        setSubmitted(data.status === "SUBMITTED" || data.status === "APPROVED");
        const resume = !!(data as { document_resume_active?: boolean }).document_resume_active;
        setDocumentResumeActive(resume);
        // Document-resume links must open step 3 only; saved onboarding_step is often 0 and would override.
        if ((data.status === "SUBMITTED" || data.status === "APPROVED") && resume) {
          setStep(3);
        } else {
          const restoredStep = parseOnboardingStep(intake.onboarding_step);
          if (restoredStep !== null) setStep(restoredStep);
        }
        const docs = intake.documents as Record<string, { original_filename?: string }> | undefined;
        if (docs && typeof docs === "object") {
          const next: Record<string, string> = {};
          Object.keys(docs).forEach((k) => {
            const name = docs[k]?.original_filename;
            if (name) next[k] = name;
          });
          setDocUploaded((prev) => ({ ...prev, ...next }));
        }

        const appId = data.id;
        (async () => {
          const updates: Partial<Record<DocType, string>> = {};
          for (const docType of ["CDL_FRONT", "CDL_BACK"] as DocType[]) {
            const fid = resolveDlThumbFileId(docType, intake);
            if (!fid) continue;
            try {
              const url = await getPersonApplicationFileThumbnail({ appId, fileId: fid, onboardingToken: token });
              updates[docType] = url;
            } catch {
              /* keep SUCCESS + stored file; preview may stay empty if file fetch fails */
            }
          }
          if (cancelled) return;
          if (Object.keys(updates).length > 0) {
            setPreviewUrl((prev) => {
              const next = { ...prev };
              (["CDL_FRONT", "CDL_BACK"] as DocType[]).forEach((d) => {
                const u = updates[d];
                if (u != null) {
                  const old = prev[d];
                  if (old?.startsWith("blob:")) URL.revokeObjectURL(old);
                  next[d] = u;
                }
              });
              return next;
            });
          }
        })();
      } catch (e: unknown) {
        if (!cancelled) {
          if (isApplicationClosedApiError(e)) {
            setApplicationClosed(true);
            const rawErr = e instanceof Error ? e.message : "";
            setClosedMessage(parseApiDetailMessage(rawErr) ?? (rawErr || null));
            try {
              const d = (JSON.parse(rawErr) as { detail?: { code?: string } & Record<string, unknown> }).detail;
              setSubmittedInfo(d && typeof d === "object" && d.code === "application_submitted" ? (d as SubmittedInfo) : null);
            } catch {
              setSubmittedInfo(null);
            }
            setApp(null);
            setError(null);
          } else {
            setError(e instanceof Error ? e.message : "Could not load onboarding link");
          }
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => { cancelled = true; };
  }, [token]);

  const intake = useMemo(() => getIntake(app), [app]);
  const sources = useMemo(() => (intake.field_sources || {}) as Record<string, any>, [intake]);
  const edited = useMemo(() => (intake.user_edited_fields || {}) as Record<string, boolean>, [intake]);

  function applyTaxIdFromApplication(data: PersonApplication) {
    const onFile = !!data.tax_id_on_file;
    setTaxIdOnFile(onFile);
    setTaxIdOnFileLast4(onFile ? data.tax_id_last4?.trim() || null : null);
  }

  function handlePhoneApplicationUpdated(data: PersonApplication) {
    setApp(data);
    applyTaxIdFromApplication(data);
    const { dlState: nextDlState } = applyApplicationDlRefresh(data, token, setPreviewUrl);
    setDlState(nextDlState);
    const extract = (data.intake_payload as Record<string, unknown> | undefined)?.license_extract_status;
    const backConfirmed = dlSideConfirmed((data.intake_payload as Record<string, any>) || {}, "CDL_BACK");
    setDlMessage({
      CDL_FRONT: "",
      CDL_BACK:
        backConfirmed && extract && extract !== "SUCCESS"
          ? "We could not read the barcode on this photo. The photo is saved — upload again or enter details manually."
          : "",
    });
    setForm((prev) =>
      hydrateOnboardingFormFromIntake(prev, (data.intake_payload as Record<string, unknown>) || {}, "after_dl_upload"),
    );
  }

  const refreshInFlightRef = useRef(false);
  const refreshPendingRef = useRef(false);

  const refreshApplicationOnce = useCallback(async (): Promise<void> => {
    if (!token) return;
    if (refreshInFlightRef.current) {
      refreshPendingRef.current = true;
      return;
    }
    refreshInFlightRef.current = true;
    try {
      do {
        refreshPendingRef.current = false;
        const data = await getPersonApplicationByOnboardingToken(token);
        handlePhoneApplicationUpdated(data);
      } while (refreshPendingRef.current);
    } finally {
      refreshInFlightRef.current = false;
    }
  }, [token]);

  useEffect(() => {
    if (!token || resumeDocsOnly || step !== 0 || submitted) return;
    const es = new EventSource(buildApplicantApplicationEventsUrl(token));
    es.onopen = () => {
      void refreshApplicationOnce();
    };
    es.addEventListener("application_changed", () => {
      void refreshApplicationOnce();
    });
    return () => {
      es.close();
    };
  }, [token, resumeDocsOnly, step, submitted, refreshApplicationOnce]);

  async function uploadDl(docType: DocType, file: File): Promise<boolean> {
    if (!app) return false;
    setError(null);
    setDlState(s => ({ ...s, [docType]: "UPLOADING" }));
    setDlMessage(m => ({ ...m, [docType]: docType === "CDL_FRONT" ? "Uploading front image..." : "Uploading back image..." }));
    const timer = window.setTimeout(() => {
      setDlState(s => s[docType] === "UPLOADING" ? { ...s, [docType]: "SCANNING" } : s);
      setDlMessage(m => ({
        ...m,
        [docType]: "Processing licence image...",
      }));
    }, 600);
    try {
      const resp = await uploadPersonApplicationDlFile({ appId: app.id, onboardingToken: token, docType, file });
      window.clearTimeout(timer);
      const fileMeta = (resp.intake_payload as any)?.files?.[docType];
      const ok = resp.file_id != null && fileMeta?.dl_preprocess_status === "PROCESSED";
      setDlState(s => ({ ...s, [docType]: ok ? "SUCCESS" : "FAILED" }));
      setDlMessage(m => ({
        ...m,
        [docType]: ok ? "" : "We could not process this licence image. Please try again.",
      }));
      setApp(prev => prev ? { ...prev, intake_payload: resp.intake_payload ?? prev.intake_payload } : prev);
      if (ok) {
        const files = (resp.intake_payload as any)?.files ?? {};
        const thumbFileId =
          files[docType]?.enh_file_id ??
          files[`${docType}_PROCESSED`]?.storage_key ??
          resp.sanitized_file_id ??
          resp.file_id!;
        try {
          const thumbUrl = await getPersonApplicationFileThumbnail({ appId: app.id, fileId: thumbFileId, onboardingToken: token });
          setPreviewUrl(prev => {
            const old = prev[docType];
            if (old?.startsWith("blob:")) URL.revokeObjectURL(old);
            return { ...prev, [docType]: thumbUrl };
          });
        } catch {}
      }
      return ok;
    } catch (e: any) {
      window.clearTimeout(timer);
      setDlState(s => ({ ...s, [docType]: "FAILED" }));
      setError(userFacingErrorMessage(e, "We could not upload your license right now. Please try again."));
      return false;
    }
  }

  async function handleDlUploadSide(side: "front" | "back", file: File): Promise<boolean> {
    const docType: DocType = side === "front" ? "CDL_FRONT" : "CDL_BACK";
    return uploadDl(docType, file);
  }

  async function handleDlConfirmSide(side: "front" | "back", rotateCwDeg = 0): Promise<boolean> {
    if (!app || !token) return false;
    const docType: DocType = side === "front" ? "CDL_FRONT" : "CDL_BACK";
    setError(null);
    setDlMessage((m) => ({
      ...m,
      [docType]: docType === "CDL_BACK" ? "Reading licence barcode…" : "Saving photo…",
    }));
    try {
      const resp = await confirmPersonApplicationDlSide({
        onboardingToken: token,
        docType,
        rotateCwDeg,
      });
      setApp((prev) => (prev ? { ...prev, intake_payload: resp.intake_payload ?? prev.intake_payload } : prev));
      const extract = resp.license_extract_status;
      if (docType === "CDL_BACK" && extract && extract !== "SUCCESS") {
        setDlMessage((m) => ({
          ...m,
          [docType]:
            extract === "FAILED"
              ? "We could not read the barcode on this photo. The photo is saved — upload again or enter details manually."
              : "We could not read licence details from this photo. The photo is saved — you can enter details manually.",
        }));
      } else {
        setDlMessage((m) => ({ ...m, [docType]: "" }));
      }
      setForm((prev) =>
        hydrateOnboardingFormFromIntake(prev, (resp.intake_payload as Record<string, unknown>) || {}, "after_dl_upload"),
      );
      return true;
    } catch (e: unknown) {
      setError(userFacingErrorMessage(e, "Could not confirm this photo. Please try again."));
      return false;
    }
  }

  async function resetSavedDraft() {
    if (!app) return;
    const confirmed = window.confirm("Clear all saved onboarding data for this draft and start over?");
    if (!confirmed) return;

    setSaving(true);
    setError(null);
    try {
      const resetApp = await resetPersonApplicationDraft({ appId: app.id, onboardingToken: token });
      const intake = (resetApp.intake_payload as Record<string, any>) || {};
      setApp(resetApp);
      applyTaxIdFromApplication(resetApp);
      setForm(hydrateOnboardingFormFromIntake({ ...EMPTY_FORM }, intake, "initial"));
      setJobs([{ ...EMPTY_JOB }]);
      setRefs([{ ...EMPTY_REF }, { ...EMPTY_REF }]);
      setDocUploaded({});
      setDocUploading(null);
      setAgree1(false);
      setAgree2(false);
      setAgree3(false);
      setStep(0);
      setShowValidationStep0(false);
      setShowValidationStep1(false);
      setShowValidationStep2(false);
      setDlState({ CDL_FRONT: "IDLE", CDL_BACK: "IDLE" });
      setDlMessage({ CDL_FRONT: "", CDL_BACK: "" });
      setPreviewUrl((prev) => {
        (["CDL_FRONT", "CDL_BACK"] as DocType[]).forEach((docType) => {
          const old = prev[docType];
          if (old?.startsWith("blob:")) URL.revokeObjectURL(old);
        });
        return { CDL_FRONT: null, CDL_BACK: null };
      });
    } catch (e: any) {
      setError(userFacingErrorMessage(e, "We could not clear the saved onboarding data right now."));
    } finally {
      setSaving(false);
    }
  }

  function photoIdDocUploaded(slot: "photo_id_front" | "photo_id_back"): boolean {
    return !!docUploaded[slot] || !!(((app?.intake_payload as any)?.documents || {})[slot]);
  }

  function canProceedStep0(): boolean {
    if (noLicence) {
      const t = (s: string) => (s || "").trim();
      return (
        t(form.photo_id_type).length > 0 &&
        t(form.photo_id_issued_by).length > 0 &&
        t(form.photo_id_number).length > 0 &&
        t(form.photo_id_expiry).length > 0 &&
        photoIdDocUploaded("photo_id_front") &&
        (photoIdIsPassport || photoIdDocUploaded("photo_id_back"))
      );
    }
    const hasFront = dlSideConfirmed(intake, "CDL_FRONT");
    const hasBack = dlSideConfirmed(intake, "CDL_BACK");
    const hasLicenseNumber = (form.driver_license_number || "").trim().length > 0;
    const hasRegion = (form.license_region || "").trim().length > 0;
    const hasExpiry = (form.license_expiry || "").trim().length > 0;
    const hasClass = !licenceClassRequired(rc) || (form.cdl_class || "").trim().length > 0;
    const allFieldsFilled = hasLicenseNumber && hasRegion && hasExpiry && hasClass;
    return hasFront && hasBack && allFieldsFilled;
  }

  function step0ValidationMessage(): string {
    const missing: string[] = [];
    if (noLicence) {
      if (!(form.photo_id_type || "").trim()) missing.push("Type of photo ID");
      if (!(form.photo_id_issued_by || "").trim()) missing.push("Issued by");
      if (!(form.photo_id_number || "").trim()) missing.push("ID number");
      if (!(form.photo_id_expiry || "").trim()) missing.push("Expiry date");
      if (!photoIdDocUploaded("photo_id_front")) missing.push("front of the photo ID");
      if (!photoIdIsPassport && !photoIdDocUploaded("photo_id_back")) missing.push("back of the photo ID");
      return `Please complete the photo ID details and upload it before continuing. Missing: ${missing.join(", ")}.`;
    }
    if (!dlSideConfirmed(intake, "CDL_FRONT")) missing.push("front of driver license (Use This Photo)");
    if (!dlSideConfirmed(intake, "CDL_BACK")) missing.push("back of driver license (Use This Photo)");
    if (!(form.driver_license_number || "").trim()) missing.push("License Number");
    if (!(form.license_region || "").trim()) missing.push("State/Province Issued");
    if (!(form.license_expiry || "").trim()) missing.push("Expiry Date");
    if (licenceClassRequired(rc) && !(form.cdl_class || "").trim()) missing.push("CDL Class");
    return `Please upload both sides of your driver license and complete all license detail fields before continuing. Missing: ${missing.join(", ")}.`;
  }

  function taxIdSatisfied(): boolean {
    if (!taxIdRequired(rc)) return true;
    if (taxIdOnFile) return true;
    return (form.ssn || "").replace(/\D/g, "").length === 9;
  }

  /** Owner-Operator track: first thing still needed in the company and equipment answers (mirrors the server check). */
  function ooMissing(): string | null {
    if (!isOO) return null;
    const t = (s: string) => (s || "").trim();
    const yearOk = (s: string) => /^\d{4}$/.test(t(s)) && Number(t(s)) >= 1950 && Number(t(s)) <= new Date().getFullYear() + 1;
    if (!t(form.corporation_legal_name)) return "Company legal name";
    if (!t(form.equipment_truck_make)) return "Truck make";
    if (!t(form.equipment_truck_model)) return "Truck model";
    if (!yearOk(form.equipment_truck_year)) return "Truck year (four digits)";
    if (!t(form.equipment_truck_odometer) || Number.isNaN(Number(t(form.equipment_truck_odometer))) || !["km", "mi"].includes(t(form.equipment_truck_odometer_unit))) return "Truck mileage and KM/Miles";
    if (!["yes", "no"].includes(t(form.equipment_supplies_trailer))) return "Whether you are supplying a trailer";
    if (t(form.equipment_supplies_trailer) === "yes") {
      if (!t(form.equipment_trailer_make) || !t(form.equipment_trailer_model)) return "Trailer make and model";
      if (!yearOk(form.equipment_trailer_year)) return "Trailer year (four digits)";
    }
    return null;
  }

  /** Optional registration upload: the Asset AI reader fills empty year/make/model; the file is kept with the application. */
  function renderRegistrationRead(kind: "truck" | "trailer") {
    const slot = `${kind}_registration`;
    const busy = eqBusy === slot;
    const setBusy = (b: boolean) => setEqBusy(b ? slot : null);
    const note = eqNote[slot] ?? null;
    const setNote = (n: string | null) => setEqNote(m => ({ ...m, [slot]: n ?? "" }));
    return (
      <div className="rounded-xl border border-gray-700 bg-gray-800/60 p-3 text-xs text-gray-300">
        <div className="font-semibold text-white mb-1">{kind === "truck" ? "Truck" : "Trailer"} registration (optional)</div>
        <div className="mb-2 text-gray-400">Upload it and we will read the year, make and model for you. Check what we fill in; you can always type the details yourself.</div>
        <label className={`inline-flex items-center gap-2 rounded-lg border px-3 py-2 font-medium cursor-pointer ${docUploaded[slot] ? "border-green-500/40 text-green-400" : "border-gray-600 text-gray-300 hover:border-orange-500"} ${busy ? "opacity-70 pointer-events-none" : ""}`}>
          <input type="file" accept=".pdf,application/pdf,.jpg,.jpeg,.png,.heic,.heif,.webp,image/jpeg,image/png,image/heic,image/heif,image/webp" className="sr-only" aria-label={`${kind} registration file`}
            onChange={async (e) => {
              const f = e.target.files?.[0];
              if (!f || !app) return;
              setBusy(true); setNote(null); setError(null);
              try {
                const updated = await uploadPersonApplicationDocument({ appId: app.id, onboardingToken: token, docType: slot, file: f });
                setApp(updated);
                setDocUploaded(d => ({ ...d, [slot]: f.name }));
                try {
                  const r = await readApplicantRegistration({ onboardingToken: token, kind, file: f });
                  if (r.status === "ok") {
                    const filled: string[] = [];
                    setForm(prev => {
                      const next: Record<string, string> = { ...prev };
                      for (const k of ["year", "make", "model"] as const) {
                        const key = `equipment_${kind}_${k}`;
                        const v = r.suggestions?.[k];
                        if (v && !String(next[key] ?? "").trim()) { next[key] = String(v); filled.push(k); }
                      }
                      return next as typeof prev;
                    });
                    setNote("Registration saved. Please check the details we filled in.");
                  } else {
                    setNote(r.message ?? "Registration saved. We could not read it, please type the details.");
                  }
                } catch {
                  setNote("Registration saved. We could not read it, please type the details.");
                }
              } catch (err: any) {
                setError(err?.message || "Upload failed");
              } finally {
                setBusy(false);
                e.target.value = "";
              }
            }} />
          {busy ? "Reading…" : docUploaded[slot] ? `✓ ${docUploaded[slot].substring(0, 24)}` : "📎 Upload registration"}
        </label>
        {note && <div className="mt-2 text-amber-400" role="status">{note}</div>}
      </div>
    );
  }

  function renderDocUpload(label: string, slot: string) {
    return (
      <div className="flex items-center justify-between gap-3 rounded-xl border border-gray-700 bg-gray-800/60 px-3 py-2 text-xs text-gray-300">
        <span>{label}</span>
        <label className={`inline-flex items-center gap-2 rounded-lg border px-3 py-1.5 font-medium cursor-pointer ${docUploaded[slot] ? "border-green-500/40 text-green-400" : "border-gray-600 text-gray-300 hover:border-orange-500"} ${docUploading === slot ? "opacity-70 pointer-events-none" : ""}`}>
          <input type="file" accept=".pdf,application/pdf,.jpg,.jpeg,.png,.heic,.heif,.webp,image/jpeg,image/png,image/heic,image/heif,image/webp" className="sr-only" aria-label={label}
            onChange={async (e) => {
              const f = e.target.files?.[0];
              if (!f || !app) return;
              setDocUploading(slot); setError(null);
              try {
                const updated = await uploadPersonApplicationDocument({ appId: app.id, onboardingToken: token, docType: slot, file: f });
                setApp(updated);
                setDocUploaded(d => ({ ...d, [slot]: f.name }));
              } catch (err: any) {
                setError(err?.message || "Upload failed");
              } finally {
                setDocUploading(null);
                e.target.value = "";
              }
            }} />
          {docUploading === slot ? "Uploading…" : docUploaded[slot] ? `✓ ${docUploaded[slot].substring(0, 24)}` : "📎 Choose File"}
        </label>
      </div>
    );
  }

  function canProceedStep1(): boolean {
    const trim = (s: string) => (s || "").trim();
    const cc = trim(form.address_country).toUpperCase();
    const hasPostalOrZip =
      cc === "CA"
        ? trim(form.address_postal).length > 0
        : cc === "US"
          ? trim(form.zip_code).length > 0
          : trim(form.address_postal).length > 0 || trim(form.zip_code).length > 0;
    return (
      ooMissing() === null &&
      trim(form.first_name).length > 0 &&
      trim(form.last_name).length > 0 &&
      trim(form.email).length > 0 &&
      firstNonEmptyPhone(phoneRows).length > 0 &&
      trim(form.address_street).length > 0 &&
      trim(form.address_city).length > 0 &&
      (trim(form.address_region).length > 0 || hasPostalOrZip) &&
      trim(form.address_country).length > 0 &&
      taxIdSatisfied()
    );
  }

  function step1ValidationMessage(): string {
    const missing: string[] = [];
    if (!(form.first_name || "").trim()) missing.push("First Name");
    if (!(form.last_name || "").trim()) missing.push("Last Name");
    if (!(form.email || "").trim()) missing.push("Email");
    if (!firstNonEmptyPhone(phoneRows)) missing.push("Phone");
    if (!(form.address_street || "").trim()) missing.push("Street Address");
    if (!(form.address_city || "").trim()) missing.push("City");
    const cc = (form.address_country || "").trim().toUpperCase();
    const needPostal =
      cc === "CA"
        ? !(form.address_postal || "").trim()
        : cc === "US"
          ? !(form.zip_code || "").trim()
          : !(form.address_postal || "").trim() && !(form.zip_code || "").trim();
    if (!(form.address_region || "").trim() && needPostal) {
      missing.push(
        cc === "CA"
          ? "State/Region or Postal Code"
          : cc === "US"
            ? "State/Region or ZIP Code"
            : "State/Region or Postal/ZIP Code",
      );
    }
    if (!(form.address_country || "").trim()) missing.push("Country");
    if (!taxIdSatisfied()) missing.push(rc?.labels?.tax_id_label ? `${rc.labels.tax_id_label} (9 digits)` : "SSN or SIN (9 digits)");
    const oo = ooMissing();
    if (oo) missing.push(oo);
    return `Please complete all required personal information fields before continuing. Missing: ${missing.join(", ")}.`;
  }

  function canProceedStep2(): boolean {
    const atLeastOneJob = jobs.some(
      (j) =>
        (j.company_name || "").trim() &&
        (j.position_title || "").trim() &&
        (j.start_date || "").trim()
    );
    const twoRefs = refs.length >= 2 && refs.every((r) => (r.full_name || "").trim() && ((r.phone || "").trim() || (r.email || "").trim()));
    return atLeastOneJob && twoRefs;
  }

  function step2ValidationMessage(): string {
    const missing: string[] = [];
    if (!jobs.some((j) => (j.company_name || "").trim() && (j.position_title || "").trim() && (j.start_date || "").trim())) {
      missing.push("at least one employer with Company, Position, and Start Date");
    }
    if (refs.length < 2 || !refs.every((r) => (r.full_name || "").trim() && ((r.phone || "").trim() || (r.email || "").trim()))) {
      missing.push("two professional references with name and contact (phone or email)");
    }
    return `Please complete work history and references before continuing. Missing: ${missing.join("; ")}.`;
  }

  async function saveAndNext(nextStep: Step) {
    if (!app) return;
    if (step === 0 && !canProceedStep0()) {
      setShowValidationStep0(true);
      setError(step0ValidationMessage());
      return;
    }
    if (step === 1 && !canProceedStep1()) {
      setShowValidationStep1(true);
      setError(step1ValidationMessage());
      return;
    }
    if (step === 2 && !canProceedStep2()) {
      setShowValidationStep2(true);
      setError(step2ValidationMessage());
      return;
    }
    setSaving(true);
    setError(null);
    setShowValidationStep0(false);
    setShowValidationStep1(false);
    setShowValidationStep2(false);
    try {
      const payload = mergeIntakeForSave(
        ((app.intake_payload as any) || {}) as Record<string, unknown>,
        { ...form, phone: firstNonEmptyPhone(phoneRows) },
        {
          jobs,
          refs,
          agree_info_accurate: agree1,
          agree_background_check: agree2,
          agree_dot_compliance: agree3,
          onboarding_step: nextStep,
          ...applicantIntakePhonesFromRows(phoneRows),
        },
      );
      const updated = await savePersonApplicationIntake({ appId: app.id, onboardingToken: token, intakePayload: payload });
      setApp(updated);
      applyTaxIdFromApplication(updated);
      setStep(nextStep);
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (e: unknown) {
      setError(userFacingErrorMessage(e, "Failed to save. Please try again."));
    } finally {
      setSaving(false);
    }
  }

  async function handleSubmit() {
    if (!app || (submitted && !documentResumeActive)) return;
    if (!agree1 || !agree2 || !agree3) { setError("Please check all agreement boxes before submitting."); return; }
    setSaving(true);
    setError(null);
    try {
      const payload = mergeIntakeForSave(
        ((app.intake_payload as any) || {}) as Record<string, unknown>,
        { ...form, phone: firstNonEmptyPhone(phoneRows) },
        {
          jobs,
          refs,
          agree_info_accurate: agree1,
          agree_background_check: agree2,
          agree_dot_compliance: agree3,
          ...applicantIntakePhonesFromRows(phoneRows),
        },
      );
      const updated = await submitPersonApplication({ appId: app.id, onboardingToken: token, intakePayload: payload });
      setApp(updated);
      applyTaxIdFromApplication(updated);
      setSubmitted(updated.status === "SUBMITTED" || updated.status === "APPROVED");
      setDocumentResumeActive(!!(updated as { document_resume_active?: boolean }).document_resume_active);
    } catch (e: unknown) {
      setError(userFacingErrorMessage(e, "Submit failed"));
    } finally {
      setSaving(false);
    }
  }

  function setF(key: string, val: string) { setForm(f => ({ ...f, [key]: val })); }

  // Licence issuing country/region and residential address country/region are independent.
  // The licence country controls only the licence province/state list; the address country only the address fields.
  const licenceCountry = licenceIssuingCountryOf(form.license_issuing_country, form.license_region);
  function setLicenceCountry(cc: string) {
    setForm(f => ({
      ...f,
      license_issuing_country: cc,
      license_region: regionCountry(f.license_region) === cc ? f.license_region : "",
    }));
  }
  function setLicenceRegion(region: string) {
    setForm(f => ({
      ...f,
      license_region: region,
      license_issuing_country: regionCountry(region) || f.license_issuing_country,
    }));
  }
  function setJob(i: number, key: keyof JobEntry, val: string) { setJobs(j => j.map((x, idx) => idx === i ? { ...x, [key]: val } : x)); }
  function setRef(i: number, key: keyof RefEntry, val: string) { setRefs(r => r.map((x, idx) => idx === i ? { ...x, [key]: val } : x)); }

  if (loading) return <div className="min-h-screen bg-gray-900 flex items-center justify-center text-gray-400">Loading…</div>;
  if (applicationClosed) {
    return (
      <div className="min-h-screen bg-gray-900 flex items-center justify-center p-6">
        <div className="text-center max-w-md">
          {closedMessage && /already been processed/i.test(closedMessage) && (
            <h2 className="text-3xl font-black text-green-400 uppercase tracking-widest mb-4">Application Submitted</h2>
          )}
          {submittedInfo ? (
            <div className="text-left rounded-xl border border-gray-600 bg-gray-800 p-6 shadow-lg">
              <h2 className="text-2xl font-black text-green-400 uppercase tracking-widest mb-2 text-center">Application Submitted</h2>
              <p className="text-gray-200 text-center mb-5">{submittedInfo.message}</p>
              <dl className="grid grid-cols-[auto,1fr] gap-x-4 gap-y-2 text-sm">
                {([
                  ["Applicant", submittedInfo.applicant_name],
                  ["Application number", submittedInfo.application_number != null ? `#${submittedInfo.application_number}` : null],
                  ["Company", submittedInfo.company_name],
                  ["Company email", submittedInfo.company_email],
                  ["Contact number", formatPhone(submittedInfo.company_phone)],
                ] as [string, string | null | undefined][]).filter(([, v]) => v).map(([k, v]) => (
                  <Fragment key={k}>
                    <dt className="text-gray-400">{k}</dt>
                    <dd className="text-gray-100 font-medium break-words">{v}</dd>
                  </Fragment>
                ))}
              </dl>
            </div>
          ) : (
            <p className="text-lg text-gray-200">{closedMessage || "This application is closed."}</p>
          )}
        </div>
      </div>
    );
  }

  // Which form: the role config says (full = the 4-step application). Without it, as before: DRIVER and OWNER_OPERATOR.
  const isDriver = rc ? rc.form === "full" : isOO || (app?.application_type || "DRIVER") === "DRIVER";
  const appTitle = isDriver ? "Driver Onboarding" : `${app?.application_type || "Application"} Application`;

  if (error && !app) return (
    <div className="min-h-screen bg-gray-900 flex items-center justify-center p-6">
      <div className="max-w-md w-full rounded-xl border border-gray-600 bg-gray-800 p-6">
        <h1 className="text-lg font-semibold text-white">Application</h1>
        <p className="mt-2 text-sm text-rose-400">{error}</p>
      </div>
    </div>
  );

  if (submitted && !documentResumeActive) return (
    <div className="min-h-screen bg-gray-900 flex items-center justify-center p-6">
      <div className="text-center max-w-md">
        <div className="text-7xl mb-6">{isDriver ? "🚛" : "✓"}</div>
        <h2 className="text-4xl font-black text-green-400 uppercase tracking-widest mb-4">Application Submitted!</h2>
        <p className="text-gray-400 text-sm leading-relaxed">Your application has been received. Our team will review it and be in touch within 2–3 business days.</p>
        <div className="mt-6 inline-block bg-green-500/10 border border-green-500/30 rounded-xl px-6 py-3 text-green-400 font-mono font-bold tracking-widest text-lg">
          ID: {app?.id}
        </div>
      </div>
    </div>
  );

  async function handleMinimalSave() {
    if (!app) return;
    if (!canProceedStep1()) {
      setShowValidationStep1(true);
      setError(step1ValidationMessage());
      return;
    }
    setSaving(true);
    setError(null);
    setShowValidationStep1(false);
    try {
      const payload = {
        first_name: form.first_name,
        last_name: form.last_name,
        email: form.email,
        address_street: form.address_street,
        address_city: form.address_city,
        address_region: form.address_region,
        address_postal: form.address_postal,
        zip_code: form.zip_code,
        address_country: form.address_country,
        notes: form.notes,
        ...applicantIntakePhonesFromRows(phoneRows),
      };
      const updated = await savePersonApplicationIntake({ appId: app.id, onboardingToken: token, intakePayload: payload });
      setApp(updated);
    } catch (e: unknown) {
      setError(userFacingErrorMessage(e, "Failed to save."));
    } finally {
      setSaving(false);
    }
  }

  async function handleMinimalSubmit() {
    if (!app) return;
    if (!canProceedStep1()) {
      setShowValidationStep1(true);
      setError(step1ValidationMessage());
      return;
    }
    setSaving(true);
    setError(null);
    setShowValidationStep1(false);
    try {
      const payload = {
        first_name: form.first_name,
        last_name: form.last_name,
        email: form.email,
        address_street: form.address_street,
        address_city: form.address_city,
        address_region: form.address_region,
        address_postal: form.address_postal,
        zip_code: form.zip_code,
        address_country: form.address_country,
        notes: form.notes,
        ...applicantIntakePhonesFromRows(phoneRows),
      };
      const updated = await submitPersonApplication({ appId: app.id, onboardingToken: token, intakePayload: payload });
      setApp(updated);
      applyTaxIdFromApplication(updated);
      setSubmitted(true);
    } catch (e: unknown) {
      setError(userFacingErrorMessage(e, "Submit failed"));
    } finally {
      setSaving(false);
    }
  }

  if (!isDriver) {
    return (
      <div className="min-h-screen bg-gray-900 bg-[linear-gradient(rgba(255,255,255,.02)_1px,transparent_1px),linear-gradient(90deg,rgba(255,255,255,.02)_1px,transparent_1px)] bg-[size:24px_24px] p-4 sm:p-8">
        <div className="mx-auto max-w-2xl">
          <div className="mb-8">
            <h1 className="text-3xl font-black uppercase tracking-widest text-white">
              <span className="text-orange-400">{app?.application_type || "Application"}</span> Application
            </h1>
            <p className="text-gray-500 text-sm mt-1">Complete your application details</p>
          </div>
          {error && <div className="mb-4 rounded-lg border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-sm text-rose-400">{error}</div>}
          <NeedsFixNotice intake={app?.intake_payload} />
          <div className="rounded-2xl border border-gray-700 bg-gray-800/60 p-6 space-y-6">
            <SectionTitle>Contact &amp; Address</SectionTitle>
            <div className="grid grid-cols-2 gap-4">
              <Field label="First Name">
                <input className={`${inp} ${showValidationStep1 && !(form.first_name || "").trim() ? inpErr : ""}`} value={form.first_name} onChange={e => setF("first_name", e.target.value)} placeholder="First Name" />
              </Field>
              <Field label="Last Name">
                <input className={`${inp} ${showValidationStep1 && !(form.last_name || "").trim() ? inpErr : ""}`} value={form.last_name} onChange={e => setF("last_name", e.target.value)} placeholder="Last Name" />
              </Field>
              <Field label="Email">
                <input className={`${inp} ${showValidationStep1 && !(form.email || "").trim() ? inpErr : ""}`} type="email" value={form.email} onChange={e => setF("email", e.target.value)} placeholder="you@email.com" />
              </Field>
              <div className="col-span-2">
                <PersonPhoneNumbersEditor
                  rows={phoneRows}
                  onChange={setPhoneRows}
                  label="Phone numbers"
                  showValidation={showValidationStep1}
                  inputClassName={inp}
                  selectClassName={sel}
                  addButtonClassName="text-sm font-medium text-orange-400 hover:underline"
                  removeButtonClassName="text-sm text-red-400 hover:underline"
                />
              </div>
              <div className="col-span-2">
                <Field label="Street Address">
                  <input className={`${inp} ${showValidationStep1 && !(form.address_street || "").trim() ? inpErr : ""}`} value={form.address_street} onChange={e => setF("address_street", e.target.value)} placeholder="Street Address" />
                </Field>
              </div>
              <Field label="City">
                <input className={`${inp} ${showValidationStep1 && !(form.address_city || "").trim() ? inpErr : ""}`} value={form.address_city} onChange={e => setF("address_city", e.target.value)} placeholder="City" />
              </Field>
              <Field label="Region / State">
                <input className={inp} value={form.address_region} onChange={e => setF("address_region", e.target.value)} placeholder="State or Province" />
              </Field>
              <Field label={(form.address_country || "").trim().toUpperCase() === "US" ? "ZIP Code" : (form.address_country || "").trim().toUpperCase() === "CA" ? "Postal Code" : "Postal / ZIP"}>
                {(form.address_country || "").trim().toUpperCase() === "US" ? (
                  <input className={inp} value={form.zip_code} onChange={e => setF("zip_code", e.target.value)} placeholder="ZIP Code" />
                ) : (
                  <input className={inp} value={form.address_postal} onChange={e => setF("address_postal", e.target.value)} placeholder="Postal Code" />
                )}
              </Field>
              <Field label="Country">
                <input className={`${inp} ${showValidationStep1 && !(form.address_country || "").trim() ? inpErr : ""}`} value={form.address_country} onChange={e => setF("address_country", e.target.value)} placeholder="e.g. US" />
              </Field>
              <div className="col-span-2">
                <Field label="Notes (optional)">
                  <textarea className={inp} rows={2} value={form.notes} onChange={e => setF("notes", e.target.value)} placeholder="Any additional notes" />
                </Field>
              </div>
            </div>
            <div className="flex gap-3 pt-4">
              <button onClick={handleMinimalSave} disabled={saving} className="rounded-xl border border-gray-600 px-4 py-3 text-sm font-medium text-gray-400 hover:bg-gray-800 disabled:opacity-50">
                {saving ? "Saving…" : "Save draft"}
              </button>
              <button onClick={handleMinimalSubmit} disabled={saving} className="rounded-xl bg-orange-500 px-6 py-3 text-sm font-bold uppercase tracking-widest text-black hover:bg-orange-400 disabled:opacity-50">
                {saving ? "Submitting…" : "Submit application"}
              </button>
            </div>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gray-900 bg-[linear-gradient(rgba(255,255,255,.02)_1px,transparent_1px),linear-gradient(90deg,rgba(255,255,255,.02)_1px,transparent_1px)] bg-[size:24px_24px] p-4 sm:p-8">
      <div className="mx-auto max-w-3xl">
        <div className="mb-8">
          <h1 className="text-3xl font-black uppercase tracking-widest text-white">{rc?.labels?.page_title ? <>{rc.labels.page_title.split(" ")[0]} <span className="text-orange-400">{rc.labels.page_title.split(" ").slice(1).join(" ")}</span></> : <>Driver <span className="text-orange-400">Onboarding</span></>}</h1>
          <p className="text-gray-500 text-sm mt-1">
            {resumeDocsOnly ? "Upload requested documents and resubmit" : "Complete all steps to submit your application"}
          </p>
        </div>

        {!resumeDocsOnly && <ProgressBar step={step} />}

        {resumeDocsOnly && (
          <div className="mb-4 rounded-lg border border-amber-500/40 bg-amber-500/10 px-4 py-3 text-sm text-amber-200">
            Your application is on file. Use this secure link to upload the documents we requested, then resubmit when finished.
          </div>
        )}

        {error && <div className="mb-4 rounded-lg border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-sm text-rose-400">{error}</div>}
          <NeedsFixNotice intake={app?.intake_payload} />

        {/* ── STEP 1: LICENSE UPLOAD ── */}
        {!resumeDocsOnly && step === 0 && (
          <div className="space-y-6">
            {rc?.no_licence_option && (
              <div className="rounded-2xl border border-gray-700 bg-gray-800/60 p-6 space-y-4">
                <div className="flex items-center gap-2">
                  <div className="w-1 h-5 shrink-0 bg-orange-500 rounded" />
                  <h2 className="text-xl font-black text-white uppercase tracking-wide">{roleLabel(rc, "step1_title", "Driver's licence or photo ID")}</h2>
                </div>
                <p className="text-sm text-gray-400">{roleLabel(rc, "step1_help", "")}</p>
                <label className="flex items-center gap-3 cursor-pointer text-sm text-gray-200">
                  <input type="checkbox" aria-label="I don't have a driver's licence" className="h-4 w-4 accent-orange-500"
                    checked={noLicence}
                    onChange={e => setF("no_drivers_licence", e.target.checked ? "yes" : "no")} />
                  I don&apos;t have a driver&apos;s licence
                </label>
              </div>
            )}
            {!noLicence && (<>
            <DLUploadStep
              title={rc?.no_licence_option ? roleLabel(rc, "step1_title", "") : undefined}
              hideHeading={!!rc?.no_licence_option}
              description={rc?.no_licence_option ? "Upload clear photos of both sides of your current, valid driver's licence. You can upload from this computer or use your phone." : undefined}
              frontPreviewUrl={previewUrl.CDL_FRONT}
              backPreviewUrl={previewUrl.CDL_BACK}
              frontState={dlState.CDL_FRONT}
              backState={dlState.CDL_BACK}
              frontMessage={dlMessage.CDL_FRONT}
              backMessage={dlMessage.CDL_BACK}
              onUploadSide={handleDlUploadSide}
              onConfirmSide={handleDlConfirmSide}
              onNormalizeError={(message) => setError(message)}
              onboardingToken={token || undefined}
              intake={intake}
              disabled={saving || !app}
              onRefreshApplication={refreshApplicationOnce}
              onClearSavedData={() => void resetSavedDraft()}
              saving={saving}
            />
            <div className="rounded-2xl border border-gray-700 bg-gray-800/60 p-6 space-y-6 mt-4">
              <SectionTitle>License Details</SectionTitle>
              <DlParserWarnings warnings={(intake as Record<string, unknown>).license_extract_warnings} />
              <div className="grid grid-cols-2 gap-4">

                {/* Licence issuing country — controls only the licence province/state list (not the address) */}
                <div className="col-span-2">
                  <Field label="Licence Issuing Country">
                    <select className={`${sel} ${dlReviewAccent(sources.license_issuing_country, edited.license_issuing_country, licenceCountry)}`} value={licenceCountry}
                      onChange={e => setLicenceCountry(e.target.value)}>
                      {rc && rc.licence_countries.length > 0 ? null : <option value="">Select Country</option>}
                      {(!rc || rc.licence_countries.length === 0 || rc.licence_countries.includes("US")) && <option value="US">🇺🇸 United States</option>}
                      {(!rc || rc.licence_countries.length === 0 || rc.licence_countries.includes("CA")) && <option value="CA">🇨🇦 Canada</option>}
                    </select>
                  </Field>
                </div>

                {/* License Number */}
                <Field label="License Number">
                  <input className={`${inp} ${dlReviewAccent(sources.license_number, edited.license_number, form.driver_license_number)} ${showValidationStep0 && !(form.driver_license_number || "").trim() ? inpErr : ""}`} value={form.driver_license_number}
                    onChange={e => setF("driver_license_number", e.target.value)}
                    placeholder={licenceCountry === "CA" ? "e.g. K35587-56016-90112" : "e.g. DL12345678"} />
                </Field>

                {/* Province/State Issued */}
                <Field label={licenceCountry === "CA" ? "Province Issued" : licenceCountry === "US" ? "State Issued" : "State / Province Issued"}>
                  <select className={`${sel} ${dlReviewAccent(sources.license_state, edited.license_state, form.license_region)} ${showValidationStep0 && !(form.license_region || "").trim() ? inpErr : ""}`} value={form.license_region}
                    onChange={e => setLicenceRegion(e.target.value)}>
                    <option value="">{licenceCountry === "CA" ? "Select Province" : licenceCountry === "US" ? "Select State" : "Select State / Province"}</option>
                    {licenceCountry === "CA" && Object.entries(CA_PROVINCES).map(([code, name]) => <option key={code} value={code}>{name}</option>)}
                    {licenceCountry === "US" && Object.entries(US_STATES).map(([code, name]) => <option key={code} value={code}>{name}</option>)}
                    {licenceCountry === "" && (
                      <>
                        <optgroup label="United States">
                          {Object.entries(US_STATES).map(([code, name]) => <option key={code} value={code}>{name}</option>)}
                        </optgroup>
                        <optgroup label="Canada">
                          {Object.entries(CA_PROVINCES).map(([code, name]) => <option key={code} value={code}>{name}</option>)}
                        </optgroup>
                      </>
                    )}
                  </select>
                </Field>

                {/* Expiry Date */}
                <Field label="Expiry Date">
                  <TypedDateInput className={`${inp} ${dlReviewAccent(sources.license_expiry, edited.license_expiry, form.license_expiry)} ${showValidationStep0 && !(form.license_expiry || "").trim() ? inpErr : ""}`} value={form.license_expiry}
                    onChange={value => setF("license_expiry", value)} />
                </Field>

                {/* Issue Date */}
                <Field label="Issue Date">
                  <TypedDateInput className={`${inp} ${dlReviewAccent(sources.license_issue_date, edited.license_issue_date, form.license_issue_date)}`} value={form.license_issue_date}
                    onChange={value => setF("license_issue_date", value)} />
                </Field>

                {/* Class — free text, prepopulated from extraction, applicant can correct */}
                <Field label={(licenceCountry === "CA" ? "Licence Class (e.g. A, AC)" : "CDL Class (e.g. A, B, C)") + (licenceClassRequired(rc) ? "" : " (optional)")}>
                  <input className={`${inp} ${dlReviewAccent(sources.license_class, edited.license_class, form.cdl_class)} ${showValidationStep0 && !(form.cdl_class || "").trim() ? inpErr : ""}`} value={form.cdl_class}
                    onChange={e => setF("cdl_class", e.target.value)}
                    placeholder={licenceCountry === "CA" ? "e.g. A, AC, G" : "e.g. A, B, C"} />
                </Field>

                {/* Endorsements */}
                <Field label={licenceCountry === "CA" ? "Endorsements / Conditions Code" : "Endorsements"}>
                  <input className={`${inp} ${dlReviewAccent(sources.endorsements, edited.endorsements, form.endorsements)}`} value={form.endorsements}
                    onChange={e => setF("endorsements", e.target.value)}
                    placeholder={licenceCountry === "CA" ? "e.g. Z (Air Brakes)" : "e.g. H, N, T, X"} />
                </Field>

                {/* Restrictions */}
                <Field label="Restrictions">
                  <input className={`${inp} ${dlReviewAccent(sources.restrictions, edited.restrictions, form.restrictions)}`} value={form.restrictions || ""}
                    onChange={e => setF("restrictions", e.target.value)}
                    placeholder="e.g. B, Corrective Lenses" />
                </Field>

                {/* Conditions — Canadian licences only */}
                {licenceCountry === "CA" && (
                  <Field label="Conditions (Canadian licences only)">
                    <input className={`${inp} ${dlReviewAccent(sources.conditions, edited.conditions, form.conditions)}`} value={form.conditions}
                      onChange={e => setF("conditions", e.target.value)}
                      placeholder="e.g. COND" />
                  </Field>
                )}

              </div>
            </div>

            </>)}

            {noLicence && (
              <div className="rounded-2xl border border-gray-700 bg-gray-800/60 p-6 space-y-6 mt-4">
                <SectionTitle>Photo ID</SectionTitle>
                <div className="grid grid-cols-2 gap-4">
                  <div className="col-span-2">
                    <Field label="Type of photo ID *">
                      <select className={`${sel} ${showValidationStep0 && !(form.photo_id_type || "").trim() ? inpErr : ""}`} aria-label="Type of photo ID" value={form.photo_id_type} onChange={e => setF("photo_id_type", e.target.value)}>
                        <option value="">Select</option>
                        {(rc?.photo_id_types ?? []).map(t => <option key={t.value} value={t.value}>{t.label}</option>)}
                      </select>
                    </Field>
                  </div>
                  <Field label="Issued by (province or country) *">
                    <input className={`${inp} ${showValidationStep0 && !(form.photo_id_issued_by || "").trim() ? inpErr : ""}`} aria-label="Issued by" value={form.photo_id_issued_by} onChange={e => setF("photo_id_issued_by", e.target.value)} placeholder="e.g. Ontario" />
                  </Field>
                  <Field label="ID number *">
                    <input className={`${inp} ${showValidationStep0 && !(form.photo_id_number || "").trim() ? inpErr : ""}`} aria-label="ID number" value={form.photo_id_number} onChange={e => setF("photo_id_number", e.target.value)} />
                  </Field>
                  <Field label="Expiry date *">
                    <TypedDateInput className={`${inp} ${showValidationStep0 && !(form.photo_id_expiry || "").trim() ? inpErr : ""}`} value={form.photo_id_expiry} onChange={value => setF("photo_id_expiry", value)} />
                  </Field>
                </div>
                {renderDocUpload("Front of photo ID *", "photo_id_front")}
                {renderDocUpload(photoIdIsPassport ? "Back of photo ID (not needed for a passport)" : "Back of photo ID *", "photo_id_back")}
              </div>
            )}

            <div className="rounded-2xl border border-gray-700 bg-gray-800/60 p-6 space-y-6 mt-4">
              <SectionTitle>{roleLabel(rc, "dl_details_heading", "Applicant Details From DL")}</SectionTitle>
              <div className="grid grid-cols-2 gap-4">
                <Field label="First Name">
                  <input className={`${inp} ${dlReviewAccent(sources.first_name, edited.first_name, form.first_name)}`} value={form.first_name} onChange={e => setF("first_name", e.target.value)} placeholder="First Name" />
                </Field>
                <Field label="Last Name">
                  <input className={`${inp} ${dlReviewAccent(sources.last_name, edited.last_name, form.last_name)}`} value={form.last_name} onChange={e => setF("last_name", e.target.value)} placeholder="Last Name" />
                </Field>
                <Field label="Date of Birth">
                  <TypedDateInput className={`${inp} ${dlReviewAccent(sources.date_of_birth, edited.date_of_birth, form.date_of_birth)}`} value={form.date_of_birth} onChange={value => setF("date_of_birth", value)} />
                </Field>
                <Field label="Sex">
                  <select className={`${sel} ${dlReviewAccent(sources.sex, edited.sex, form.sex)}`} value={form.sex} onChange={e => setF("sex", e.target.value)}>
                    <option value="">Select</option>
                    <option value="M">Male</option>
                    <option value="F">Female</option>
                    <option value="X">Other / Unspecified</option>
                  </select>
                </Field>
                <Field label="Height">
                  <input className={`${inp} ${dlReviewAccent(sources.height, edited.height, form.height)}`} value={form.height} onChange={e => setF("height", e.target.value)} placeholder="e.g. 180 cm or 5-11" />
                </Field>
                <Field label="Street Address">
                  <input className={`${inp} ${dlReviewAccentAny([
                    { source: sources.address_line, edited: edited.address_street, value: form.address_street },
                    { source: sources.address_street, edited: edited.address_street, value: form.address_street },
                  ])}`} value={form.address_street} onChange={e => setF("address_street", e.target.value)} placeholder="Street Address" />
                </Field>
                <Field label="City">
                  <input className={`${inp} ${dlReviewAccent(sources.address_city, edited.address_city, form.address_city)}`} value={form.address_city} onChange={e => setF("address_city", e.target.value)} placeholder="City" />
                </Field>
                <Field label="Address Country">
                  <select className={`${sel} ${dlReviewAccent(sources.address_country, edited.address_country, form.address_country)}`} value={form.address_country}
                    onChange={e => { setF("address_country", e.target.value); setF("address_region", ""); setF("zip_code", ""); setF("address_postal", ""); }}>
                    {!rc?.address_countries?.length || rc.address_countries.includes("US") ? <option value="US">🇺🇸 United States</option> : null}
                    {!rc?.address_countries?.length || rc.address_countries.includes("CA") ? <option value="CA">🇨🇦 Canada</option> : null}
                  </select>
                </Field>
                <Field label={form.address_country === "CA" ? "Province / Postal Code" : "State / ZIP Code"}>
                  <div className="grid grid-cols-2 gap-3">
                    <input className={`${inp} ${dlReviewAccent(sources.address_region, edited.address_region, form.address_region)}`} value={form.address_region} onChange={e => setF("address_region", e.target.value)} placeholder={form.address_country === "CA" ? "Province" : "State"} />
                    {form.address_country === "CA" ? (
                      <input className={`${inp} ${dlReviewAccent(sources.address_postal, edited.address_postal, form.address_postal)}`} value={form.address_postal} onChange={e => setF("address_postal", e.target.value)} placeholder="Postal Code" />
                    ) : (
                      <input className={`${inp} ${dlReviewAccent(sources.zip_code, edited.zip_code, form.zip_code)}`} value={form.zip_code} onChange={e => setF("zip_code", e.target.value)} placeholder="ZIP Code" />
                    )}
                  </div>
                </Field>
              </div>
            </div>

            {!canProceedStep0() && (
              <p className="text-amber-400 text-sm">
                {noLicence ? "Fill the photo ID details and upload it to continue." : "Upload both license sides and fill all license details above to continue."}
              </p>
            )}

            <div className="flex justify-end">
              <button
                type="button"
                onClick={() => void saveAndNext(1)}
                disabled={
                  saving ||
                  docUploading !== null ||
                  dlState.CDL_FRONT === "UPLOADING" ||
                  dlState.CDL_FRONT === "SCANNING" ||
                  dlState.CDL_BACK === "UPLOADING" ||
                  dlState.CDL_BACK === "SCANNING"
                }
                className="rounded-xl bg-orange-500 px-6 py-3 text-sm font-bold uppercase tracking-widest text-black hover:bg-orange-400 disabled:opacity-50"
              >
                {saving ? "Saving…" : "Continue"}
              </button>
            </div>
          </div>
        )}

        {/* ── STEP 2: PERSONAL INFO ── */}
        {!resumeDocsOnly && step === 1 && (
          <div className="space-y-8">
            <div>
              <h2 className="text-2xl font-black text-white uppercase tracking-wide">Personal <span className="text-orange-400">Information</span></h2>
              <p className="text-gray-400 text-sm mt-1">Complete all fields accurately</p>
            </div>
            <div className="rounded-lg border border-amber-500/40 bg-amber-500/10 px-4 py-3 text-sm text-amber-200">
              All required fields (name, email, phone, full address) must be filled before you can continue to the next step.
            </div>

            <div className="rounded-2xl border border-gray-700 bg-gray-800/60 p-6 space-y-6">
              <SectionTitle>Basic Information</SectionTitle>
              <div className="grid grid-cols-2 gap-4">
                <Field label="First Name">
                  <input className={`${inp} ${dlReviewAccent(sources.first_name, edited.first_name, form.first_name)} ${showValidationStep1 && !(form.first_name || "").trim() ? inpErr : ""}`} value={form.first_name} onChange={e => setF("first_name", e.target.value)} placeholder="First Name" />
                </Field>
                <Field label="Middle Name">
                  <input className={inp} value={form.middle_name} onChange={e => setF("middle_name", e.target.value)} placeholder="Middle (optional)" />
                </Field>
                <Field label="Last Name">
                  <input className={`${inp} ${dlReviewAccent(sources.last_name, edited.last_name, form.last_name)} ${showValidationStep1 && !(form.last_name || "").trim() ? inpErr : ""}`} value={form.last_name} onChange={e => setF("last_name", e.target.value)} placeholder="Last Name" />
                </Field>
                <Field label="Date of Birth">
                  <input className={`${inp} ${dlReviewAccent(sources.date_of_birth, edited.date_of_birth, form.date_of_birth)}`} type="date" value={form.date_of_birth} onChange={e => setF("date_of_birth", e.target.value)} />
                </Field>
                <Field label={rc?.labels?.tax_id_label ? rc.labels.tax_id_label : taxIdOnFile ? "SSN" : "SSN (required)"}>
                  <input
                    className={`${inp} ${showValidationStep1 && !taxIdSatisfied() ? inpErr : ""}`}
                    value={form.ssn}
                    onChange={e => setF("ssn", e.target.value)}
                    placeholder={roleLabel(rc, "tax_id_placeholder", "XXX-XX-XXXX")}
                  />
                  {taxIdOnFile && taxIdOnFileLast4 && !(form.ssn || "").trim() ? (
                    <p className="mt-1 text-xs text-gray-400">On file: •••-••-{taxIdOnFileLast4.replace(/\D/g, "").slice(-4)}</p>
                  ) : null}
                </Field>
                <Field label="Nationality">
                  <input className={inp} value={form.nationality} onChange={e => setF("nationality", e.target.value)} placeholder="e.g. US Citizen" />
                </Field>

                {/* Sex / Gender */}
                <Field label="Sex / Gender">
                  <select className={`${sel} ${dlReviewAccent(sources.sex, edited.sex, form.sex)}`} value={form.sex} onChange={e => setF("sex", e.target.value)}>
                    <option value="">Select</option>
                    <option value="M">Male</option>
                    <option value="F">Female</option>
                    <option value="X">Non-binary / X</option>
                  </select>
                </Field>

                {/* Height */}
                <Field label={form.address_country === "CA" ? "Height (cm)" : "Height (ft/in)"}>
                  <input className={`${inp} ${dlReviewAccent(sources.height, edited.height, form.height)}`} value={form.height}
                    onChange={e => setF("height", e.target.value)}
                    placeholder={form.address_country === "CA" ? "e.g. 160 cm" : "e.g. 5'11\""} />
                </Field>
              </div>

              <SectionTitle>Contact Information</SectionTitle>
              <div className="grid grid-cols-2 gap-4">
                <Field label="Email">
                  <input className={`${inp} ${showValidationStep1 && !(form.email || "").trim() ? inpErr : ""}`} type="email" value={form.email} onChange={e => setF("email", e.target.value)} placeholder="you@email.com" />
                </Field>
                <div className="col-span-2">
                  <PersonPhoneNumbersEditor
                    rows={phoneRows}
                    onChange={setPhoneRows}
                    label="Phone numbers"
                    showValidation={showValidationStep1}
                    inputClassName={inp}
                    selectClassName={sel}
                    addButtonClassName="text-sm font-medium text-orange-400 hover:underline"
                    removeButtonClassName="text-sm text-red-400 hover:underline"
                  />
                </div>
                <div className="col-span-2">
                  <Field label="Street Address">
                    <input className={`${inp} ${showValidationStep1 && !(form.address_street || "").trim() ? inpErr : ""}`} value={form.address_street} onChange={e => setF("address_street", e.target.value)} placeholder="Street Address" />
                  </Field>
                </div>
                <Field label="Country">
                  <select className={`${sel} ${showValidationStep1 && !(form.address_country || "").trim() ? inpErr : ""}`} value={form.address_country} onChange={e => { setF("address_country", e.target.value); setF("address_region", ""); setF("zip_code", ""); setF("address_postal", ""); }}>
                    {!rc?.address_countries?.length || rc.address_countries.includes("US") ? <option value="US">🇺🇸 United States</option> : null}
                    {!rc?.address_countries?.length || rc.address_countries.includes("CA") ? <option value="CA">🇨🇦 Canada</option> : null}
                  </select>
                </Field>
                <Field label="City">
                  <input className={`${inp} ${showValidationStep1 && !(form.address_city || "").trim() ? inpErr : ""}`} value={form.address_city} onChange={e => setF("address_city", e.target.value)} placeholder="City" />
                </Field>
                <Field label={form.address_country === "CA" ? "Province" : "State"}>
                  <select className={`${sel} ${showValidationStep1 && !(form.address_region || "").trim() && (form.address_country === "CA" ? !(form.address_postal || "").trim() : !(form.zip_code || "").trim()) ? inpErr : ""}`} value={form.address_region} onChange={e => setF("address_region", e.target.value)}>
                    <option value="">{form.address_country === "CA" ? "Select Province" : "Select State"}</option>
                    {form.address_country === "CA"
                      ? Object.entries(CA_PROVINCES).map(([code, name]) => <option key={code} value={code}>{name}</option>)
                      : Object.entries(US_STATES).map(([code, name]) => <option key={code} value={code}>{name}</option>)
                    }
                  </select>
                </Field>
                <Field label={form.address_country === "CA" ? "Postal Code" : "ZIP Code"}>
                  {form.address_country === "CA" ? (
                    <input className={`${inp} ${showValidationStep1 && !(form.address_region || "").trim() && !(form.address_postal || "").trim() ? inpErr : ""}`} value={form.address_postal} onChange={e => setF("address_postal", e.target.value)} placeholder="A1A 1A1" />
                  ) : (
                    <input className={`${inp} ${showValidationStep1 && !(form.address_region || "").trim() && !(form.zip_code || "").trim() ? inpErr : ""}`} value={form.zip_code} onChange={e => setF("zip_code", e.target.value)} placeholder="00000" />
                  )}
                </Field>
              </div>

              {!isHidden(rc, "section.driving_experience") && (<>
              <SectionTitle>Driving Experience</SectionTitle>
              <div className="grid grid-cols-2 gap-4">
                <Field label="DOT Medical Card Expiry">
                  <input className={inp} type="date" value={form.dot_medical_card_expiry} onChange={e => setF("dot_medical_card_expiry", e.target.value)} />
                </Field>
                <Field label="Years of CDL Experience">
                  <select className={sel} value={form.years_experience} onChange={e => setF("years_experience", e.target.value)}>
                    <option value="">Select</option>
                    <option>Less than 1 year</option>
                    <option>1–2 years</option>
                    <option>2–5 years</option>
                    <option>5–10 years</option>
                    <option>10+ years</option>
                  </select>
                </Field>
                <Field label="Total Miles Driven (approx)">
                  <input className={inp} value={form.total_miles} onChange={e => setF("total_miles", e.target.value)} placeholder="e.g. 500,000" />
                </Field>
                <Field label="Equipment Types">
                  <input className={inp} value={form.equipment_types} onChange={e => setF("equipment_types", e.target.value)} placeholder="e.g. Dry Van, Flatbed" />
                </Field>
                <Field label="Accidents in Last 3 Years?">
                  <select className={sel} value={form.accidents_last_3_years} onChange={e => setF("accidents_last_3_years", e.target.value)}>
                    <option value="">Select</option>
                    <option value="no">No</option>
                    <option value="yes">Yes</option>
                  </select>
                </Field>
                <Field label="Moving Violations in Last 3 Years?">
                  <select className={sel} value={form.violations_last_3_years} onChange={e => setF("violations_last_3_years", e.target.value)}>
                    <option value="">Select</option>
                    <option value="no">No</option>
                    <option value="yes">Yes</option>
                  </select>
                </Field>
              </div>
              </>)}

              {isOO && !isHidden(rc, "section.company_information") && (
                <>
                  <SectionTitle>Company Information</SectionTitle>
                  <div className="grid grid-cols-2 gap-4">
                    <Field label="Company legal name *">
                      <input className={inp} aria-label="Company legal name" value={form.corporation_legal_name} onChange={e => setF("corporation_legal_name", e.target.value)} />
                    </Field>
                    <Field label="Business number (BN)">
                      <input className={inp} aria-label="Business number" value={form.business_number} onChange={e => setF("business_number", e.target.value)} />
                    </Field>
                    <Field label="HST number (if registered)">
                      <input className={inp} aria-label="HST number" value={form.hst_number} onChange={e => setF("hst_number", e.target.value)} />
                    </Field>
                  </div>

                  <SectionTitle>Your Truck</SectionTitle>
                  <p className="text-xs text-gray-400 -mt-2">Your truck number and plate are not needed now: we assign the unit number and register the truck later.</p>
                  {renderRegistrationRead("truck")}
                  <div className="grid grid-cols-3 gap-4">
                    <Field label="Year *"><input className={inp} aria-label="Truck year" inputMode="numeric" maxLength={4} value={form.equipment_truck_year} onChange={e => setF("equipment_truck_year", e.target.value)} placeholder="2021" /></Field>
                    <Field label="Make *"><input className={inp} aria-label="Truck make" value={form.equipment_truck_make} onChange={e => setF("equipment_truck_make", e.target.value)} placeholder="Freightliner" /></Field>
                    <Field label="Model *"><input className={inp} aria-label="Truck model" value={form.equipment_truck_model} onChange={e => setF("equipment_truck_model", e.target.value)} placeholder="Cascadia" /></Field>
                    <Field label="Current mileage *"><input className={inp} aria-label="Truck current mileage" inputMode="numeric" value={form.equipment_truck_odometer} onChange={e => setF("equipment_truck_odometer", e.target.value.replace(/[^0-9.]/g, ""))} placeholder="412000" /></Field>
                    <Field label="Unit *">
                      <select className={sel} aria-label="Mileage unit" value={form.equipment_truck_odometer_unit} onChange={e => setF("equipment_truck_odometer_unit", e.target.value)}>
                        <option value="">Select</option>
                        <option value="km">Kilometres (KM)</option>
                        <option value="mi">Miles</option>
                      </select>
                    </Field>
                  </div>
                  {renderDocUpload("Truck annual safety inspection (optional)", "truck_annual_safety_inspection")}
                  {renderDocUpload("Truck emissions certificate (optional)", "truck_emissions_certificate")}

                  <SectionTitle>Trailer</SectionTitle>
                  <Field label="Are you supplying a trailer? *">
                    <select className={sel} aria-label="Supplying a trailer" value={form.equipment_supplies_trailer} onChange={e => setF("equipment_supplies_trailer", e.target.value)}>
                      <option value="">Select</option>
                      <option value="no">No, truck only</option>
                      <option value="yes">Yes, truck and trailer</option>
                    </select>
                  </Field>
                  {form.equipment_supplies_trailer === "yes" && (
                    <>
                      {renderRegistrationRead("trailer")}
                      <div className="grid grid-cols-3 gap-4">
                        <Field label="Year *"><input className={inp} aria-label="Trailer year" inputMode="numeric" maxLength={4} value={form.equipment_trailer_year} onChange={e => setF("equipment_trailer_year", e.target.value)} placeholder="2019" /></Field>
                        <Field label="Make *"><input className={inp} aria-label="Trailer make" value={form.equipment_trailer_make} onChange={e => setF("equipment_trailer_make", e.target.value)} placeholder="Great Dane" /></Field>
                        <Field label="Model *"><input className={inp} aria-label="Trailer model" value={form.equipment_trailer_model} onChange={e => setF("equipment_trailer_model", e.target.value)} placeholder="Champion" /></Field>
                      </div>
                      {renderDocUpload("Trailer annual safety inspection (optional)", "trailer_annual_safety_inspection")}
                    </>
                  )}
                </>
              )}

              {isDriver && !isOO && !isHidden(rc, "section.pay_type") && (
                <>
                  <SectionTitle>How you want to be paid</SectionTitle>
                  <Field label="Driver type">
                    <select className={sel} aria-label="Driver type" value={form.driver_pay_type} onChange={e => setF("driver_pay_type", e.target.value)}>
                      <option value="">Select</option>
                      <option value="payroll">Company driver</option>
                      <option value="inc">Driver Inc.</option>
                      {form.driver_pay_type === "oo" ? <option value="oo">Owner-operator incorporated</option> : null}
                    </select>
                  </Field>
                  {form.driver_pay_type === "inc" && (
                    <div className="grid grid-cols-2 gap-4">
                      <Field label="Corporation legal name">
                        <input className={inp} aria-label="Corporation legal name" value={form.corporation_legal_name} onChange={e => setF("corporation_legal_name", e.target.value)} />
                      </Field>
                      <Field label="Business number (BN)">
                        <input className={inp} aria-label="Business number" value={form.business_number} onChange={e => setF("business_number", e.target.value)} />
                      </Field>
                      <Field label="HST number (if registered)">
                        <input className={inp} aria-label="HST number" value={form.hst_number} onChange={e => setF("hst_number", e.target.value)} />
                      </Field>
                    </div>
                  )}
                </>
              )}

              {(rc?.extra_sections ?? []).map(sec => (
                <Fragment key={sec.key}>
                  <SectionTitle>{sec.title}</SectionTitle>
                  <div className="grid grid-cols-2 gap-4">
                    {sec.fields.map(fd => (
                      <Field key={fd.key} label={fd.label}>
                        {fd.type === "select" ? (
                          <select className={sel} aria-label={fd.label} value={form[fd.key as keyof typeof form] ?? ""} onChange={e => setF(fd.key, e.target.value)}>
                            <option value="">Select</option>
                            {(fd.options ?? []).map(o => <option key={o} value={o}>{o}</option>)}
                          </select>
                        ) : (
                          <input className={inp} aria-label={fd.label} value={form[fd.key as keyof typeof form] ?? ""} onChange={e => setF(fd.key, e.target.value)} placeholder={fd.placeholder ?? ""} />
                        )}
                      </Field>
                    ))}
                  </div>
                </Fragment>
              ))}

              <SectionTitle>Emergency Contact</SectionTitle>
              <div className="grid grid-cols-2 gap-4">
                <Field label="Contact Name">
                  <input className={inp} value={form.emergency_contact_name} onChange={e => setF("emergency_contact_name", e.target.value)} placeholder="Full Name" />
                </Field>
                <Field label="Relationship">
                  <input className={inp} value={form.emergency_contact_relationship} onChange={e => setF("emergency_contact_relationship", e.target.value)} placeholder="e.g. Spouse" />
                </Field>
                <Field label="Phone">
                  <input className={inp} value={form.emergency_contact_phone} onChange={e => setF("emergency_contact_phone", e.target.value)} placeholder="(555) 000-0000" />
                </Field>
              </div>
            </div>

            <div className="flex gap-3">
              <button onClick={() => { setStep(0); setShowValidationStep1(false); }} className="rounded-xl border border-gray-600 px-4 py-3 text-sm text-gray-400 hover:bg-gray-800">← Back</button>
              <button onClick={() => saveAndNext(2)} disabled={saving}
                className="rounded-xl bg-orange-500 px-6 py-3 text-sm font-bold uppercase tracking-widest text-black hover:bg-orange-400 disabled:opacity-50">
                {saving ? "Saving…" : "Next: Work History →"}
              </button>
            </div>
          </div>
        )}

        {/* ── STEP 3: WORK HISTORY & REFERENCES ── */}
        {!resumeDocsOnly && step === 2 && (
          <div className="space-y-8">
            <div>
              <h2 className="text-2xl font-black text-white uppercase tracking-wide">Work History & <span className="text-orange-400">References</span></h2>
              <p className="text-gray-400 text-sm mt-1">List your last 3 employers and 2 professional references</p>
            </div>
            <div className="rounded-lg border border-amber-500/40 bg-amber-500/10 px-4 py-3 text-sm text-amber-200">
              Add at least one employer (with company, position, start date) and two professional references (with name and contact) before continuing.
            </div>

            <div className="space-y-4">
              <SectionTitle>Employment History</SectionTitle>
              {jobs.map((job, i) => {
                const hasValidJob = jobs.some(j => (j.company_name || "").trim() && (j.position_title || "").trim() && (j.start_date || "").trim());
                const showJobErr = showValidationStep2 && !hasValidJob && (i === 0 || (job.company_name || "").trim() || (job.position_title || "").trim() || (job.start_date || "").trim());
                const err = (key: keyof JobEntry) => showJobErr && !(job[key] || "").trim() ? inpErr : "";
                return (
                <div key={i} className={`rounded-2xl border p-5 relative transition-colors ${showJobErr ? "border-rose-500/60 bg-rose-500/5" : "border-gray-700 bg-gray-800/60"}`}>
                  <div className="flex items-center justify-between mb-4">
                    <span className="text-xs font-bold uppercase tracking-widest text-orange-400">Employer {i + 1}</span>
                    {jobs.length > 1 && <button onClick={() => setJobs(j => j.filter((_, idx) => idx !== i))} className="text-xs text-rose-400 hover:text-rose-300 border border-rose-500/30 rounded px-2 py-1">Remove</button>}
                  </div>
                  <div className="grid grid-cols-2 gap-3">
                    <Field label="Company Name"><input className={`${inp} ${err("company_name")}`} value={job.company_name} onChange={e => setJob(i, "company_name", e.target.value)} placeholder="Company Name" /></Field>
                    <Field label="Position / Title"><input className={`${inp} ${err("position_title")}`} value={job.position_title} onChange={e => setJob(i, "position_title", e.target.value)} placeholder={roleLabel(rc, "job_position_placeholder", "e.g. OTR Driver")} /></Field>
                    <Field label="Start Date"><input className={`${inp} ${err("start_date")}`} type="date" value={job.start_date} onChange={e => setJob(i, "start_date", e.target.value)} /></Field>
                    <Field label="End Date"><input className={inp} type="date" value={job.end_date} onChange={e => setJob(i, "end_date", e.target.value)} /></Field>
                    <Field label="Reason for Leaving"><input className={inp} value={job.reason_for_leaving} onChange={e => setJob(i, "reason_for_leaving", e.target.value)} placeholder="e.g. Better opportunity" /></Field>
                    <Field label="Supervisor Name"><input className={inp} value={job.supervisor_name} onChange={e => setJob(i, "supervisor_name", e.target.value)} placeholder="Supervisor" /></Field>
                    <Field label="Supervisor Phone"><input className={inp} value={job.supervisor_phone} onChange={e => setJob(i, "supervisor_phone", e.target.value)} placeholder="(555) 000-0000" /></Field>
                    {!isHidden(rc, "job.equipment_operated") && <Field label="Equipment Operated"><input className={inp} value={job.equipment_operated} onChange={e => setJob(i, "equipment_operated", e.target.value)} placeholder="e.g. Dry Van 53ft" /></Field>}
                    <Field label={roleLabel(rc, "job_location_label", "City, State")}><input className={inp} value={job.city_state} onChange={e => setJob(i, "city_state", e.target.value)} placeholder={roleLabel(rc, "job_location_placeholder", "City, State")} /></Field>
                    {!isHidden(rc, "job.subject_to_fmcsa") && <Field label="Subject to FMCSA?">
                      <select className={sel} value={job.subject_to_fmcsa} onChange={e => setJob(i, "subject_to_fmcsa", e.target.value)}>
                        <option value="">Select</option>
                        <option value="yes">Yes</option>
                        <option value="no">No</option>
                      </select>
                    </Field>}
                  </div>
                </div>
              );
              })}
              {jobs.length < 5 && (
                <button onClick={() => setJobs(j => [...j, { ...EMPTY_JOB }])}
                  className="w-full rounded-xl border-2 border-dashed border-gray-600 py-3 text-sm text-gray-400 hover:border-orange-500 hover:text-orange-400 transition-all">
                  + Add Another Employer
                </button>
              )}
            </div>

            <div className="space-y-4">
              <SectionTitle>Professional References</SectionTitle>
              {refs.map((ref, i) => {
                const refInvalid = !(ref.full_name || "").trim() || (!(ref.phone || "").trim() && !(ref.email || "").trim());
                const showRefErr = showValidationStep2 && refInvalid;
                const refNameErr = showRefErr && !(ref.full_name || "").trim() ? inpErr : "";
                const refContactErr = showRefErr && !(ref.phone || "").trim() && !(ref.email || "").trim() ? inpErr : "";
                return (
                <div key={i} className={`rounded-2xl border p-5 transition-colors ${showRefErr ? "border-rose-500/60 bg-rose-500/5" : "border-gray-700 bg-gray-800/60"}`}>
                  <span className="text-xs font-bold uppercase tracking-widest text-orange-400 block mb-4">Reference {i + 1}</span>
                  <div className="grid grid-cols-2 gap-3">
                    <Field label="Full Name"><input className={`${inp} ${refNameErr}`} value={ref.full_name} onChange={e => setRef(i, "full_name", e.target.value)} placeholder="Full Name" /></Field>
                    <Field label="Relationship"><input className={inp} value={ref.relationship} onChange={e => setRef(i, "relationship", e.target.value)} placeholder="e.g. Former Supervisor" /></Field>
                    <Field label="Company"><input className={inp} value={ref.company} onChange={e => setRef(i, "company", e.target.value)} placeholder="Company Name" /></Field>
                    <Field label="Phone"><input className={`${inp} ${refContactErr}`} value={ref.phone} onChange={e => setRef(i, "phone", e.target.value)} placeholder="(555) 000-0000" /></Field>
                    <Field label="Email"><input className={`${inp} ${refContactErr}`} type="email" value={ref.email} onChange={e => setRef(i, "email", e.target.value)} placeholder="email@company.com" /></Field>
                    <Field label="How long known?"><input className={inp} value={ref.known_duration} onChange={e => setRef(i, "known_duration", e.target.value)} placeholder="e.g. 5 years" /></Field>
                  </div>
                </div>
              );
              })}
            </div>

            <div className="flex gap-3">
              <button onClick={() => { setStep(1); setShowValidationStep2(false); }} className="rounded-xl border border-gray-600 px-4 py-3 text-sm text-gray-400 hover:bg-gray-800">← Back</button>
              <button onClick={() => saveAndNext(3)} disabled={saving}
                className="rounded-xl bg-orange-500 px-6 py-3 text-sm font-bold uppercase tracking-widest text-black hover:bg-orange-400 disabled:opacity-50">
                {saving ? "Saving…" : "Next: Documents →"}
              </button>
            </div>
          </div>
        )}

        {/* ── STEP 4: DOCUMENTS & SUBMIT ── */}
        {(resumeDocsOnly || step === 3) && (
          <div className="space-y-8">
            <div>
              <h2 className="text-2xl font-black text-white uppercase tracking-wide">Required <span className="text-orange-400">Documents</span></h2>
              <p className="text-gray-400 text-sm mt-1">Upload required documents. Optional ones can be added later.</p>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              {(rc ? documentSlots(rc) : [
                { key: "dot_medical", label: "DOT Medical Certificate", desc: "Current DOT physical exam card", required: true, icon: "🏥" },
                { key: "mvr", label: "MVR (Motor Vehicle Record)", desc: "From your state DMV, within 30 days", required: true, icon: "🚛" },
                { key: "drug_test", label: "Drug & Alcohol Test", desc: "Pre-employment test results", required: true, icon: "🧪" },
                { key: "psp_report", label: "PSP Report", desc: "Pre-Employment Screening from FMCSA", required: true, icon: "🔍" },
                { key: "ss_card", label: "Social Security Card", desc: "For I-9 verification", required: false, icon: "🪪" },
                { key: "employment_verification", label: "Employment Verification", desc: "W-2s or verification letters", required: false, icon: "📋" },
                { key: "certificates", label: "Certificates & Training", desc: "HAZMAT, tanker, safety certs", required: false, icon: "🏆" },
                { key: "void_cheque", label: "Void Cheque / Direct Deposit", desc: "For payroll setup", required: false, icon: "📜" },
              ]).map(doc => (
                <div key={doc.key} className={`rounded-xl border p-4 relative transition-all ${docUploaded[doc.key] ? "border-green-500/40 bg-green-500/5" : "border-gray-700 bg-gray-800/60 hover:border-gray-500"}`}>
                  {doc.required && !docUploaded[doc.key] && <span className="absolute top-3 right-3 text-xs font-bold text-rose-400 bg-rose-500/10 border border-rose-500/20 px-2 py-0.5 rounded">REQUIRED</span>}
                  {!doc.required && <span className="absolute top-3 right-3 text-xs font-bold text-gray-500 bg-gray-700/50 border border-gray-600 px-2 py-0.5 rounded">OPTIONAL</span>}
                  <div className="text-3xl mb-2">{doc.icon}</div>
                  <div className="font-semibold text-white text-sm mb-1">{doc.label}</div>
                  <div className="text-xs text-gray-400 mb-3">{doc.desc}</div>
                  <label className={`flex items-center gap-2 rounded-lg border px-3 py-2 text-xs font-medium cursor-pointer transition-all ${docUploaded[doc.key] ? "border-green-500/40 text-green-400" : "border-gray-600 text-gray-400 hover:border-orange-500 hover:text-orange-400"} ${docUploading === doc.key ? "opacity-70 pointer-events-none" : ""}`}>
                    <input type="file" accept=".pdf,application/pdf,.jpg,.jpeg,.png,.heic,.heif,.webp,image/jpeg,image/png,image/heic,image/heif,image/webp" className="sr-only"
                      onChange={async (e) => {
                        const f = e.target.files?.[0];
                        if (!f || !app) return;
                        setDocUploading(doc.key);
                        setError(null);
                        try {
                          const updated = await uploadPersonApplicationDocument({ appId: app.id, onboardingToken: token, docType: doc.key, file: f });
                          setApp(updated);
                          setDocUploaded(d => ({ ...d, [doc.key]: f.name }));
                        } catch (err: any) {
                          setError(err?.message || "Upload failed");
                        } finally {
                          setDocUploading(null);
                        }
                      }} />
                    {docUploading === doc.key ? "Uploading…" : docUploaded[doc.key] ? `✓ ${docUploaded[doc.key].substring(0, 24)}` : "📎 Choose File"}
                  </label>
                </div>
              ))}
            </div>

            <div className="rounded-2xl border border-gray-700 bg-gray-800/60 p-5 space-y-4">
              <SectionTitle>Agreements & Certification</SectionTitle>
              {[
                { val: agree1, set: setAgree1, text: "I certify that all information provided is true and complete. Any falsification may result in rejection or termination." },
                { val: agree2, set: setAgree2, text: "I authorize the company to contact previous employers, references, and conduct background checks including MVR and PSP reports." },
                { val: agree3, set: setAgree3, text: "I agree to comply with all DOT regulations, company policies, and safety requirements as a condition of employment." },
              ].map((a, i) => (
                <label key={i} className="flex items-start gap-3 cursor-pointer group">
                  <div className={`mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded border-2 transition-all ${a.val ? "border-orange-500 bg-orange-500" : "border-gray-500 group-hover:border-gray-400"}`}>
                    {a.val && <svg className="h-3 w-3 text-black" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={3}><path strokeLinecap="round" strokeLinejoin="round" d="M5 13l4 4L19 7" /></svg>}
                  </div>
                  <input type="checkbox" className="sr-only" checked={a.val} onChange={e => a.set(e.target.checked)} />
                  <span className="text-sm text-gray-300 leading-relaxed">{a.text}</span>
                </label>
              ))}
            </div>

            <div className="flex gap-3">
              {!resumeDocsOnly && (
                <button type="button" onClick={() => setStep(2)} className="rounded-xl border border-gray-600 px-4 py-3 text-sm text-gray-400 hover:bg-gray-800">← Back</button>
              )}
              <button onClick={handleSubmit} disabled={saving || !agree1 || !agree2 || !agree3}
                className="rounded-xl bg-green-500 px-8 py-3 text-sm font-bold uppercase tracking-widest text-black hover:bg-green-400 disabled:opacity-40 disabled:cursor-not-allowed transition-all shadow-lg shadow-green-500/20">
                {saving ? "Submitting…" : resumeDocsOnly ? "Resubmit documents ✓" : "Submit Application ✓"}
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
