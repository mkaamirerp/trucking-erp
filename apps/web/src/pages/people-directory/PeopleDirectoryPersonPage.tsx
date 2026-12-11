import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import {
  disablePersonWorkspace,
  getPersonSignInSecurity,
  getPersonWorkspaceDetail,
  reactivatePersonWorkspace,
  suspendPersonWorkspace,
  type PeopleDetail,
  type SignInSecurity,
} from "../../api";
import { PersonDetailView } from "./PersonDetailView";
import { PEOPLE_DIR, PERSON_TABS, type PersonTabId } from "./constants";
import { computePersonAttentionDots } from "./personAttentionDots";
import { lifecycleLabel, lifecyclePillClass, personDisplayName, personTypeLabel } from "./peopleDirectoryUtils";
import { formatPhone } from "../../lib/formatPhone";

const RESERVED = new Set(PERSON_TABS.map((t) => t.id));

export default function PeopleDirectoryPersonPage() {
  const { personId, tab } = useParams<{ personId: string; tab?: string }>();
  const navigate = useNavigate();
  const id = personId ? Number(personId) : NaN;
  const activeTab = (tab && RESERVED.has(tab as PersonTabId) ? tab : "overview") as PersonTabId;

  const [detail, setDetail] = useState<PeopleDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [lifecycleBusy, setLifecycleBusy] = useState(false);
  const [lifecycleError, setLifecycleError] = useState<string | null>(null);
  const [openDocumentRequest, setOpenDocumentRequest] = useState(false);
  const [detailNonce, setDetailNonce] = useState(0);
  const [signIn, setSignIn] = useState<SignInSecurity | null>(null);

  const load = useCallback(async () => {
    if (!Number.isFinite(id)) return;
    setLoading(true);
    setError(null);
    try {
      const d = await getPersonWorkspaceDetail(id);
      setDetail(d);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed to load person.");
      setDetail(null);
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    void load();
  }, [load, detailNonce]);

  useEffect(() => {
    if (!detail?.tenant_user_id) {
      setSignIn(null);
      return;
    }
    getPersonSignInSecurity(detail.id).then(setSignIn).catch(() => setSignIn(null));
  }, [detail?.id, detail?.tenant_user_id, detailNonce]);

  const dots = useMemo(() => computePersonAttentionDots(detail), [detail]);

  const blade = useMemo(() => {
    let lastGroup = "";
    return PERSON_TABS.map((t) => {
      const showGrp = t.group && t.group !== lastGroup;
      if (t.group) lastGroup = t.group;
      return { ...t, showGrp };
    });
  }, []);

  const runLifecycle = async (action: "suspend" | "disable" | "reactivate", reason?: string) => {
    if (!Number.isFinite(id)) return;
    if ((action === "suspend" || action === "disable") && !reason?.trim()) return;
    setLifecycleBusy(true);
    setLifecycleError(null);
    try {
      const res =
        action === "reactivate"
          ? await reactivatePersonWorkspace(id)
          : action === "suspend"
            ? await suspendPersonWorkspace(id, reason!.trim())
            : await disablePersonWorkspace(id, reason!.trim());
      setDetail(res.person);
      setDetailNonce((n) => n + 1);
    } catch (e: unknown) {
      setLifecycleError(e instanceof Error ? e.message : `${action} failed.`);
    } finally {
      setLifecycleBusy(false);
    }
  };

  const onSuspend = () => {
    const reason = window.prompt("Reason for suspend (required):");
    if (reason == null) return;
    if (!reason.trim()) return;
    void runLifecycle("suspend", reason);
  };

  const onDisable = () => {
    const reason = window.prompt("Reason for disable (required):");
    if (reason == null) return;
    if (!reason.trim()) return;
    void runLifecycle("disable", reason);
  };

  if (!Number.isFinite(id)) {
    return <p className="pd-sub">Invalid person id.</p>;
  }

  if (loading && !detail) {
    return <p className="pd-sub">Loading person…</p>;
  }

  if (error && !detail) {
    return (
      <div className="pd-note" style={{ borderColor: "var(--pd-bad)" }}>
        {error}
      </div>
    );
  }

  const d = detail!;

  const signInPill = !d.tenant_user_id
    ? { label: "No login", cls: "pd-pill-off" }
    : signIn && !signIn.all_clear
      ? { label: "Sign-in blocked", cls: "pd-pill-warn" }
      : { label: "Can sign in", cls: "pd-pill-info" };

  const humanize = (v?: string | null) =>
    v ? v.toLowerCase().replace(/_/g, " ").replace(/^\w/, (c) => c.toUpperCase()) : "—";
  const dateOnly = (v?: string | null) => (v ? v.slice(0, 10) : "—");
  const roleNames = d.roles.filter((r) => r.is_active).map((r) => humanize(r.role_code));

  return (
    <div className="pd-person-stack">
      <div
        className="pd-card"
        style={{
          flexDirection: "row",
          flexWrap: "wrap",
          alignItems: "flex-start",
          gap: "12px 16px",
        }}
      >
        <div
          style={{
            flex: "0 1 auto",
            minWidth: 0,
            maxWidth: "100%",
            display: "flex",
            flexDirection: "column",
            gap: 6,
          }}
        >
          <div style={{ display: "flex", alignItems: "flex-start", gap: 14, minWidth: 0 }}>
            <div style={{ position: "relative", width: 88, height: 88, flexShrink: 0 }}>
              <div
                role="img"
                aria-label="Profile photo"
                style={{
                  width: 88,
                  height: 88,
                  borderRadius: "50%",
                  background: "var(--pd-hover)",
                  border: "2px solid var(--pd-line2)",
                  display: "flex",
                  alignItems: "flex-end",
                  justifyContent: "center",
                  overflow: "hidden",
                  boxSizing: "border-box",
                }}
              >
                <svg aria-hidden="true" width="70" height="70" viewBox="0 0 24 24" fill="#3a4b6e">
                  <circle cx="12" cy="9" r="4.2" />
                  <path d="M3.5 23c0-5 3.8-8.2 8.5-8.2s8.5 3.2 8.5 8.2z" />
                </svg>
              </div>
              <button
                type="button"
                disabled
                title="Not available yet"
                aria-label="Change photo"
                style={{
                  position: "absolute",
                  right: -2,
                  bottom: -2,
                  width: 30,
                  height: 30,
                  borderRadius: "50%",
                  border: "2px solid var(--pd-bg)",
                  background: "var(--pd-accent)",
                  color: "var(--pd-accent-ink)",
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  padding: 0,
                }}
              >
                <svg
                  aria-hidden="true"
                  width="15"
                  height="15"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="2.2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                >
                  <path d="M4 8h3l2-3h6l2 3h3v11H4z" />
                  <circle cx="12" cy="13" r="3.5" />
                </svg>
              </button>
            </div>

            <div style={{ minWidth: 0, flex: "1 1 200px", paddingTop: 2 }}>
              <h1 className="pd-title" style={{ fontSize: 22, margin: "0 0 2px", lineHeight: 1.2 }}>
                {personDisplayName(d)}
              </h1>
              <div className="pd-sub" style={{ marginBottom: 6 }}>
                {d.email || "—"}
              </div>
              <div style={{ display: "flex", flexWrap: "wrap", gap: 6, alignItems: "center", marginBottom: 6 }}>
                <span className="pd-sub" style={{ fontSize: 12 }}>
                  Roles
                </span>
                {roleNames.length === 0 ? (
                  <span className="pd-sub">—</span>
                ) : (
                  roleNames.map((r) => (
                    <span
                      key={r}
                      style={{
                        fontSize: 12,
                        fontWeight: 600,
                        padding: "3px 10px",
                        borderRadius: 999,
                        background: "var(--pd-accent-soft)",
                        color: "#f0a35e",
                        border: "1px solid rgba(213,106,23,0.4)",
                      }}
                    >
                      {r}
                    </span>
                  ))
                )}
              </div>
              <div style={{ display: "flex", flexWrap: "wrap", gap: 8, alignItems: "center" }}>
                <span className={`pd-pill ${lifecyclePillClass(d.status)}`}>{lifecycleLabel(d.status)}</span>
                <span className={`pd-pill ${signInPill.cls}`}>{signInPill.label}</span>
              </div>
            </div>
          </div>

          <div
            style={{
              display: "flex",
              alignItems: "center",
              gap: 10,
              flexWrap: "wrap",
              minWidth: 0,
              alignSelf: "flex-start",
              maxWidth: "100%",
            }}
          >
            <span className="pd-sub" style={{ fontSize: 12, flexShrink: 0 }}>
              User ID
            </span>
            <div
              className="pd-user-id-chip"
              style={{
                display: "inline-flex",
                alignItems: "center",
                gap: 8,
                minWidth: 0,
                maxWidth: "100%",
                padding: "7px 10px",
                borderRadius: 8,
                border: "1px solid var(--pd-line2)",
                background: "var(--pd-panel2)",
                boxSizing: "border-box",
              }}
            >
              <b
                style={{
                  fontFamily: "var(--pd-mono)",
                  fontSize: 12,
                  fontWeight: 600,
                  whiteSpace: "nowrap",
                }}
                title={d.user_id ? `truckerp|${d.user_id}` : undefined}
              >
                {d.user_id ? `truckerp|${d.user_id}` : "—"}
              </b>
              {d.user_id ? (
                <button
                  type="button"
                  className="pd-cmd-btn"
                  aria-label="Copy User ID"
                  title="Copy User ID"
                  style={{
                    flexShrink: 0,
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                    padding: "4px 6px",
                    minHeight: 0,
                    lineHeight: 0,
                  }}
                  onClick={() => {
                    void navigator.clipboard.writeText(`truckerp|${d.user_id}`);
                  }}
                >
                  <svg
                    aria-hidden="true"
                    width="15"
                    height="15"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="2"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  >
                    <rect x="9" y="9" width="13" height="13" rx="2" ry="2" />
                    <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1" />
                  </svg>
                </button>
              ) : null}
            </div>
          </div>
        </div>

        <div
          style={{
            flex: "1 1 520px",
            minWidth: 0,
            borderLeft: "1px solid var(--pd-line)",
            paddingLeft: 16,
            display: "grid",
            gridTemplateColumns: "repeat(4, minmax(0, 1fr))",
            gap: "14px 20px",
          }}
        >
          {(
            [
              ["Employee ID", d.employee_id ?? "—", true],
              ["Mobile", formatPhone(d.mobile_phone) || "—"],
              ["Terminal", "—"],
              ["Truck assigned", "—"],
              ["Employment type", personTypeLabel(d.employment_relationship_type)],
              ["Start date", d.hire_date || "—"],
              ["Last sign-in", "—"],
              ["Created", dateOnly(d.created_at)],
              ["Last changed", dateOnly(d.updated_at)],
              ["Access policy", "—"],
              ["Groups", "—"],
            ] as const
          ).map(([label, value, mono]) => (
            <div key={label} style={{ display: "flex", flexDirection: "column", gap: 2, minWidth: 0 }}>
              <span className="pd-sub" style={{ fontSize: 12 }}>
                {label}
              </span>
              <b style={mono ? { fontFamily: "var(--pd-mono)" } : undefined}>{value}</b>
            </div>
          ))}
        </div>
      </div>

      {lifecycleError ? (
        <div className="pd-note" role="alert" style={{ borderColor: "var(--pd-bad)" }}>
          {lifecycleError}
        </div>
      ) : null}

      <div className="pd-cmd" role="toolbar" aria-label="Person actions">
        <button type="button" className="pd-cmd-btn" onClick={() => navigate(PEOPLE_DIR.person(id, "personal"))}>
          Edit
        </button>
        <button
          type="button"
          className="pd-cmd-btn"
          disabled
          title="Not available yet"
          onClick={() => navigate(PEOPLE_DIR.person(id, "access"))}
        >
          Change access
        </button>
        <button
          type="button"
          className="pd-cmd-btn"
          onClick={() => {
            setOpenDocumentRequest(true);
            navigate(PEOPLE_DIR.person(id, "documents"));
          }}
        >
          Request documents
        </button>
        <span className="pd-cmd-sep" aria-hidden="true" />
        <button type="button" className="pd-cmd-btn" disabled title="Not available yet">
          Send login invite
        </button>
        <button type="button" className="pd-cmd-btn" disabled title="Not available yet">
          Reset password
        </button>
        <span className="pd-cmd-sep" aria-hidden="true" />
        {d.status === "ACTIVE" ? (
          <>
            <button type="button" className="pd-cmd-btn" disabled={lifecycleBusy} onClick={() => onSuspend()}>
              Suspend
            </button>
            <button type="button" className="pd-cmd-btn pd-cmd-danger" disabled={lifecycleBusy} onClick={() => onDisable()}>
              Disable
            </button>
          </>
        ) : (
          <button
            type="button"
            className="pd-cmd-btn pd-cmd-good"
            disabled={lifecycleBusy}
            onClick={() => void runLifecycle("reactivate")}
          >
            Reactivate
          </button>
        )}
        <button type="button" className="pd-cmd-btn" disabled title="Not available yet">
          Terminate employment
        </button>
      </div>

      <div className="pd-blade">
        <nav className="pd-bnav pd-dot-nav" aria-label="Person sections">
          {blade.map((t) => (
            <span key={t.id}>
              {t.showGrp && t.group ? <div className="pd-bgrp">{t.group}</div> : null}
              <Link
                to={PEOPLE_DIR.person(id, t.id)}
                className={activeTab === t.id ? "pd-active" : undefined}
                aria-current={activeTab === t.id ? "page" : undefined}
                onClick={(e) => {
                  e.preventDefault();
                  navigate(PEOPLE_DIR.person(id, t.id));
                }}
                style={{ display: "flex", alignItems: "center", gap: 8 }}
              >
                <span style={{ flex: 1 }}>{t.label}</span>
                {dots[t.id] ? (
                  <span
                    className={`pd-nav-dot pd-nav-dot-${dots[t.id]}`}
                    aria-label="Needs attention"
                    title="Needs attention"
                  />
                ) : null}
              </Link>
            </span>
          ))}
        </nav>
        <div className="pd-bmain pd-embed-legacy">
          <PersonDetailView
            key={detailNonce}
            detail={d}
            directoryTab={activeTab}
            autoOpenDocumentRequest={openDocumentRequest}
            onDocumentRequestOpened={() => setOpenDocumentRequest(false)}
          />
        </div>
      </div>
    </div>
  );
}
