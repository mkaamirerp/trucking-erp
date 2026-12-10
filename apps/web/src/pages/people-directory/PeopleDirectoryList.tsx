import { useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useScreenState, useScrollMemory } from "../../lib/screenState";
import { PEOPLE_DIR } from "./constants";
import { lifecycleLabel, lifecyclePillClass, personDisplayName, personTypeLabel } from "./peopleDirectoryUtils";
import { usePeopleDirectoryList } from "./usePeopleDirectoryList";
import { usePeopleDirectorySearch } from "./PeopleDirectorySearchContext";
import type { PeopleListItem } from "../../api";

type SortKey = "emp" | "name" | "status";

function comparePeople(a: PeopleListItem, b: PeopleListItem, key: SortKey, dir: number): number {
  const mul = dir;
  if (key === "emp") {
    const ae = a.employee_number ?? Number.MAX_SAFE_INTEGER;
    const be = b.employee_number ?? Number.MAX_SAFE_INTEGER;
    return (ae - be) * mul;
  }
  if (key === "name") {
    return personDisplayName(a).localeCompare(personDisplayName(b)) * mul;
  }
  return String(a.status || "").localeCompare(String(b.status || "")) * mul;
}

export default function PeopleDirectoryList() {
  const navigate = useNavigate();
  const { query, setQuery } = usePeopleDirectorySearch();
  const {
    filteredItems,
    loading,
    error,
    load,
    roleFilter,
    setRoleFilter,
    onboardingFilter,
    setOnboardingFilter,
    statusFilter,
    setStatusFilter,
    includeDisabled,
    setIncludeDisabled,
    discoveredRoleCodes,
    roleFilterAll,
    roleFilterNone,
    onboardingFilterAll,
    onboardingFilterNone,
  } = usePeopleDirectoryList();

  const [sort, setSort] = useScreenState<SortKey>("people.sort", "name");
  const [dir, setDir] = useScreenState("people.sortDir", 1);
  const tableRef = useRef<HTMLDivElement>(null);
  useScrollMemory("people.list", tableRef, !loading);
  const [selected, setSelected] = useState<Set<number>>(new Set());

  const sorted = useMemo(
    () => [...filteredItems].sort((a, b) => comparePeople(a, b, sort, dir)),
    [filteredItems, sort, dir],
  );

  const allSelected = sorted.length > 0 && sorted.every((p) => selected.has(p.id));
  const toggleAll = () => {
    if (allSelected) setSelected(new Set());
    else setSelected(new Set(sorted.map((p) => p.id)));
  };

  const toggleSort = (key: SortKey) => {
    if (sort === key) setDir((d) => -d);
    else {
      setSort(key);
      setDir(1);
    }
  };

  const sortMark = (key: SortKey) => (sort === key ? (dir > 0 ? " ▲" : " ▼") : "");

  const anyFilter =
    query.trim() !== "" ||
    roleFilter !== roleFilterAll ||
    statusFilter !== "" ||
    onboardingFilter !== onboardingFilterAll;

  return (
    <>
      <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", gap: 12, alignItems: "flex-end" }}>
        <div>
          <div className="pd-eyebrow">Manage / Directory</div>
          <h1 className="pd-title">All people</h1>
          <p className="pd-sub">
            {loading ? "Loading…" : `${sorted.length} shown`} · one person, one profile
          </p>
        </div>
        <button type="button" className="pd-btn" onClick={() => navigate(PEOPLE_DIR.newHires)}>
          New hires
        </button>
      </div>

      <div className="pd-filters">
        <input
          placeholder="Filter by name, Employee ID, email, phone"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          aria-label="Filter directory"
          style={{ flex: 1, minWidth: 200 }}
        />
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
        <select
          value={onboardingFilter}
          onChange={(e) => setOnboardingFilter(e.target.value)}
          aria-label="Application"
        >
          <option value={onboardingFilterAll}>Any application</option>
          <option value={onboardingFilterNone}>No application</option>
          <option value="SUBMITTED">Submitted</option>
          <option value="APPROVED">Approved</option>
          <option value="DRAFT">Draft</option>
        </select>
        <select disabled title="Not available yet" aria-label="Login">
          <option>Any login</option>
        </select>
        <select disabled title="Not available yet" aria-label="Type">
          <option>Any type</option>
        </select>
        <label style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 12, color: "var(--pd-muted)" }}>
          <input type="checkbox" checked={includeDisabled} onChange={(e) => setIncludeDisabled(e.target.checked)} />
          Include disabled
        </label>
        {anyFilter ? (
          <button
            type="button"
            className="pd-btn"
            onClick={() => {
              setQuery("");
              setRoleFilter(roleFilterAll);
              setStatusFilter("");
              setOnboardingFilter(onboardingFilterAll);
            }}
          >
            Clear filters
          </button>
        ) : null}
        <button type="button" className="pd-btn" onClick={() => void load()}>
          Refresh
        </button>
      </div>

      {error ? (
        <div className="pd-note" style={{ borderColor: "var(--pd-bad)" }}>
          {error}
        </div>
      ) : null}

      {selected.size > 0 ? (
        <div className="pd-selbar">
          <b>{selected.size} selected</b>
          <button type="button" className="pd-btn" disabled title="Not available yet">
            Request documents
          </button>
          <select className="pd-btn" disabled title="Not available yet" aria-label="Add to group">
            <option>Add to group…</option>
          </select>
          <button type="button" className="pd-btn" disabled title="Not available yet">
            Send login invites
          </button>
          <button type="button" className="pd-btn" onClick={() => setSelected(new Set())}>
            Clear selection
          </button>
        </div>
      ) : null}

      <div className="pd-tablewrap" ref={tableRef}>
        <table className="pd-table">
          <thead>
            <tr>
              <th>
                <input type="checkbox" aria-label="Select all" checked={allSelected} onChange={toggleAll} />
              </th>
              <th className="pd-sort">
                <button type="button" onClick={() => toggleSort("emp")}>
                  Employee ID{sortMark("emp")}
                </button>
              </th>
              <th className="pd-sort">
                <button type="button" onClick={() => toggleSort("name")}>
                  Name{sortMark("name")}
                </button>
              </th>
              <th>Job roles</th>
              <th>Type</th>
              <th className="pd-sort">
                <button type="button" onClick={() => toggleSort("status")}>
                  Status{sortMark("status")}
                </button>
              </th>
              <th>Login</th>
              <th>Access policy</th>
              <th>Last sign-in</th>
            </tr>
          </thead>
          <tbody>
            {!loading && sorted.length === 0 ? (
              <tr>
                <td colSpan={9} className="pd-sub">
                  No people match.
                </td>
              </tr>
            ) : null}
            {sorted.map((p) => (
              <tr
                key={p.id}
                className={selected.has(p.id) ? "pd-sel" : undefined}
                onClick={() => navigate(PEOPLE_DIR.person(p.id))}
                onKeyDown={(e) => e.key === "Enter" && navigate(PEOPLE_DIR.person(p.id))}
                tabIndex={0}
              >
                <td onClick={(e) => e.stopPropagation()}>
                  <input
                    type="checkbox"
                    aria-label={`Select ${personDisplayName(p)}`}
                    checked={selected.has(p.id)}
                    onChange={() =>
                      setSelected((s) => {
                        const n = new Set(s);
                        if (n.has(p.id)) n.delete(p.id);
                        else n.add(p.id);
                        return n;
                      })
                    }
                  />
                </td>
                <td style={{ fontFamily: "var(--pd-mono)" }}>{p.employee_id ?? "—"}</td>
                <td>
                  <b style={{ fontWeight: 600 }}>{personDisplayName(p)}</b>
                  <div className="pd-sub">{p.email || "—"}</div>
                </td>
                <td>
                  {p.is_owner ? (
                    <span className="pd-chip" style={{ marginRight: 4 }}>
                      Owner
                    </span>
                  ) : null}
                  {(p.active_role_codes ?? []).map((c) => (
                    <span key={c} className="pd-chip" style={{ marginRight: 4 }}>
                      {c}
                    </span>
                  ))}
                  {!p.is_owner && !(p.active_role_codes && p.active_role_codes.length) ? (
                    <span className="pd-sub">—</span>
                  ) : null}
                </td>
                <td>{personTypeLabel(p.employment_relationship_type)}</td>
                <td>
                  <span className={`pd-pill ${lifecyclePillClass(p.status)}`}>{lifecycleLabel(p.status)}</span>
                </td>
                <td className="pd-sub">—</td>
                <td className="pd-sub">—</td>
                <td className="pd-sub">—</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
