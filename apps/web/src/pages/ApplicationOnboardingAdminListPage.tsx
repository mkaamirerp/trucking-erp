import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import {
  listPersonApplicationsForAdmin,
  createOnboardingInviteLink,
  PersonApplicationListItem,
  inviteCheck,
  resendInviteLink,
  rejectApplicationAgain,
  parseInviteCreateConflict,
  type InviteCheckResponse,
  type OnboardingInviteLinkResponse,
} from "../api";
import { OPS } from "../routes";
import { formatPhone } from "../lib/formatPhone";

/** Matches API person_applications.current_workflow_lane. COMPLETE rows are the history (finished, hired). */
type QueueTab = "ALL" | "SUBMITTED" | "PROCESSING" | "HR_PAYROLL" | "REJECTED" | "HISTORY";
type QueueBucket = Exclude<QueueTab, "ALL">;
type SortMode = "created_desc" | "submitted_desc" | "name_asc";

const QUEUE_TAB_ORDER: QueueTab[] = ["ALL", "SUBMITTED", "PROCESSING", "HR_PAYROLL", "REJECTED", "HISTORY"];

const QUEUE_TAB_LABEL: Record<QueueTab, string> = {
  ALL: "All",
  SUBMITTED: "Submitted",
  PROCESSING: "Processing",
  HR_PAYROLL: "HR / Payroll",
  REJECTED: "Rejected",
  HISTORY: "History",
};

function queueBucketFromLane(item: PersonApplicationListItem): QueueBucket {
  const lane = (item.current_workflow_lane || "processing").toLowerCase();
  switch (lane) {
    case "submitted":
      return "SUBMITTED";
    case "hr_payroll":
      return "HR_PAYROLL";
    case "rejected":
      return "REJECTED";
    case "complete":
      return "HISTORY";
    case "processing":
    default:
      return "PROCESSING";
  }
}

// Application type = which application workflow the invite starts (not an occupational role). Exactly the types that
// have an entry in APPLICATION_ROLE_FIELDS (app/constants/application_role_fields.py); the server refuses any other.
const APPLICATION_TYPES = [
  "DRIVER",
  "OWNER_OPERATOR",
  "DISPATCHER",
  "HR",
  "MECHANIC",
  "PAYROLL",
  "SAFETY",
  "OFFICE_ADMIN",
  "OTHER",
] as const;
const APPLICATION_TYPE_LABELS: Record<(typeof APPLICATION_TYPES)[number], string> = {
  DRIVER: "DRIVER (Company Driver or Driver Inc.)",
  OWNER_OPERATOR: "OWNER-OPERATOR (own truck, own company)",
  DISPATCHER: "DISPATCHER (Canada: Ontario)",
  HR: "HR (Canada: Ontario)",
  MECHANIC: "MECHANIC (Canada: Ontario)",
  PAYROLL: "PAYROLL (Canada: Ontario)",
  SAFETY: "SAFETY (Canada: Ontario)",
  OFFICE_ADMIN: "OFFICE ADMIN (Canada: Ontario)",
  OTHER: "OTHER (Canada: Ontario)",
};

function formatIsoDay(value?: string | null) {
  if (!value) return "—";
  return value.slice(0, 10);
}

function formatRelative(value?: string | null) {
  if (!value) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  const diffMs = Date.now() - date.getTime();
  const diffDays = Math.floor(diffMs / 86400000);
  if (diffDays <= 0) {
    const diffHours = Math.max(1, Math.floor(diffMs / 3600000));
    return `${diffHours} hour${diffHours === 1 ? "" : "s"} ago`;
  }
  return `${diffDays} day${diffDays === 1 ? "" : "s"} ago`;
}

function displayName(item: PersonApplicationListItem) {
  const name = [item.first_name, item.last_name].filter(Boolean).join(" ").trim();
  return name || `Application #${item.id}`;
}

function secondaryLine(item: PersonApplicationListItem) {
  return item.email || formatPhone(item.phone) || "Invite not yet claimed";
}

function initials(item: PersonApplicationListItem) {
  const parts = [item.first_name, item.last_name].filter(Boolean).map((part) => String(part).trim()).filter(Boolean);
  if (parts.length === 0) return "?";
  return parts.slice(0, 2).map((part) => part[0]?.toUpperCase() || "").join("");
}

function formatInviteAppStatus(status: string) {
  const s = (status || "").toUpperCase();
  if (s === "DRAFT") return "Draft";
  if (s === "SUBMITTED") return "Submitted";
  return status;
}

function formatInviteDay(iso?: string | null) {
  if (!iso) return "—";
  return iso.slice(0, 10);
}

function employeeIdLabel(id: string | null | undefined) {
  return id ? `Employee ID ${id}` : "No Employee ID yet";
}

function InviteLookupBox({
  check,
  rejectAgainOpen,
  rejectAgainReason,
  onRejectAgainOpen,
  onRejectAgainReason,
  onRejectAgainCancel,
  onResend,
  onRejectAgainConfirm,
  onUseSuggestion,
  inviteLoading,
}: {
  check: InviteCheckResponse;
  rejectAgainOpen: boolean;
  rejectAgainReason: string;
  onRejectAgainOpen: () => void;
  onRejectAgainReason: (v: string) => void;
  onRejectAgainCancel: () => void;
  onResend: (applicationId: number, fromRejected: boolean) => void;
  onRejectAgainConfirm: (applicationId: number) => void;
  onUseSuggestion: (email: string) => void;
  inviteLoading: boolean;
}) {
  const isRed = check.result === "active_person" || check.result === "login_exists";
  const boxClass = isRed
    ? "rounded-lg border border-rose-500/40 bg-rose-500/10 px-3 py-3 text-sm text-rose-200"
    : "rounded-lg border border-amber-500/35 bg-amber-500/10 px-3 py-3 text-sm text-amber-100";

  if (check.result === "active_person" && check.person) {
    const p = check.person;
    return (
      <div className={boxClass}>
        <p>
          Already in People: {p.name} · {employeeIdLabel(p.employee_id)} · {p.status}
        </p>
        {check.application && (
          <p className="mt-1">
            Application #{check.application.id} is also open ({formatInviteAppStatus(check.application.status)}).{" "}
            <Link
              to={`/operations/application-onboarding-review/${check.application.id}`}
              className="underline hover:text-rose-50"
            >
              Open application
            </Link>
          </p>
        )}
        <Link
          to={OPS.PEOPLE_DETAIL(p.id)}
          className="mt-2 inline-block rounded border border-rose-400/30 bg-rose-500/10 px-3 py-1.5 text-xs font-medium text-rose-100 hover:bg-rose-500/20"
        >
          Open person
        </Link>
      </div>
    );
  }

  if (check.result === "login_exists" && check.person) {
    const p = check.person;
    return (
      <div className={boxClass}>
        <p>
          A login already exists for this email: {p.name} · {employeeIdLabel(p.employee_id)} · {p.status}
        </p>
        <Link
          to={OPS.PEOPLE_DETAIL(p.id)}
          className="mt-2 inline-block rounded border border-rose-400/30 bg-rose-500/10 px-3 py-1.5 text-xs font-medium text-rose-100 hover:bg-rose-500/20"
        >
          Open person
        </Link>
      </div>
    );
  }

  if (check.result === "clear" && check.suggestion) {
    const sg = check.suggestion;
    const where = sg.source === "person" ? "People" : sg.source === "login" ? "a login" : "an application";
    return (
      <div className={boxClass}>
        <p>
          Did you mean {sg.email}? It is already in {where}.
        </p>
        <button
          type="button"
          onClick={() => onUseSuggestion(sg.email)}
          className="mt-2 rounded border border-amber-400/30 bg-amber-500/10 px-3 py-1.5 text-xs font-medium text-amber-50 hover:bg-amber-500/20"
        >
          Use this email
        </button>
      </div>
    );
  }

  if (check.result === "former_person" && check.person) {
    const p = check.person;
    return (
      <div className={boxClass}>
        <p>
          Former employee: {p.name} · {employeeIdLabel(p.employee_id)} · left{" "}
          {formatInviteDay(p.termination_date)}. This goes to HR as a rehire.
        </p>
      </div>
    );
  }

  if (check.result === "open_application" && check.application) {
    const a = check.application;
    const isDraft = (a.status || "").toUpperCase() === "DRAFT";
    return (
      <div className={boxClass}>
        {check.person && (
          <p className="mb-2">
            Former employee: {check.person.name} · {employeeIdLabel(check.person.employee_id)} — a rehire
            application is already open.
          </p>
        )}
        <p>
          Application #{a.id} is already open ({formatInviteAppStatus(a.status)}).
        </p>
        <div className="mt-2 flex flex-wrap gap-2">
          {isDraft && (
            <button
              type="button"
              disabled={inviteLoading}
              onClick={() => onResend(a.id, false)}
              className="rounded border border-amber-400/30 bg-amber-500/10 px-3 py-1.5 text-xs font-medium text-amber-50 hover:bg-amber-500/20 disabled:opacity-50"
            >
              Resend link
            </button>
          )}
          <Link
            to={`/operations/application-onboarding-review/${a.id}`}
            className="inline-block rounded border border-amber-400/30 bg-amber-500/10 px-3 py-1.5 text-xs font-medium text-amber-50 hover:bg-amber-500/20"
          >
            Open application
          </Link>
        </div>
      </div>
    );
  }

  if (check.result === "rejected_application" && check.application) {
    const a = check.application;
    return (
      <div className={boxClass}>
        <p>
          This person was rejected on {formatInviteDay(a.reviewed_at)}. Reason: {a.rejection_reason || "—"}
        </p>
        {rejectAgainOpen ? (
          <div className="mt-3 space-y-2">
            <label className="block text-xs font-medium text-amber-100">Rejection reason (required)</label>
            <textarea
              value={rejectAgainReason}
              onChange={(e) => onRejectAgainReason(e.target.value)}
              rows={2}
              className="w-full rounded border border-amber-400/30 bg-[var(--trk-bg)] px-2 py-1.5 text-sm text-[var(--trk-text)]"
            />
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                disabled={inviteLoading}
                onClick={() => onRejectAgainConfirm(a.id)}
                className="rounded border border-amber-400/30 bg-amber-500/20 px-3 py-1.5 text-xs font-medium text-amber-50 disabled:opacity-50"
              >
                Confirm reject again
              </button>
              <button
                type="button"
                onClick={onRejectAgainCancel}
                className="rounded border border-transparent px-3 py-1.5 text-xs text-amber-200/80 hover:text-amber-50"
              >
                Cancel
              </button>
            </div>
          </div>
        ) : (
          <div className="mt-2 flex flex-wrap gap-2">
            <button
              type="button"
              disabled={inviteLoading}
              onClick={onRejectAgainOpen}
              className="rounded border border-amber-400/30 bg-amber-500/10 px-3 py-1.5 text-xs font-medium text-amber-50 hover:bg-amber-500/20 disabled:opacity-50"
            >
              Reject again
            </button>
            <button
              type="button"
              disabled={inviteLoading}
              onClick={() => onResend(a.id, true)}
              className="rounded border border-amber-400/30 bg-amber-500/10 px-3 py-1.5 text-xs font-medium text-amber-50 hover:bg-amber-500/20 disabled:opacity-50"
            >
              Resend to update
            </button>
          </div>
        )}
      </div>
    );
  }

  return null;
}

function queueBadgeClass(bucket: QueueBucket) {
  switch (bucket) {
    case "SUBMITTED":
      return "bg-blue-500/10 text-blue-300 border border-blue-400/20";
    case "PROCESSING":
      return "bg-slate-500/10 text-slate-300 border border-slate-400/20";
    case "HR_PAYROLL":
      return "bg-violet-500/10 text-violet-200 border border-violet-400/25";
    case "REJECTED":
      return "bg-rose-500/10 text-rose-300 border border-rose-400/20";
    case "HISTORY":
      return "bg-emerald-500/10 text-emerald-300 border border-emerald-400/20";
    default:
      return "bg-slate-500/10 text-slate-400 border border-slate-400/15";
  }
}

export default function ApplicationOnboardingAdminListPage() {
  const [items, setItems] = useState<PersonApplicationListItem[]>([]);
  const [queueTab, setQueueTab] = useState<QueueTab>("ALL");
  const [query, setQuery] = useState("");
  const [sortMode, setSortMode] = useState<SortMode>("created_desc");
  const [selectedIds, setSelectedIds] = useState<number[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [inviteModalOpen, setInviteModalOpen] = useState(false);
  const [inviteApplicationType, setInviteApplicationType] = useState<string>("DRIVER");
  const [inviteEmail, setInviteEmail] = useState("");
  const [invitePhone, setInvitePhone] = useState("");
  const [inviteLink, setInviteLink] = useState<string | null>(null);
  const [inviteEmailSent, setInviteEmailSent] = useState(false);
  const [inviteEmailError, setInviteEmailError] = useState<string | null>(null);
  const [inviteLoading, setInviteLoading] = useState(false);
  const [inviteError, setInviteError] = useState<string | null>(null);
  const [inviteCheckResult, setInviteCheckResult] = useState<InviteCheckResponse | null>(null);
  const [inviteCheckLoading, setInviteCheckLoading] = useState(false);
  const [rejectAgainOpen, setRejectAgainOpen] = useState(false);
  const [rejectAgainReason, setRejectAgainReason] = useState("");
  const [resendUpdateNote, setResendUpdateNote] = useState(false);
  const [pageToast, setPageToast] = useState<string | null>(null);

  const applyInviteLinkResult = (res: OnboardingInviteLinkResponse) => {
    setInviteLink(res.link);
    setInviteEmailSent(res.email_sent);
    setInviteEmailError(res.email_error ?? null);
  };

  const openInviteModal = () => {
    setInviteModalOpen(true);
    setInviteLink(null);
    setInviteEmailSent(false);
    setInviteEmailError(null);
    setInviteError(null);
    setInviteApplicationType("DRIVER");
    setInviteEmail("");
    setInvitePhone("");
    setInviteCheckResult(null);
    setRejectAgainOpen(false);
    setRejectAgainReason("");
    setResendUpdateNote(false);
  };

  const closeInviteModal = () => {
    setInviteModalOpen(false);
    setInviteLink(null);
    setInviteError(null);
    setInviteCheckResult(null);
    setRejectAgainOpen(false);
    setRejectAgainReason("");
    setResendUpdateNote(false);
  };

  useEffect(() => {
    if (!inviteModalOpen || inviteLink) return;
    const email = inviteEmail.trim();
    if (!email) {
      setInviteCheckResult(null);
      setInviteCheckLoading(false);
      return;
    }
    let cancelled = false;
    const timer = window.setTimeout(() => {
      void (async () => {
        setInviteCheckLoading(true);
        try {
          const r = await inviteCheck({ email });
          if (!cancelled) {
            setInviteCheckResult(r);
            setInviteError(null);
          }
        } catch (err: unknown) {
          if (!cancelled) {
            setInviteCheckResult(null);
            const msg = err instanceof Error ? err.message : "Invite check failed.";
            setInviteError(msg.includes("Not authenticated") ? "Session expired — sign in again." : msg);
          }
        } finally {
          if (!cancelled) setInviteCheckLoading(false);
        }
      })();
    }, 400);
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [inviteEmail, inviteModalOpen, inviteLink]);

  useEffect(() => {
    if (!pageToast) return;
    const t = window.setTimeout(() => setPageToast(null), 4000);
    return () => window.clearTimeout(t);
  }, [pageToast]);

  const canGenerateInvite =
    !!inviteEmail.trim() &&
    (!inviteCheckResult || inviteCheckResult.result === "clear" || inviteCheckResult.result === "former_person");

  const generateButtonLabel =
    inviteCheckResult?.result === "former_person" ? "Send rehire link" : "Generate link";

  const handleGenerateLink = async () => {
    const email = inviteEmail.trim() || null;
    const phone = invitePhone.trim() || null;
    if (!email) {
      setInviteError("Enter the email address to send the link to.");
      return;
    }
    if (!inviteApplicationType || !APPLICATION_TYPES.includes(inviteApplicationType as (typeof APPLICATION_TYPES)[number])) {
      setInviteError("Select an application type.");
      return;
    }
    setInviteLoading(true);
    setInviteError(null);
    setInviteEmailError(null);
    setInviteLink(null);
    try {
      const res = await createOnboardingInviteLink({ email, phone, application_type: inviteApplicationType });
      applyInviteLinkResult(res);
    } catch (err: unknown) {
      const blocked = parseInviteCreateConflict(err);
      if (blocked) {
        setInviteCheckResult(blocked);
        setInviteError(null);
      } else {
        const msg = err instanceof Error ? err.message : "Failed to generate link.";
        setInviteError(msg);
      }
    } finally {
      setInviteLoading(false);
    }
  };

  const handleResendInvite = async (applicationId: number, fromRejected = false) => {
    setInviteLoading(true);
    setInviteError(null);
    setInviteEmailError(null);
    setResendUpdateNote(fromRejected);
    try {
      const res = await resendInviteLink(applicationId);
      applyInviteLinkResult(res);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Failed to resend link.";
      setInviteError(msg);
    } finally {
      setInviteLoading(false);
    }
  };

  const handleRejectAgainConfirm = async (applicationId: number) => {
    const reason = rejectAgainReason.trim();
    if (!reason) {
      setInviteError("A reason is required.");
      return;
    }
    setInviteLoading(true);
    setInviteError(null);
    try {
      await rejectApplicationAgain(applicationId, reason);
      closeInviteModal();
      setPageToast("Rejected again");
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Failed to reject again.";
      setInviteError(msg);
    } finally {
      setInviteLoading(false);
    }
  };

  const copyLink = () => {
    if (inviteLink) {
      navigator.clipboard.writeText(inviteLink);
    }
  };

  useEffect(() => {
    const load = async () => {
      setLoading(true);
      setError(null);
      try {
        const data = await listPersonApplicationsForAdmin({
          include_complete: true,
          limit: 200,
          offset: 0,
        });
        setItems(data);
      } catch (err: any) {
        setError(err?.message || "Unable to load submissions.");
      } finally {
        setLoading(false);
      }
    };
    load();
  }, []);

  const counts = useMemo(() => {
    const base: Record<QueueTab, number> = {
      ALL: items.filter((item) => queueBucketFromLane(item) !== "HISTORY").length,
      SUBMITTED: 0,
      PROCESSING: 0,
      HR_PAYROLL: 0,
      REJECTED: 0,
      HISTORY: 0,
    };
    for (const item of items) {
      base[queueBucketFromLane(item)] += 1;
    }
    return base;
  }, [items]);

  const filteredItems = useMemo(() => {
    const normalizedQuery = query.trim().toLowerCase();
    let next = [...items];

    if (queueTab !== "ALL") {
      next = next.filter((item) => queueBucketFromLane(item) === queueTab);
    } else {
      next = next.filter((item) => queueBucketFromLane(item) !== "HISTORY");
    }

    if (normalizedQuery) {
      next = next.filter((item) => {
        const haystack = [
          item.id,
          item.first_name,
          item.last_name,
          item.email,
          item.phone,
          item.source,
        ]
          .filter(Boolean)
          .join(" ")
          .toLowerCase();
        return haystack.includes(normalizedQuery);
      });
    }

    next.sort((a, b) => {
      if (sortMode === "name_asc") {
        return displayName(a).localeCompare(displayName(b));
      }
      if (sortMode === "submitted_desc") {
        return new Date(b.submitted_at || 0).getTime() - new Date(a.submitted_at || 0).getTime();
      }
      return new Date(b.created_at).getTime() - new Date(a.created_at).getTime();
    });

    return next;
  }, [items, query, sortMode, queueTab]);

  const allVisibleSelected = filteredItems.length > 0 && filteredItems.every((item) => selectedIds.includes(item.id));
  const hasFilters = queueTab !== "ALL" || query.trim().length > 0;

  const toggleSelectAll = () => {
    if (allVisibleSelected) {
      setSelectedIds((prev) => prev.filter((id) => !filteredItems.some((item) => item.id === id)));
      return;
    }
    setSelectedIds((prev) => Array.from(new Set([...prev, ...filteredItems.map((item) => item.id)])));
  };

  const toggleSelected = (id: number) => {
    setSelectedIds((prev) => prev.includes(id) ? prev.filter((current) => current !== id) : [...prev, id]);
  };

  const cycleSort = () => {
    setSortMode((prev) => {
      if (prev === "created_desc") return "submitted_desc";
      if (prev === "submitted_desc") return "name_asc";
      return "created_desc";
    });
  };

  const resetFilters = () => {
    setQueueTab("ALL");
    setQuery("");
  };

  const sortLabel =
    sortMode === "created_desc" ? "Created" :
    sortMode === "submitted_desc" ? "Submitted" :
    "Name";

  return (
    <div className="-m-6 min-h-screen overflow-x-hidden bg-[var(--trk-bg)] text-[var(--trk-text)]">
      <style>{`
        @import url('https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@400;600;700;800&family=DM+Mono:wght@400;500&family=DM+Sans:wght@300;400;500;600&display=swap');
      `}</style>
      <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(ellipse_80%_50%_at_70%_-10%,rgba(245,166,35,0.05)_0%,transparent_60%),radial-gradient(ellipse_40%_30%_at_5%_80%,rgba(59,130,246,0.05)_0%,transparent_50%),repeating-linear-gradient(0deg,transparent,transparent_39px,rgba(255,255,255,0.02)_39px,rgba(255,255,255,0.02)_40px),repeating-linear-gradient(90deg,transparent,transparent_79px,rgba(255,255,255,0.015)_79px,rgba(255,255,255,0.015)_80px)]" />
      <div className="relative px-10 py-9">
        <div className="mb-9 flex flex-wrap items-end justify-between gap-6">
          <div>
            <div className="mb-2 flex items-center gap-2 font-mono text-[11px] uppercase tracking-[0.18em] text-[var(--trk-heading)] before:inline-block before:h-px before:w-5 before:bg-[var(--trk-heading)] before:content-['']">
              Onboarding
            </div>
            <h2 className="font-['Barlow_Condensed'] text-5xl font-extrabold leading-none tracking-tight text-[var(--trk-text)]">
              Applications
            </h2>
            <p className="mt-2 text-sm text-[var(--trk-text-muted)]">
              Review invite-link onboarding submissions from the new applicant portal.
            </p>
          </div>
          <button
            type="button"
            onClick={openInviteModal}
            className="inline-flex items-center gap-2 rounded-lg bg-[var(--trk-heading)] px-5 py-2.5 text-sm font-bold text-[var(--trk-bg)] shadow-[0_2px_16px_rgba(245,166,35,0.2)] transition hover:opacity-90"
          >
            <span className="text-base leading-none">+</span>
            Generate Link
          </button>
        </div>

        <div className="mb-8 grid grid-cols-1 gap-3 md:grid-cols-5">
          {QUEUE_TAB_ORDER.map((key) => {
            const accent =
              key === "ALL" ? "var(--trk-text-muted)" :
              key === "SUBMITTED" ? "#3b82f6" :
              key === "PROCESSING" ? "var(--trk-text-muted)" :
              key === "HR_PAYROLL" ? "#a78bfa" :
              key === "HISTORY" ? "#34d399" :
              "var(--trk-danger)";
            const active = queueTab === key;
            return (
              <button
                key={key}
                type="button"
                onClick={() => setQueueTab(key)}
                className={`relative overflow-hidden rounded-xl border px-5 py-4 text-left transition ${active ? "bg-[var(--trk-surface)]" : "bg-[var(--trk-surface)] hover:bg-[var(--trk-surface)]"} ${active ? "border-white/20" : "border-[var(--trk-border)]"}`}
                style={{ boxShadow: active ? `inset 0 0 0 1px ${accent}40` : undefined }}
              >
                <div className="mb-3 text-[11px] font-semibold uppercase tracking-[0.14em] text-[var(--trk-text-muted)]">
                  {QUEUE_TAB_LABEL[key]}
                </div>
                <div className="font-['Barlow_Condensed'] text-4xl font-extrabold leading-none" style={{ color: active ? accent : "var(--trk-text)" }}>
                  {counts[key]}
                </div>
                <span className="absolute inset-x-0 bottom-0 h-0.5" style={{ background: accent, opacity: active ? 1 : 0.35 }} />
              </button>
            );
          })}
        </div>

        <div className="mb-5 flex flex-wrap items-center gap-3">
          <div className="relative min-w-[240px] flex-1 max-w-[360px]">
            <span className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-sm text-[var(--trk-text-muted)]">🔍</span>
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search applicants..."
              className="w-full rounded-lg border border-[var(--trk-border)] bg-[var(--trk-surface)] py-2.5 pl-9 pr-3 text-sm text-[var(--trk-text)] outline-none transition placeholder:text-[var(--trk-text-muted)] focus:border-[var(--trk-surface-2)]"
            />
          </div>
          <button
            type="button"
            onClick={cycleSort}
            className="inline-flex items-center gap-2 rounded-lg border border-[var(--trk-border)] bg-[var(--trk-surface)] px-4 py-2.5 text-sm font-medium text-[var(--trk-text-muted)] transition hover:border-[var(--trk-surface-2)] hover:text-[var(--trk-text)]"
          >
            ⇅ Sort: {sortLabel}
          </button>
          <button
            type="button"
            onClick={resetFilters}
            className="inline-flex items-center gap-2 rounded-lg border border-[var(--trk-border)] bg-[var(--trk-surface)] px-4 py-2.5 text-sm font-medium text-[var(--trk-text-muted)] transition hover:border-[var(--trk-surface-2)] hover:text-[var(--trk-text)]"
          >
            ⊟ {hasFilters ? "Reset" : "Filter"}
          </button>
        </div>

        {inviteModalOpen && (
          <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4">
            <div className="w-full max-w-md rounded-2xl border border-[#242840] bg-[var(--trk-surface)] shadow-2xl">
              <div className="border-b border-[var(--trk-border)] px-5 py-4">
                <h3 className="font-['Barlow_Condensed'] text-2xl font-bold tracking-wide text-[var(--trk-text)]">Generate invite link</h3>
                <p className="text-sm text-[var(--trk-text-muted)]">Enter the email to send the link to. Phone is optional contact information.</p>
              </div>
              <div className="space-y-4 px-5 py-5">
              <div>
                <label className="mb-1 block text-sm font-medium text-[var(--trk-text)]">Application type (required)</label>
                <select
                  value={inviteApplicationType}
                  onChange={(e) => setInviteApplicationType(e.target.value)}
                  className="w-full rounded-lg border border-[var(--trk-border)] bg-[var(--trk-bg)] px-3 py-2.5 text-sm text-[var(--trk-text)] outline-none"
                  disabled={!!inviteLink}
                >
                  {APPLICATION_TYPES.map((t) => (
                    <option key={t} value={t}>
                      {APPLICATION_TYPE_LABELS[t]}
                    </option>
                  ))}
                </select>
                <p className="mt-1 text-xs text-[var(--trk-text-muted)]">
                  Every role has an application. Roles other than Driver and Owner-Operator use the Canada (Ontario) application.
                </p>
              </div>
              <div>
                <label className="mb-1 block text-sm font-medium text-[var(--trk-text)]">Email</label>
                <input
                  type="email"
                  value={inviteEmail}
                  onChange={(e) => setInviteEmail(e.target.value)}
                  placeholder="applicant@example.com"
                  className="w-full rounded-lg border border-[var(--trk-border)] bg-[var(--trk-bg)] px-3 py-2.5 text-sm text-[var(--trk-text)] outline-none placeholder:text-[var(--trk-text-muted)]"
                  disabled={!!inviteLink}
                />
              </div>
              <div>
                <label className="mb-1 block text-sm font-medium text-[var(--trk-text)]">Phone (optional)</label>
                <input
                  type="tel"
                  value={invitePhone}
                  onChange={(e) => setInvitePhone(e.target.value)}
                  placeholder="+1 234 567 8900"
                  className="w-full rounded-lg border border-[var(--trk-border)] bg-[var(--trk-bg)] px-3 py-2.5 text-sm text-[var(--trk-text)] outline-none placeholder:text-[var(--trk-text-muted)]"
                  disabled={!!inviteLink}
                />
              </div>
              {!inviteLink && inviteCheckLoading && (
                <p className="text-xs text-[var(--trk-text-muted)]">Checking…</p>
              )}
              {!inviteLink && inviteCheckResult && (inviteCheckResult.result !== "clear" || inviteCheckResult.suggestion) && (
                <InviteLookupBox
                  check={inviteCheckResult}
                  rejectAgainOpen={rejectAgainOpen}
                  rejectAgainReason={rejectAgainReason}
                  onRejectAgainOpen={() => setRejectAgainOpen(true)}
                  onRejectAgainReason={setRejectAgainReason}
                  onRejectAgainCancel={() => {
                    setRejectAgainOpen(false);
                    setRejectAgainReason("");
                  }}
                  onResend={(appId, fromRejected) => void handleResendInvite(appId, fromRejected)}
                  onRejectAgainConfirm={(appId) => void handleRejectAgainConfirm(appId)}
                  onUseSuggestion={(email) => setInviteEmail(email)}
                  inviteLoading={inviteLoading}
                />
              )}
              {inviteError && (
                <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-sm text-rose-300">
                  {inviteError}
                </div>
              )}
              {inviteLink && resendUpdateNote && (
                <p className="text-xs text-[var(--trk-text-muted)]">
                  Same application reopens with their old information. When they submit, it comes back as new.
                </p>
              )}
              {inviteLink && (
                <div className="space-y-2 rounded-lg border border-[var(--trk-surface-2)] bg-[var(--trk-bg)] p-3 text-sm">
                  {inviteEmailSent ? (
                    <p className="text-emerald-300">Link created and sent to {inviteEmail}. Check spam if you don’t see it.</p>
                  ) : (
                    <>
                      <p className="text-amber-300">Link created. Email could not be sent; copy the link below to share.</p>
                      {inviteEmailError && (
                        <p className="mt-1 text-xs text-amber-200">{inviteEmailError}</p>
                      )}
                    </>
                  )}
                  <span className="font-medium text-[var(--trk-text)]">Invite link</span>
                  <div className="flex flex-wrap items-center gap-2">
                    <code className="flex-1 truncate rounded bg-[var(--trk-surface)] px-2 py-1 text-[var(--trk-text)]">{inviteLink}</code>
                    <button
                      type="button"
                      onClick={copyLink}
                      className="rounded border border-[var(--trk-surface-2)] bg-[var(--trk-surface)] px-3 py-1 text-[var(--trk-text)] hover:bg-[var(--trk-border)]"
                    >
                      Copy
                    </button>
                  </div>
                </div>
              )}
              </div>
              <div className="flex justify-end gap-2 border-t border-[var(--trk-border)] px-5 py-4">
                {inviteLink ? (
                  <button
                    type="button"
                    onClick={closeInviteModal}
                    className="rounded-lg bg-[var(--trk-heading)] px-4 py-2 text-sm font-bold text-[var(--trk-bg)] hover:opacity-90"
                  >
                    Done
                  </button>
                ) : (
                  <>
                    <button
                      type="button"
                      onClick={closeInviteModal}
                      className="rounded-lg border border-[var(--trk-surface-2)] bg-transparent px-4 py-2 text-sm font-medium text-[var(--trk-text-muted)] hover:text-[var(--trk-text)]"
                    >
                      Cancel
                    </button>
                    <button
                      type="button"
                      onClick={handleGenerateLink}
                      disabled={inviteLoading || !canGenerateInvite}
                      className="rounded-lg bg-[var(--trk-heading)] px-4 py-2 text-sm font-bold text-[var(--trk-bg)] hover:opacity-90 disabled:opacity-50"
                    >
                      {inviteLoading ? "Generating…" : generateButtonLabel}
                    </button>
                  </>
                )}
              </div>
            </div>
          </div>
        )}

        {pageToast && (
          <div className="mb-5 rounded-xl border border-emerald-500/25 bg-emerald-500/10 px-4 py-3 text-sm text-emerald-200">
            {pageToast}
          </div>
        )}

        {error && (
          <div className="mb-5 rounded-xl border border-rose-500/25 bg-rose-500/10 px-4 py-3 text-sm text-rose-300">
            {error}
          </div>
        )}

        <div className="overflow-hidden rounded-2xl border border-[var(--trk-border)] bg-[var(--trk-surface)]">
          <div className="flex items-center gap-3 border-b border-[var(--trk-border)] px-5 py-4">
            <input
              type="checkbox"
              checked={allVisibleSelected}
              onChange={toggleSelectAll}
              className="h-4 w-4 cursor-pointer rounded border border-[var(--trk-surface-2)] bg-[var(--trk-bg)] accent-[var(--trk-heading)]"
            />
            <span className="font-mono text-xs text-[var(--trk-text-muted)]">
              <span className="font-medium text-[var(--trk-heading)]">{filteredItems.length}</span> applications
            </span>
            {selectedIds.length > 0 && (
              <span className="ml-auto font-mono text-[11px] text-[var(--trk-text-muted)]">{selectedIds.length} selected</span>
            )}
          </div>

          <div className="overflow-x-auto">
            <table className="min-w-full border-collapse">
              <thead>
                <tr className="border-b border-[var(--trk-border)]">
                  <th className="w-10 px-5 py-3 text-left font-mono text-[11px] font-medium uppercase tracking-[0.14em] text-[var(--trk-text-muted)]"></th>
                  <th className="px-4 py-3 text-left font-mono text-[11px] font-medium uppercase tracking-[0.14em] text-[var(--trk-heading)]">Name</th>
                  <th className="px-4 py-3 text-left font-mono text-[11px] font-medium uppercase tracking-[0.14em] text-[var(--trk-text-muted)]">Type</th>
                  <th className="px-4 py-3 text-left font-mono text-[11px] font-medium uppercase tracking-[0.14em] text-[var(--trk-text-muted)]">Status</th>
                  <th className="px-4 py-3 text-left font-mono text-[11px] font-medium uppercase tracking-[0.14em] text-[var(--trk-text-muted)]">Created</th>
                  <th className="px-4 py-3 text-left font-mono text-[11px] font-medium uppercase tracking-[0.14em] text-[var(--trk-text-muted)]">Submitted</th>
                </tr>
              </thead>
              <tbody>
                {filteredItems.map((item, index) => {
                  const nameMissing = !item.first_name && !item.last_name;
                  const bucket = queueBucketFromLane(item);
                  const queueLabel = QUEUE_TAB_LABEL[bucket];
                  return (
                    <tr
                      key={item.id}
                      className="border-b border-[var(--trk-border)] transition hover:bg-[var(--trk-surface)]"
                      style={{ animation: `rowIn 0.25s ease ${Math.min(index, 6) * 0.04}s both` }}
                    >
                      <td className="px-5 py-4">
                        <input
                          type="checkbox"
                          checked={selectedIds.includes(item.id)}
                          onChange={() => toggleSelected(item.id)}
                          className="h-4 w-4 cursor-pointer rounded border border-[var(--trk-surface-2)] bg-[var(--trk-bg)] accent-[var(--trk-heading)]"
                        />
                      </td>
                      <td className="px-4 py-4">
                        <div className="flex items-center gap-3">
                          <div className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-full border text-sm font-bold ${nameMissing ? "border-dashed border-[var(--trk-surface-2)] bg-[var(--trk-bg)] text-[var(--trk-text-muted)]" : "border-[var(--trk-surface-2)] bg-[var(--trk-surface)] text-[var(--trk-text-muted)]"}`}>
                            {initials(item)}
                          </div>
                          <div>
                            <Link
                              className="text-[15px] font-semibold text-[var(--trk-text)] transition hover:text-[var(--trk-heading)]"
                              to={`/operations/application-onboarding-review/${item.id}`}
                            >
                              {displayName(item)}
                            </Link>
                            <div className="mt-0.5 text-xs text-[var(--trk-text-muted)]">{secondaryLine(item)}</div>
                          </div>
                        </div>
                      </td>
                      <td className="px-4 py-4">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="font-mono text-xs text-[var(--trk-text-muted)]">{item.application_type || "DRIVER"}</span>
                          {item.rehire_person_id != null && (
                            <span className="rounded border border-violet-400/25 bg-violet-500/10 px-2 py-0.5 font-mono text-[10px] uppercase tracking-wider text-violet-200">
                              REHIRE
                            </span>
                          )}
                        </div>
                      </td>
                      <td className="px-4 py-4">
                        <span className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 font-mono text-[11px] uppercase tracking-[0.08em] ${queueBadgeClass(bucket)}`}>
                          <span className="h-1.5 w-1.5 rounded-full bg-current" />
                          {queueLabel}
                        </span>
                      </td>
                      <td className="px-4 py-4 align-top">
                        <div className="font-mono text-sm text-[var(--trk-text-muted)]">{formatIsoDay(item.created_at)}</div>
                        <div className="mt-1 text-xs text-[var(--trk-text-muted)]">{formatRelative(item.created_at)}</div>
                      </td>
                      <td className="px-4 py-4 align-top">
                        {item.submitted_at ? (
                          <>
                            <div className="font-mono text-sm text-[var(--trk-text-muted)]">{formatIsoDay(item.submitted_at)}</div>
                            <div className="mt-1 text-xs text-[var(--trk-text-muted)]">{formatRelative(item.submitted_at)}</div>
                          </>
                        ) : (
                          <span className="text-sm text-[var(--trk-text-muted)]">—</span>
                        )}
                      </td>
                    </tr>
                  );
                })}

                {!loading && filteredItems.length === 0 && (
                  <tr>
                    <td className="px-4 py-8 text-center text-sm text-[var(--trk-text-muted)]" colSpan={6}>
                      No applications match the current filters.
                    </td>
                  </tr>
                )}

                {loading && (
                  <tr>
                    <td className="px-4 py-8 text-center text-sm text-[var(--trk-text-muted)]" colSpan={6}>
                      Loading applications...
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>

          <div className="flex items-center justify-between border-t border-[var(--trk-border)] px-5 py-4 text-sm text-[var(--trk-text-muted)]">
            <span>
              Showing {filteredItems.length === 0 ? 0 : 1}-{filteredItems.length} of {filteredItems.length}
            </span>
            <div className="flex items-center gap-1">
              <button type="button" className="flex h-8 w-8 items-center justify-center rounded-lg border border-[var(--trk-border)] text-[var(--trk-text-muted)]">‹</button>
              <button type="button" className="flex h-8 w-8 items-center justify-center rounded-lg border border-[var(--trk-heading)]/40 bg-[var(--trk-heading)]/10 text-[var(--trk-heading)]">1</button>
              <button type="button" className="flex h-8 w-8 items-center justify-center rounded-lg border border-[var(--trk-border)] text-[var(--trk-text-muted)]">›</button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
