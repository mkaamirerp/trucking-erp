import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { listPeopleForWorkspace, type PeopleListItem } from "../../api";
import { PEOPLE_DIR } from "./constants";
import { lifecycleLabel, personDisplayName } from "./peopleDirectoryUtils";

export default function PeopleDirectoryOverview() {
  const navigate = useNavigate();
  const [items, setItems] = useState<PeopleListItem[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      setLoading(true);
      try {
        const data = await listPeopleForWorkspace({ limit: 200, offset: 0, include_disabled: true });
        if (!cancelled) setItems(data);
      } catch {
        if (!cancelled) setItems([]);
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  const stats = useMemo(() => {
    const active = items.filter((p) => (p.status || "ACTIVE") === "ACTIVE").length;
    const suspended = items.filter((p) => p.status === "SUSPENDED").length;
    const disabled = items.filter((p) => p.status === "DISABLED").length;
    const waitingHr = items.filter(
      (p) => p.latest_application && ["SUBMITTED", "DRAFT"].includes(String(p.latest_application.status || "").toUpperCase()),
    ).length;
    const withApplication = items.filter((p) => p.latest_application).length;
    return { active, suspended, disabled, waitingHr, withApplication };
  }, [items]);

  const attention = useMemo(() => {
    const out: { id: number; name: string; label: string }[] = [];
    for (const p of items) {
      if (p.status === "SUSPENDED") {
        out.push({ id: p.id, name: personDisplayName(p), label: "Suspended — review employment & access" });
      }
      if (!(p.active_role_codes && p.active_role_codes.length)) {
        out.push({ id: p.id, name: personDisplayName(p), label: "No active job role on record" });
      }
      if (out.length >= 9) break;
    }
    return out;
  }, [items]);

  return (
    <>
      <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", gap: 12 }}>
        <div>
          <div className="pd-eyebrow">People / Identity / Access</div>
          <h1 className="pd-title">Directory overview</h1>
          <p className="pd-sub">One place to manage everyone in the company. Job roles live on the person; workspace login permissions are separate.</p>
        </div>
      </div>

      <div className="pd-hero">
        <div>
          <div className="pd-eyebrow">Administration workspace</div>
          <p style={{ margin: "0 0 7px", fontSize: 20, fontWeight: 700 }}>One person. One profile. Every responsibility.</p>
          <p className="pd-sub" style={{ maxWidth: 600, margin: 0 }}>
            Maintain universal person data here. Application and hiring workflows are occupation-independent; driver-weighted admin tools are bridged until universal queues ship.
          </p>
        </div>
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          <button type="button" className="pd-btn pd-btn-primary" disabled title="Not available yet">
            + Add person
          </button>
          <button type="button" className="pd-btn" onClick={() => navigate(PEOPLE_DIR.newHires)}>
            Waiting for HR ({loading ? "…" : stats.waitingHr})
          </button>
          <button type="button" className="pd-btn" onClick={() => navigate(PEOPLE_DIR.directory)}>
            Open directory
          </button>
        </div>
      </div>

      <div className="pd-tiles">
        <button type="button" className="pd-tile" onClick={() => navigate(PEOPLE_DIR.directory)}>
          <span>Active</span>
          <b className="pd-big">{loading ? "…" : stats.active}</b>
        </button>
        <button type="button" className="pd-tile" onClick={() => navigate(PEOPLE_DIR.directory)}>
          <span>Suspended</span>
          <b className="pd-big">{loading ? "…" : stats.suspended}</b>
        </button>
        <button type="button" className="pd-tile" onClick={() => navigate(PEOPLE_DIR.terminated)}>
          <span>Terminated</span>
          <b className="pd-big">Open list</b>
          <small className="pd-sub">Termination date on record</small>
        </button>
        <button type="button" className="pd-tile" disabled title="Not available yet">
          <span>Locked logins</span>
          <b className="pd-big">—</b>
        </button>
        <button type="button" className="pd-tile" disabled title="Not available yet">
          <span>No login</span>
          <b className="pd-big">—</b>
        </button>
        <button type="button" className="pd-tile" onClick={() => navigate(PEOPLE_DIR.newHires)}>
          <span>Waiting for HR</span>
          <b className="pd-big">{loading ? "…" : stats.waitingHr}</b>
          <small className="pd-sub">Applications not fully hired</small>
        </button>
        <button type="button" className="pd-tile" onClick={() => navigate(PEOPLE_DIR.roles)}>
          <span>Roles &amp; access</span>
          <b className="pd-big">Admin</b>
          <small className="pd-sub">Workspace authorization</small>
        </button>
      </div>

      <div style={{ display: "grid", gap: 16, gridTemplateColumns: "repeat(auto-fit, minmax(320px, 1fr))" }}>
        <div className="pd-card">
          <div style={{ display: "flex", justifyContent: "space-between", gap: 8, alignItems: "center" }}>
            <h2 style={{ margin: 0, fontSize: 15 }}>Needs attention</h2>
            <span className="pd-sub">{attention.length}</span>
          </div>
          {attention.length === 0 ? (
            <p className="pd-sub" style={{ margin: 0 }}>
              Nothing needs attention.
            </p>
          ) : (
            <ul style={{ margin: 0, padding: 0, listStyle: "none" }}>
              {attention.map((a) => (
                <li key={`${a.id}-${a.label}`} style={{ padding: "8px 0", borderBottom: "1px solid var(--pd-line)" }}>
                  <span className="pd-sub">{a.label}</span>
                  <button type="button" className="pd-link" style={{ marginLeft: 8 }} onClick={() => navigate(PEOPLE_DIR.person(a.id))}>
                    {a.name}
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
        <div className="pd-card">
          <div style={{ display: "flex", justifyContent: "space-between", gap: 8, alignItems: "center" }}>
            <h2 style={{ margin: 0, fontSize: 15 }}>Recent changes</h2>
            <button type="button" className="pd-link" onClick={() => navigate(PEOPLE_DIR.audit)}>
              Audit log
            </button>
          </div>
          <p className="pd-sub" style={{ margin: 0 }}>
            Tenant-wide activity feed is not wired. Open a person → Activity for correction history ({lifecycleLabel("ACTIVE")} people: {loading ? "…" : stats.withApplication} with linked applications).
          </p>
        </div>
      </div>
    </>
  );
}
