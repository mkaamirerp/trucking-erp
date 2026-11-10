import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { listPeopleForWorkspace, type PeopleListItem } from "../../api";
import { PEOPLE_DIR } from "./constants";
import { lifecycleLabel, lifecyclePillClass } from "./peopleDirectoryUtils";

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
    const noRoles = items.filter((p) => !(p.active_role_codes && p.active_role_codes.length > 0)).length;
    const withApplication = items.filter((p) => p.latest_application).length;
    return { active, suspended, disabled, noRoles, withApplication, total: items.length };
  }, [items]);

  const attention = useMemo(() => {
    const out: { id: number; label: string }[] = [];
    for (const p of items) {
      if (p.status === "SUSPENDED") out.push({ id: p.id, label: "Suspended — review employment & access" });
      if (!(p.active_role_codes && p.active_role_codes.length)) out.push({ id: p.id, label: "No active job role on record" });
      if (out.length >= 8) break;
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
          <button type="button" className="pd-btn pd-btn-primary" onClick={() => navigate(PEOPLE_DIR.directory)}>
            Open directory
          </button>
          <button type="button" className="pd-btn" onClick={() => navigate(PEOPLE_DIR.newHires)}>
            New hires queue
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
        <button type="button" className="pd-tile" onClick={() => navigate(PEOPLE_DIR.directory)}>
          <span>Disabled (lifecycle)</span>
          <b className="pd-big">{loading ? "…" : stats.disabled}</b>
        </button>
        <button type="button" className="pd-tile" onClick={() => navigate(PEOPLE_DIR.terminated)}>
          <span>Employment ended</span>
          <b className="pd-big">Open list</b>
          <small className="pd-sub">Uses termination date, not DISABLED</small>
        </button>
        <button type="button" className="pd-tile" onClick={() => navigate(PEOPLE_DIR.newHires)}>
          <span>With application link</span>
          <b className="pd-big">{loading ? "…" : stats.withApplication}</b>
        </button>
        <button type="button" className="pd-tile" onClick={() => navigate(PEOPLE_DIR.directory)}>
          <span>No job role</span>
          <b className="pd-big">{loading ? "…" : stats.noRoles}</b>
        </button>
      </div>

      <div style={{ display: "grid", gap: 16, gridTemplateColumns: "repeat(auto-fit, minmax(320px, 1fr))" }}>
        <div className="pd-card">
          <h2 style={{ margin: 0, fontSize: 15 }}>Needs attention</h2>
          {attention.length === 0 ? (
            <p className="pd-sub" style={{ margin: 0 }}>
              Nothing flagged from directory data.
            </p>
          ) : (
            <ul style={{ margin: 0, padding: 0, listStyle: "none" }}>
              {attention.map((a) => (
                <li key={`${a.id}-${a.label}`} style={{ padding: "8px 0", borderBottom: "1px solid var(--pd-line)" }}>
                  <button type="button" className="pd-link" onClick={() => navigate(PEOPLE_DIR.person(a.id))}>
                    Person #{a.id}
                  </button>
                  <span className="pd-sub"> — {a.label}</span>
                </li>
              ))}
            </ul>
          )}
        </div>
        <div className="pd-card">
          <h2 style={{ margin: 0, fontSize: 15 }}>Directory size</h2>
          <p className="pd-sub" style={{ margin: 0 }}>
            {loading ? "Loading…" : `${stats.total} people loaded (max 200). Use All people for filters.`}
          </p>
          <div style={{ marginTop: 8 }}>
            <span className={`pd-pill ${lifecyclePillClass("ACTIVE")}`}>{lifecycleLabel("ACTIVE")}</span>
          </div>
        </div>
      </div>
    </>
  );
}
