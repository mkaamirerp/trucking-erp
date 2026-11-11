import { useEffect, useMemo, useState } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { OPS } from "../../routes";
import { PEOPLE_DIR } from "./constants";
import { PeopleDirectorySearchProvider, usePeopleDirectorySearch } from "./PeopleDirectorySearchContext";
import "./people-directory.css";

function matchPersonRoute(pathname: string): { personId: number } | null {
  const base = OPS.PEOPLE.replace(/\/$/, "");
  const rest = pathname.replace(base, "").replace(/^\//, "");
  const parts = rest.split("/").filter(Boolean);
  if (parts.length === 0) return null;
  const reserved = new Set([
    "directory",
    "new-hires",
    "groups",
    "roles",
    "terminated",
    "audit",
    "sign-ins",
    "legacy",
    "overview",
  ]);
  if (reserved.has(parts[0])) return null;
  const id = Number(parts[0]);
  if (!Number.isFinite(id)) return null;
  return { personId: id };
}

function ShellInner() {
  const location = useLocation();
  const navigate = useNavigate();
  const { query, setQuery } = usePeopleDirectorySearch();
  const [railOpen, setRailOpen] = useState(false);
  const personMatch = matchPersonRoute(location.pathname);

  const crumbs = useMemo(() => {
    const p = location.pathname.replace(OPS.PEOPLE, "").replace(/^\//, "");
    if (!p) return [{ label: "Directory", to: null }, { label: "Overview", to: null }];
    if (p === "directory") return [{ label: "Directory", to: PEOPLE_DIR.overview }, { label: "All people", to: null }];
    if (p === "new-hires") return [{ label: "Directory", to: PEOPLE_DIR.overview }, { label: "New hires", to: null }];
    if (p === "terminated") return [{ label: "Directory", to: PEOPLE_DIR.overview }, { label: "Employment ended", to: null }];
    if (personMatch) {
      return [
        { label: "All people", to: PEOPLE_DIR.directory },
        { label: `Person #${personMatch.personId}`, to: PEOPLE_DIR.person(personMatch.personId) },
      ];
    }
    const label = p.replace(/-/g, " ");
    return [{ label: "Directory", to: PEOPLE_DIR.overview }, { label: label, to: null }];
  }, [location.pathname, personMatch]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "/" && !(e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement)) {
        e.preventDefault();
        document.getElementById("pd-global-search")?.focus();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  useEffect(() => {
    setRailOpen(false);
  }, [location.pathname]);

  const onSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    navigate(PEOPLE_DIR.directory);
  };

  return (
    <div className="people-directory">
      <div className="pd-app">
        <header className="pd-head">
          <div className="pd-brand">
            <b>
              TruckERP <span style={{ color: "var(--pd-accent)" }}>Directory</span>
            </b>
            <div className="pd-workspace">People · universal directory</div>
          </div>
          <div className="pd-top">
            <button type="button" className="pd-btn pd-menu-btn" aria-label="Open menu" onClick={() => setRailOpen((v) => !v)}>
              Menu
            </button>
            <div className="pd-crumbs">
              {crumbs.map((c, i) => (
                <span key={`${c.label}-${i}`} style={{ display: "flex", alignItems: "center", gap: 6 }}>
                  {i > 0 ? <span aria-hidden="true">›</span> : null}
                  {c.to ? (
                    <Link to={c.to} className="pd-link">
                      {c.label}
                    </Link>
                  ) : (
                    <span>{c.label}</span>
                  )}
                </span>
              ))}
            </div>
            <form className="pd-searchbox" onSubmit={onSearchSubmit}>
              <label htmlFor="pd-global-search">
                <span aria-hidden="true">⌕</span>
                <input
                  id="pd-global-search"
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  placeholder="Search name, Employee ID, email, phone"
                  autoComplete="off"
                />
                <kbd style={{ fontSize: 11, opacity: 0.7 }}>/</kbd>
              </label>
            </form>
          </div>
        </header>
        <div className="pd-body">
        <nav className={`pd-rail${railOpen ? " pd-open" : ""}`} aria-label="Directory">
          <NavLink to={PEOPLE_DIR.overview} end className={({ isActive }) => (isActive ? "pd-active" : undefined)}>
            Overview
          </NavLink>
          <div className="pd-grp">Manage</div>
          <NavLink to={PEOPLE_DIR.directory} className={({ isActive }) => (isActive ? "pd-active" : undefined)}>
            All people
          </NavLink>
          <NavLink to={PEOPLE_DIR.newHires} className={({ isActive }) => (isActive ? "pd-active" : undefined)}>
            New hires
          </NavLink>
          <NavLink to={PEOPLE_DIR.groups} className={({ isActive }) => (isActive ? "pd-active" : undefined)}>
            Groups
          </NavLink>
          <NavLink to={PEOPLE_DIR.roles} className={({ isActive }) => (isActive ? "pd-active" : undefined)}>
            Roles &amp; access
          </NavLink>
          <NavLink to={PEOPLE_DIR.terminated} className={({ isActive }) => (isActive ? "pd-active" : undefined)}>
            Employment ended
          </NavLink>
          <div className="pd-grp">Monitor</div>
          <NavLink to={PEOPLE_DIR.audit} className={({ isActive }) => (isActive ? "pd-active" : undefined)}>
            Audit log
          </NavLink>
          <NavLink to={PEOPLE_DIR.signIns} className={({ isActive }) => (isActive ? "pd-active" : undefined)}>
            Sign-in log
          </NavLink>
          <div className="pd-grp">Until parity verified</div>
          <NavLink to={PEOPLE_DIR.legacy} className={({ isActive }) => (isActive ? "pd-active" : undefined)}>
            Classic people UI
          </NavLink>
        </nav>
        <div className="pd-main">
          <div className="pd-content">
            <Outlet />
          </div>
        </div>
        </div>
      </div>
    </div>
  );
}

export default function PeopleDirectoryShell() {
  return (
    <PeopleDirectorySearchProvider>
      <ShellInner />
    </PeopleDirectorySearchProvider>
  );
}
