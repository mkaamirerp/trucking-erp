import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { listPeopleForWorkspace, type PeopleListItem } from "../../api";
import { OPS } from "../../routes";
import { PEOPLE_DIR } from "./constants";
import { personDisplayName } from "./peopleDirectoryUtils";

export default function PeopleDirectoryNewHires() {
  const navigate = useNavigate();
  const [items, setItems] = useState<PeopleListItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState<"waiting" | "recent" | "all">("waiting");

  useEffect(() => {
    let cancelled = false;
    (async () => {
      setLoading(true);
      try {
        const data = await listPeopleForWorkspace({ limit: 200, offset: 0, include_disabled: false });
        if (!cancelled) setItems(data.filter((p) => p.latest_application));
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

  const rows = useMemo(() => {
    let r = items;
    if (filter === "waiting") {
      r = r.filter((p) => {
        const st = String(p.latest_application?.status || "").toUpperCase();
        return st === "SUBMITTED" || st === "DRAFT";
      });
    } else if (filter === "recent") {
      r = r.filter((p) => String(p.latest_application?.status || "").toUpperCase() === "APPROVED");
    }
    return r.sort((a, b) => (b.updated_at || "").localeCompare(a.updated_at || ""));
  }, [items, filter]);

  const waitingCount = items.filter((p) => {
    const st = String(p.latest_application?.status || "").toUpperCase();
    return st === "SUBMITTED" || st === "DRAFT";
  }).length;
  const recentCount = items.filter((p) => String(p.latest_application?.status || "").toUpperCase() === "APPROVED").length;

  return (
    <>
      <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", gap: 12, alignItems: "flex-end" }}>
        <div>
          <div className="pd-eyebrow">Manage / New hires</div>
          <h1 className="pd-title">New hires</h1>
          <p className="pd-sub">People linked to an onboarding application. Open a name for the hire record.</p>
        </div>
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          <button
            type="button"
            className={`pd-btn${filter === "waiting" ? " pd-btn-primary" : ""}`}
            onClick={() => setFilter("waiting")}
          >
            Waiting for HR ({waitingCount})
          </button>
          <button
            type="button"
            className={`pd-btn${filter === "recent" ? " pd-btn-primary" : ""}`}
            onClick={() => setFilter("recent")}
          >
            Hired, approved ({recentCount})
          </button>
          <button type="button" className={`pd-btn${filter === "all" ? " pd-btn-primary" : ""}`} onClick={() => setFilter("all")}>
            All ({items.length})
          </button>
        </div>
      </div>

      <div className="pd-tablewrap">
        <table className="pd-table" style={{ minWidth: 720 }}>
          <thead>
            <tr>
              <th>Name</th>
              <th>Employee ID</th>
              <th>Job roles</th>
              <th>Application</th>
              <th>Stage</th>
            </tr>
          </thead>
          <tbody>
            {loading ? (
              <tr>
                <td colSpan={5} className="pd-sub">
                  Loading…
                </td>
              </tr>
            ) : rows.length === 0 ? (
              <tr>
                <td colSpan={5} className="pd-sub">
                  Nobody in this slice.
                </td>
              </tr>
            ) : (
              rows.map((p) => (
                <tr key={p.id} tabIndex={0} onClick={() => navigate(PEOPLE_DIR.person(p.id, "application"))}>
                  <td>
                    <b style={{ fontWeight: 600 }}>{personDisplayName(p)}</b>
                  </td>
                  <td style={{ fontFamily: "var(--pd-mono)" }}>{p.employee_number ?? "—"}</td>
                  <td>
                    {(p.active_role_codes ?? []).map((c) => (
                      <span key={c} className="pd-chip" style={{ marginRight: 4 }}>
                        {c}
                      </span>
                    ))}
                  </td>
                  <td className="pd-sub">#{p.latest_application?.id ?? "—"}</td>
                  <td className="pd-sub">{p.latest_application?.status ?? "—"}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginTop: 8 }}>
        <Link to={OPS.APPLICATION_ONBOARDING_REVIEW} className="pd-btn" style={{ display: "inline-flex", alignItems: "center", textDecoration: "none" }}>
          Application review queue
        </Link>
        <Link to={PEOPLE_DIR.directory} className="pd-btn" style={{ display: "inline-flex", alignItems: "center", textDecoration: "none" }}>
          All people
        </Link>
      </div>
    </>
  );
}
