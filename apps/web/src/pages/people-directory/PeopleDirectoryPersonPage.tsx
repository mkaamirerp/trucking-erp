import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import {
  disablePersonWorkspace,
  getPersonWorkspaceDetail,
  reactivatePersonWorkspace,
  suspendPersonWorkspace,
  type PeopleDetail,
} from "../../api";
import { PersonDetailView } from "../PeopleWorkspacePage";
import { PEOPLE_DIR, PERSON_TABS, type PersonTabId } from "./constants";
import { computePersonAttentionDots } from "./personAttentionDots";
import { lifecycleLabel, lifecyclePillClass, personDisplayName, personInitials } from "./peopleDirectoryUtils";

const RESERVED = new Set(PERSON_TABS.map((t) => t.id));

function loginPill(detail: PeopleDetail): { label: string; cls: string } {
  if (detail.platform_user_id) return { label: "Has login", cls: "pd-pill-info" };
  return { label: "No login", cls: "pd-pill-off" };
}

export default function PeopleDirectoryPersonPage() {
  const { personId, tab } = useParams<{ personId: string; tab?: string }>();
  const navigate = useNavigate();
  const id = personId ? Number(personId) : NaN;
  const activeTab = (tab && RESERVED.has(tab as PersonTabId) ? tab : "overview") as PersonTabId;

  const [detail, setDetail] = useState<PeopleDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [lifecycleBusy, setLifecycleBusy] = useState(false);
  const [detailNonce, setDetailNonce] = useState(0);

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
    try {
      const res =
        action === "reactivate"
          ? await reactivatePersonWorkspace(id)
          : action === "suspend"
            ? await suspendPersonWorkspace(id, reason!.trim())
            : await disablePersonWorkspace(id, reason!.trim());
      setDetail(res.person);
      setDetailNonce((n) => n + 1);
    } catch {
      /* PersonDetailView surfaces errors on save; toolbar stays quiet on failure */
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
  const login = loginPill(d);
  const roleCodes = d.active_role_codes ?? d.roles.filter((r) => r.is_active).map((r) => r.role_code);
  const empType = d.employment_relationship_type?.trim() || "—";

  return (
    <>
      <div className="pd-phead">
        <div className="pd-avatar" aria-hidden="true">
          {personInitials(d)}
        </div>
        <div style={{ minWidth: 0, flex: 1 }}>
          <h1 className="pd-title" style={{ fontSize: 22, marginBottom: 6 }}>
            {personDisplayName(d)}
          </h1>
          <div style={{ display: "flex", flexWrap: "wrap", gap: 8, alignItems: "center" }}>
            <span className={`pd-pill ${lifecyclePillClass(d.status)}`}>{lifecycleLabel(d.status)}</span>
            <span className={`pd-pill ${login.cls}`}>{login.label}</span>
            <span className="pd-sub">
              Employee ID <b style={{ fontFamily: "var(--pd-mono)", color: "var(--pd-fg)" }}>{d.employee_number ?? "—"}</b>
            </span>
            {roleCodes.map((c) => (
              <span key={c} className="pd-chip">
                {c}
              </span>
            ))}
            <span className="pd-sub">{empType}</span>
          </div>
          <p className="pd-sub" style={{ margin: "8px 0 0" }}>
            {d.latest_application
              ? `Linked application #${d.latest_application.id}`
              : "Added directly (no application on file)"}
            {d.hire_date ? ` · Hired ${d.hire_date}` : ""}
            {d.platform_user_id ? " · workspace login linked" : " · no login yet"}
          </p>
          <Link to={PEOPLE_DIR.legacyPerson(id)} className="pd-link" style={{ fontSize: 12 }}>
            Open full classic layout (parity reference)
          </Link>
        </div>
      </div>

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
          onClick={() => navigate(PEOPLE_DIR.person(id, "documents"))}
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
          <PersonDetailView key={detailNonce} embedInDirectory directoryTab={activeTab} />
        </div>
      </div>
    </>
  );
}
