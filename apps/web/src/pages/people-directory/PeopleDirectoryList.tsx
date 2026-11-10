import { useNavigate } from "react-router-dom";
import { PEOPLE_DIR } from "./constants";
import { lifecycleLabel, lifecyclePillClass, personDisplayName } from "./peopleDirectoryUtils";
import { usePeopleDirectoryList } from "./usePeopleDirectoryList";

export default function PeopleDirectoryList() {
  const navigate = useNavigate();
  const {
    filteredItems,
    loading,
    error,
    load,
    roleFilter,
    setRoleFilter,
    statusFilter,
    setStatusFilter,
    includeDisabled,
    setIncludeDisabled,
    discoveredRoleCodes,
    roleFilterAll,
    roleFilterNone,
  } = usePeopleDirectoryList();

  return (
    <>
      <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", gap: 12, alignItems: "flex-end" }}>
        <div>
          <div className="pd-eyebrow">Manage / Directory</div>
          <h1 className="pd-title">All people</h1>
          <p className="pd-sub">
            {loading ? "Loading…" : `${filteredItems.length} shown`} · one person, one profile
          </p>
        </div>
        <button type="button" className="pd-btn" onClick={() => navigate(PEOPLE_DIR.newHires)}>
          New hires
        </button>
      </div>

      <div className="pd-filters">
        <select value={roleFilter} onChange={(e) => setRoleFilter(e.target.value)} aria-label="Job role">
          <option value={roleFilterAll}>All job roles</option>
          <option value={roleFilterNone}>No active role</option>
          {discoveredRoleCodes.map((code) => (
            <option key={code} value={code}>
              {code}
            </option>
          ))}
        </select>
        <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} aria-label="Lifecycle status">
          <option value="">Any lifecycle</option>
          <option value="ACTIVE">Active</option>
          <option value="SUSPENDED">Suspended</option>
          <option value="DISABLED">Disabled</option>
        </select>
        <label style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 12, color: "var(--pd-muted)" }}>
          <input type="checkbox" checked={includeDisabled} onChange={(e) => setIncludeDisabled(e.target.checked)} />
          Include disabled
        </label>
        <button type="button" className="pd-btn" onClick={() => void load()}>
          Refresh
        </button>
      </div>

      {error ? (
        <div className="pd-note" style={{ borderColor: "var(--pd-bad)" }}>
          {error}
        </div>
      ) : null}

      <span className="pd-note">
        Lifecycle status (Active / Suspended / Disabled) is not the same as employment ended — see Employment ended rail for termination dates.
      </span>

      <div className="pd-tablewrap">
        <table className="pd-table">
          <thead>
            <tr>
              <th>Employee ID</th>
              <th>Name</th>
              <th>Job roles</th>
              <th>Lifecycle</th>
              <th>Email</th>
              <th>Phone</th>
              <th>City</th>
            </tr>
          </thead>
          <tbody>
            {!loading && filteredItems.length === 0 ? (
              <tr>
                <td colSpan={7} className="pd-sub">
                  No people match.
                </td>
              </tr>
            ) : null}
            {filteredItems.map((p) => (
              <tr key={p.id} onClick={() => navigate(PEOPLE_DIR.person(p.id))} onKeyDown={(e) => e.key === "Enter" && navigate(PEOPLE_DIR.person(p.id))} tabIndex={0}>
                <td style={{ fontFamily: "var(--pd-mono)" }}>{p.employee_number ?? "—"}</td>
                <td>
                  <b style={{ fontWeight: 600 }}>{personDisplayName(p)}</b>
                </td>
                <td>
                  {(p.active_role_codes ?? []).map((c) => (
                    <span key={c} className="pd-chip" style={{ marginRight: 4 }}>
                      {c}
                    </span>
                  ))}
                  {!(p.active_role_codes && p.active_role_codes.length) ? <span className="pd-sub">—</span> : null}
                </td>
                <td>
                  <span className={`pd-pill ${lifecyclePillClass(p.status)}`}>{lifecycleLabel(p.status)}</span>
                </td>
                <td className="pd-sub">{p.email || "—"}</td>
                <td className="pd-sub">{p.phone || "—"}</td>
                <td className="pd-sub">{p.city || "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
