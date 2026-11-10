import { useCallback, useEffect, useMemo, useState, type ReactNode } from "react";
import { Link, Route, Routes, useNavigate, useParams } from "react-router-dom";
import {
  disablePersonWorkspace,
  getPersonWorkspaceDetail,
  listPeopleForWorkspace,
  listPersonWorkspaceAuditLog,
  patchPersonDriverProfile,
  patchPersonWorkspaceCore,
  reactivatePersonWorkspace,
  suspendPersonWorkspace,
  type PeopleAuditLogEntry,
  type PeopleDetail,
  type PeopleListItem,
  type PeopleStatus,
} from "../api";
import DriverCompensationSetupAdminPanel from "../components/DriverCompensationSetupAdminPanel";
import DriverPersonExtensionAdminPanel from "../components/DriverPersonExtensionAdminPanel";
import PeopleDocumentsPanel from "../components/PeopleDocumentsPanel";
import PeopleHireApplicationPanel from "../components/PeopleHireApplicationPanel";
import PeoplePersonAccountSections from "../components/PeoplePersonAccountSections";
import { OPS } from "../routes";
import PeopleDirectoryRoutes from "./people-directory/PeopleDirectoryRoutes";
import { showPersonDirectoryTab } from "./people-directory/personTabVisibility";
import { PEOPLE_DIR, type PersonTabId } from "./people-directory/constants";
import PersonComplianceChecklist from "./people-directory/PersonComplianceChecklist";

const C = {
  bg: "var(--trk-bg)",
  card: "var(--trk-surface)",
  border: "var(--trk-border)",
  text: "var(--trk-text)",
  muted: "var(--trk-text-muted)",
  accent: "var(--trk-heading)",
};

function fmt(v: string | null | undefined) {
  if (v == null || v === "") return "—";
  return v;
}

function peopleListOnboardingStatusStyle(status: string): { border: string; color: string } | undefined {
  const u = status.trim().toUpperCase();
  if (u === "REJECTED") return { border: "rgba(244, 63, 94, 0.35)", color: "#fda4af" };
  if (u === "APPROVED") return { border: "rgba(34, 197, 94, 0.35)", color: "#86efac" };
  if (u === "SUBMITTED") return { border: "rgba(245, 158, 11, 0.35)", color: "#fcd34d" };
  if (u === "DRAFT") return { border: `${C.border}`, color: C.muted };
  return undefined;
}

function PeopleListOnboardingStatusCell({ p }: { p: PeopleListItem }) {
  const la = p.latest_application;
  if (!la) {
    return <span className="text-[11px] text-[var(--trk-text-muted)]">No application</span>;
  }
  const st = la.status || "—";
  const accent = peopleListOnboardingStatusStyle(st);
  return (
    <div className="max-w-[200px] space-y-1">
      <span
        className="inline-block rounded px-1.5 py-0.5 font-mono text-[10px] uppercase tracking-wide"
        style={{
          border: `1px solid ${accent?.border ?? C.border}`,
          color: accent?.color ?? C.text,
          background: accent ? `${accent.color}12` : "transparent",
        }}
      >
        {st}
      </span>
      <div className="font-mono text-[10px] leading-tight text-[var(--trk-text-muted)]">
        {la.current_workflow_lane ? <span className="block">Lane: {la.current_workflow_lane}</span> : null}
        {la.setup_status ? <span className="block">Setup: {la.setup_status}</span> : null}
      </div>
    </div>
  );
}

function PeopleListActiveRolesCell({ p }: { p: PeopleListItem }) {
  const codes = p.active_role_codes ?? [];
  const primary = p.primary_role_code ?? null;
  if (codes.length === 0) {
    return <span className="text-[11px] text-[var(--trk-text-muted)]">No active role</span>;
  }
  return (
    <div className="flex max-w-[220px] flex-wrap gap-1">
      {codes.map((code) => {
        const isPrimary = primary != null && primary !== "" && code === primary;
        return (
          <span
            key={code}
            className="rounded px-1.5 py-0.5 font-mono text-[10px] uppercase tracking-wide"
            style={{
              border: `1px solid ${isPrimary ? C.accent : C.border}`,
              color: isPrimary ? C.accent : C.muted,
              background: isPrimary ? `${C.accent}14` : "transparent",
            }}
            title={isPrimary ? "Primary role (active)" : undefined}
          >
            {code}
          </span>
        );
      })}
    </div>
  );
}

function FormField({ label, children }: { label: string; children: ReactNode }) {
  return (
    <label className="block">
      <span className="mb-1 block text-xs font-medium" style={{ color: C.muted }}>
        {label}
      </span>
      {children}
    </label>
  );
}

/** Client-only list filter sentinel (not a real role code). */
const PEOPLE_LIST_ROLE_FILTER_NONE = "__none_active__";
const PEOPLE_LIST_ROLE_FILTER_ALL = "";

/** Client-only: no linked latest application on list payload. */
const PEOPLE_LIST_ONBOARDING_FILTER_NONE = "__no_application__";
const PEOPLE_LIST_ONBOARDING_FILTER_ALL = "";

function peopleStatusBadgeStyle(status: PeopleStatus | string): { border: string; color: string } {
  const u = String(status || "").toUpperCase();
  if (u === "DISABLED") return { border: "rgba(244, 63, 94, 0.35)", color: "#fda4af" };
  if (u === "SUSPENDED") return { border: "rgba(245, 158, 11, 0.45)", color: "#fcd34d" };
  return { border: "rgba(34, 197, 94, 0.35)", color: "#86efac" };
}

function PeopleListView() {
  const [items, setItems] = useState<PeopleListItem[]>([]);
  const [q, setQ] = useState("");
  const [roleFilter, setRoleFilter] = useState<string>(PEOPLE_LIST_ROLE_FILTER_ALL);
  const [onboardingFilter, setOnboardingFilter] = useState<string>(PEOPLE_LIST_ONBOARDING_FILTER_ALL);
  const [includeDisabled, setIncludeDisabled] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await listPeopleForWorkspace({
        q: q.trim() || undefined,
        limit: 200,
        offset: 0,
        include_disabled: includeDisabled,
      });
      setItems(data);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed to load people.");
    } finally {
      setLoading(false);
    }
  }, [q, includeDisabled]);

  useEffect(() => {
    void load();
  }, [load]);

  const discoveredRoleCodes = useMemo(() => {
    const s = new Set<string>();
    for (const p of items) {
      for (const c of p.active_role_codes ?? []) {
        const t = (c || "").trim();
        if (t) s.add(t);
      }
    }
    return Array.from(s).sort((a, b) => a.localeCompare(b));
  }, [items]);

  const hasAnyoneWithoutActiveRole = useMemo(
    () => items.some((p) => !(p.active_role_codes && p.active_role_codes.length > 0)),
    [items]
  );

  const discoveredApplicationStatuses = useMemo(() => {
    const s = new Set<string>();
    for (const p of items) {
      const st = p.latest_application?.status;
      const t = (st || "").trim();
      if (t) s.add(t);
    }
    return Array.from(s).sort((a, b) => a.localeCompare(b));
  }, [items]);

  const hasAnyoneWithoutApplication = useMemo(() => items.some((p) => !p.latest_application), [items]);

  useEffect(() => {
    if (roleFilter === PEOPLE_LIST_ROLE_FILTER_ALL || roleFilter === PEOPLE_LIST_ROLE_FILTER_NONE) return;
    if (!discoveredRoleCodes.includes(roleFilter)) {
      setRoleFilter(PEOPLE_LIST_ROLE_FILTER_ALL);
    }
  }, [discoveredRoleCodes, roleFilter]);

  useEffect(() => {
    if (roleFilter === PEOPLE_LIST_ROLE_FILTER_NONE && !hasAnyoneWithoutActiveRole) {
      setRoleFilter(PEOPLE_LIST_ROLE_FILTER_ALL);
    }
  }, [hasAnyoneWithoutActiveRole, roleFilter]);

  useEffect(() => {
    if (
      onboardingFilter !== PEOPLE_LIST_ONBOARDING_FILTER_ALL &&
      onboardingFilter !== PEOPLE_LIST_ONBOARDING_FILTER_NONE &&
      !discoveredApplicationStatuses.includes(onboardingFilter)
    ) {
      setOnboardingFilter(PEOPLE_LIST_ONBOARDING_FILTER_ALL);
    }
  }, [discoveredApplicationStatuses, onboardingFilter]);

  useEffect(() => {
    if (onboardingFilter === PEOPLE_LIST_ONBOARDING_FILTER_NONE && !hasAnyoneWithoutApplication) {
      setOnboardingFilter(PEOPLE_LIST_ONBOARDING_FILTER_ALL);
    }
  }, [hasAnyoneWithoutApplication, onboardingFilter]);

  const roleFilteredItems = useMemo(() => {
    if (roleFilter === PEOPLE_LIST_ROLE_FILTER_ALL) return items;
    if (roleFilter === PEOPLE_LIST_ROLE_FILTER_NONE) {
      return items.filter((p) => !(p.active_role_codes && p.active_role_codes.length > 0));
    }
    return items.filter((p) => (p.active_role_codes ?? []).includes(roleFilter));
  }, [items, roleFilter]);

  const filteredItems = useMemo(() => {
    if (onboardingFilter === PEOPLE_LIST_ONBOARDING_FILTER_ALL) return roleFilteredItems;
    if (onboardingFilter === PEOPLE_LIST_ONBOARDING_FILTER_NONE) {
      return roleFilteredItems.filter((p) => !p.latest_application);
    }
    return roleFilteredItems.filter((p) => p.latest_application?.status === onboardingFilter);
  }, [roleFilteredItems, onboardingFilter]);

  const emptyMessage = useMemo(() => {
    if (loading) return "";
    if (items.length === 0) return "No people match your search.";
    if (filteredItems.length === 0) return "No people match the selected filters.";
    return "";
  }, [loading, items.length, filteredItems.length]);

  return (
    <div className="min-h-screen overflow-x-hidden text-[var(--trk-text)]" style={{ background: C.bg, margin: -24 }}>
      <div className="relative px-8 py-8">
        <div className="mb-8 flex flex-wrap items-end justify-between gap-4">
          <div>
            <div
              className="mb-2 font-mono text-[11px] uppercase tracking-[0.18em] text-[var(--trk-heading)]"
              style={{ color: C.accent }}
            >
              Operations
            </div>
            <h1 className="font-['Barlow_Condensed',sans-serif] text-4xl font-extrabold tracking-tight" style={{ color: C.text }}>
              People
            </h1>
            <p className="mt-2 max-w-xl text-sm" style={{ color: C.muted }}>
              Maintained person records after onboarding. Edit core contact and address here; driver classification and pay use linked
              workspaces.
            </p>
          </div>
        </div>

        <div className="mb-6 flex flex-wrap items-end gap-3">
          <input
            type="search"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && void load()}
            placeholder="Search name, email, phone…"
            className="min-w-[240px] max-w-md flex-1 rounded-lg border px-4 py-2.5 text-sm outline-none"
            style={{ borderColor: C.border, background: C.card, color: C.text }}
          />
          <button
            type="button"
            onClick={() => void load()}
            className="rounded-lg px-5 py-2.5 text-sm font-semibold text-[var(--trk-bg)]"
            style={{ background: C.accent }}
          >
            Search
          </button>
          <label
            className="mb-0.5 flex cursor-pointer items-center gap-2 self-end rounded-lg border px-3 py-2.5 text-xs"
            style={{ borderColor: C.border, background: C.card, color: C.muted }}
          >
            <input
              type="checkbox"
              checked={includeDisabled}
              onChange={(e) => setIncludeDisabled(e.target.checked)}
              className="rounded border"
              style={{ borderColor: C.border }}
            />
            Include disabled (hidden by default)
          </label>
          <label className="flex shrink-0 flex-col gap-1">
            <span className="font-mono text-[10px] uppercase tracking-wide" style={{ color: C.muted }}>
              Role
            </span>
            <select
              value={roleFilter}
              onChange={(e) => setRoleFilter(e.target.value)}
              disabled={loading}
              className="min-w-[10rem] max-w-[14rem] cursor-pointer rounded-lg border px-3 py-2 text-xs outline-none disabled:cursor-not-allowed disabled:opacity-50"
              style={{ borderColor: C.border, background: C.card, color: C.text }}
              aria-label="Filter people by active role"
            >
              <option value={PEOPLE_LIST_ROLE_FILTER_ALL}>All roles</option>
              {hasAnyoneWithoutActiveRole ? (
                <option value={PEOPLE_LIST_ROLE_FILTER_NONE}>No active role</option>
              ) : null}
              {discoveredRoleCodes.map((code) => (
                <option key={code} value={code}>
                  {code}
                </option>
              ))}
            </select>
          </label>
          <label className="flex shrink-0 flex-col gap-1">
            <span className="font-mono text-[10px] uppercase tracking-wide" style={{ color: C.muted }}>
              Onboarding
            </span>
            <select
              value={onboardingFilter}
              onChange={(e) => setOnboardingFilter(e.target.value)}
              disabled={loading}
              className="min-w-[9rem] max-w-[12rem] cursor-pointer rounded-lg border px-3 py-2 text-xs outline-none disabled:cursor-not-allowed disabled:opacity-50"
              style={{ borderColor: C.border, background: C.card, color: C.text }}
              aria-label="Filter people by latest application status"
            >
              <option value={PEOPLE_LIST_ONBOARDING_FILTER_ALL}>All statuses</option>
              {hasAnyoneWithoutApplication ? (
                <option value={PEOPLE_LIST_ONBOARDING_FILTER_NONE}>No application</option>
              ) : null}
              {discoveredApplicationStatuses.map((st) => (
                <option key={st} value={st}>
                  {st}
                </option>
              ))}
            </select>
          </label>
        </div>

        {error && (
          <div className="mb-4 rounded-lg border border-rose-500/30 bg-rose-500/10 px-4 py-3 text-sm text-rose-200">{error}</div>
        )}

        <div className="overflow-hidden rounded-2xl border" style={{ borderColor: C.border, background: C.card }}>
          <table className="w-full border-collapse text-left text-sm">
            <thead>
              <tr className="border-b" style={{ borderColor: C.border }}>
                <th className="px-4 py-3 font-mono text-[11px] uppercase tracking-wider" style={{ color: C.muted }}>
                  Name
                </th>
                <th className="px-4 py-3 font-mono text-[11px] uppercase tracking-wider" style={{ color: C.muted }}>
                  Employee ID
                </th>
                <th className="px-4 py-3 font-mono text-[11px] uppercase tracking-wider" style={{ color: C.muted }}>
                  Email
                </th>
                <th className="px-4 py-3 font-mono text-[11px] uppercase tracking-wider" style={{ color: C.muted }}>
                  Phone
                </th>
                <th className="px-4 py-3 font-mono text-[11px] uppercase tracking-wider" style={{ color: C.muted }}>
                  Location
                </th>
                <th className="px-4 py-3 font-mono text-[11px] uppercase tracking-wider" style={{ color: C.muted }}>
                  Roles
                </th>
                <th className="px-4 py-3 font-mono text-[11px] uppercase tracking-wider" style={{ color: C.muted }}>
                  Onboarding
                </th>
                <th className="px-4 py-3 font-mono text-[11px] uppercase tracking-wider" style={{ color: C.muted }}>
                  Status
                </th>
              </tr>
            </thead>
            <tbody>
              {loading && (
                <tr>
                  <td colSpan={8} className="px-4 py-8 text-center" style={{ color: C.muted }}>
                    Loading…
                  </td>
                </tr>
              )}
              {!loading &&
                filteredItems.map((p) => {
                  const st = peopleStatusBadgeStyle(p.status);
                  return (
                  <tr key={p.id} className="border-b transition hover:bg-[var(--trk-surface)]" style={{ borderColor: C.border }}>
                    <td className="px-4 py-3">
                      <Link className="font-medium hover:underline" style={{ color: C.accent }} to={OPS.PEOPLE_DETAIL(p.id)}>
                        {[p.first_name, p.last_name].filter(Boolean).join(" ") || `Person #${p.id}`}
                      </Link>
                    </td>
                    <td className="px-4 py-3 font-mono text-xs" style={{ color: C.muted }}>
                      {p.employee_number != null ? p.employee_number : "—"}
                    </td>
                    <td className="px-4 py-3 font-mono text-xs" style={{ color: C.muted }}>
                      {fmt(p.email)}
                    </td>
                    <td className="px-4 py-3 font-mono text-xs" style={{ color: C.muted }}>
                      {fmt(p.phone)}
                    </td>
                    <td className="px-4 py-3 text-xs" style={{ color: C.muted }}>
                      {[p.city, p.region].filter(Boolean).join(", ") || "—"}
                    </td>
                    <td className="px-4 py-3 align-top">
                      <PeopleListActiveRolesCell p={p} />
                    </td>
                    <td className="px-4 py-3 align-top">
                      <PeopleListOnboardingStatusCell p={p} />
                    </td>
                    <td className="px-4 py-3 text-xs">
                      <span
                        className="inline-block rounded px-1.5 py-0.5 font-mono text-[10px] uppercase tracking-wide"
                        style={{
                          border: `1px solid ${st.border}`,
                          color: st.color,
                          background: `${st.color}12`,
                        }}
                      >
                        {p.status || "ACTIVE"}
                      </span>
                    </td>
                  </tr>
                  );
                })}
              {!loading && emptyMessage && (
                <tr>
                  <td colSpan={8} className="px-4 py-8 text-center" style={{ color: C.muted }}>
                    {emptyMessage}
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

type FormState = {
  first_name: string;
  last_name: string;
  middle_name: string;
  date_of_birth: string;
  sex: string;
  height: string;
  phone: string;
  mobile_phone: string;
  home_phone: string;
  work_phone: string;
  email: string;
  street_address: string;
  city: string;
  region: string;
  postal_code: string;
  zip_code: string;
  country: string;
  emergency_contact_name: string;
  emergency_contact_relationship: string;
  emergency_contact_phone: string;
  nationality: string;
  tax_id_last4: string;
  tax_id_type: string;
  tax_id_country: string;
  driver_license_number: string;
  license_region: string;
  license_issuing_country: string;
  license_issue_date: string;
  license_expiry: string;
  cdl_class: string;
  endorsements: string;
  restrictions: string;
  conditions: string;
  dot_medical_card_expiry: string;
  years_experience: string;
  total_miles: string;
  equipment_types: string;
  accidents_last_3_years: string;
  violations_last_3_years: string;
  employment_relationship_type: string;
  driver_operating_subtype: string;
  is_team_driver: boolean;
  team_role_type: string;
  provides_own_truck: boolean;
  provides_own_trailer: boolean;
  equipment_contribution_type: string;
  insurance_commercial_approved: boolean;
  hire_date: string;
  termination_date: string;
  agree_info_accurate: boolean;
  agree_background_check: boolean;
  agree_dot_compliance: boolean;
  notes: string;
};

type PeopleJobEntry = {
  company_name: string;
  position_title: string;
  start_date: string;
  end_date: string;
  reason_for_leaving: string;
  supervisor_name: string;
  supervisor_phone: string;
  equipment_operated: string;
  city_state: string;
  subject_to_fmcsa: string;
};

type PeopleRefEntry = {
  full_name: string;
  relationship: string;
  company: string;
  phone: string;
  email: string;
  known_duration: string;
};

const EMPTY_PEOPLE_JOB: PeopleJobEntry = {
  company_name: "",
  position_title: "",
  start_date: "",
  end_date: "",
  reason_for_leaving: "",
  supervisor_name: "",
  supervisor_phone: "",
  equipment_operated: "",
  city_state: "",
  subject_to_fmcsa: "",
};

const EMPTY_PEOPLE_REF: PeopleRefEntry = {
  full_name: "",
  relationship: "",
  company: "",
  phone: "",
  email: "",
  known_duration: "",
};

function jobRowHasContent(j: PeopleJobEntry): boolean {
  return Object.values(j).some((v) => (v || "").trim().length > 0);
}

function refRowHasContent(r: PeopleRefEntry): boolean {
  return Object.values(r).some((v) => (v || "").trim().length > 0);
}

function parseJobsFromDetail(d: PeopleDetail): PeopleJobEntry[] {
  const raw = d.employment_history;
  if (!Array.isArray(raw) || raw.length === 0) {
    return [{ ...EMPTY_PEOPLE_JOB }];
  }
  const rows = raw.map((row) => {
    const o = row as Record<string, unknown>;
    return {
      company_name: String(o.company_name ?? ""),
      position_title: String(o.position_title ?? ""),
      start_date: String(o.start_date ?? ""),
      end_date: String(o.end_date ?? ""),
      reason_for_leaving: String(o.reason_for_leaving ?? ""),
      supervisor_name: String(o.supervisor_name ?? ""),
      supervisor_phone: String(o.supervisor_phone ?? ""),
      equipment_operated: String(o.equipment_operated ?? ""),
      city_state: String(o.city_state ?? ""),
      subject_to_fmcsa: String(o.subject_to_fmcsa ?? ""),
    };
  });
  const filled = rows.filter(jobRowHasContent);
  return filled.length ? filled : [{ ...EMPTY_PEOPLE_JOB }];
}

function parseRefsFromDetail(d: PeopleDetail): PeopleRefEntry[] {
  const raw = d.personal_references;
  if (!Array.isArray(raw) || raw.length === 0) {
    return [{ ...EMPTY_PEOPLE_REF }, { ...EMPTY_PEOPLE_REF }];
  }
  const rows = raw.map((row) => {
    const o = row as Record<string, unknown>;
    return {
      full_name: String(o.full_name ?? ""),
      relationship: String(o.relationship ?? ""),
      company: String(o.company ?? ""),
      phone: String(o.phone ?? ""),
      email: String(o.email ?? ""),
      known_duration: String(o.known_duration ?? ""),
    };
  });
  const filled = rows.filter(refRowHasContent);
  return filled.length ? filled : [{ ...EMPTY_PEOPLE_REF }, { ...EMPTY_PEOPLE_REF }];
}

function fmtFmcsa(value: string): string {
  const v = (value || "").trim().toLowerCase();
  if (!v) return "—";
  if (v === "yes" || v === "true" || v === "1") return "Yes";
  if (v === "no" || v === "false" || v === "0") return "No";
  return value;
}

function jobsPayloadForPatch(jobs: PeopleJobEntry[]): Record<string, string | null>[] {
  return jobs
    .filter(jobRowHasContent)
    .slice(0, 5)
    .map((j) => ({
      company_name: j.company_name.trim() || null,
      position_title: j.position_title.trim() || null,
      start_date: j.start_date.trim() || null,
      end_date: j.end_date.trim() || null,
      reason_for_leaving: j.reason_for_leaving.trim() || null,
      supervisor_name: j.supervisor_name.trim() || null,
      supervisor_phone: j.supervisor_phone.trim() || null,
      equipment_operated: j.equipment_operated.trim() || null,
      city_state: j.city_state.trim() || null,
      subject_to_fmcsa: j.subject_to_fmcsa.trim() || null,
    }));
}

function refsPayloadForPatch(refs: PeopleRefEntry[]): Record<string, string | null>[] {
  return refs
    .filter(refRowHasContent)
    .slice(0, 10)
    .map((r) => ({
      full_name: r.full_name.trim() || null,
      relationship: r.relationship.trim() || null,
      company: r.company.trim() || null,
      phone: r.phone.trim() || null,
      email: r.email.trim() || null,
      known_duration: r.known_duration.trim() || null,
    }));
}

function detailToForm(d: PeopleDetail): FormState {
  return {
    first_name: d.first_name ?? "",
    last_name: d.last_name ?? "",
    middle_name: d.middle_name ?? "",
    date_of_birth: d.date_of_birth?.slice(0, 10) ?? "",
    sex: d.sex ?? "",
    height: d.height ?? "",
    phone: d.phone ?? "",
    mobile_phone: d.mobile_phone ?? "",
    home_phone: d.home_phone ?? "",
    work_phone: d.work_phone ?? "",
    email: d.email ?? "",
    street_address: d.street_address ?? "",
    city: d.city ?? "",
    region: d.region ?? "",
    postal_code: d.postal_code ?? "",
    zip_code: d.zip_code ?? "",
    country: d.country ?? "",
    emergency_contact_name: d.emergency_contact_name ?? "",
    emergency_contact_relationship: d.emergency_contact_relationship ?? "",
    emergency_contact_phone: d.emergency_contact_phone ?? "",
    nationality: d.nationality ?? "",
    tax_id_last4: d.tax_id_last4 ?? "",
    tax_id_type: d.tax_id_type ?? "",
    tax_id_country: d.tax_id_country ?? "",
    driver_license_number: d.driver_license_number ?? "",
    license_region: d.license_region ?? "",
    license_issuing_country: d.license_issuing_country ?? "",
    license_issue_date: d.license_issue_date?.slice(0, 10) ?? "",
    license_expiry: d.license_expiry?.slice(0, 10) ?? "",
    cdl_class: d.cdl_class ?? "",
    endorsements: d.endorsements ?? "",
    restrictions: d.restrictions ?? "",
    conditions: d.conditions ?? "",
    dot_medical_card_expiry: d.dot_medical_card_expiry?.slice(0, 10) ?? "",
    years_experience: d.years_experience ?? "",
    total_miles: d.total_miles ?? "",
    equipment_types: d.equipment_types ?? "",
    accidents_last_3_years: d.accidents_last_3_years ?? "",
    violations_last_3_years: d.violations_last_3_years ?? "",
    employment_relationship_type: d.employment_relationship_type ?? "",
    driver_operating_subtype: d.driver_operating_subtype ?? "",
    is_team_driver: Boolean(d.is_team_driver),
    team_role_type: d.team_role_type ?? "",
    provides_own_truck: Boolean(d.provides_own_truck),
    provides_own_trailer: Boolean(d.provides_own_trailer),
    equipment_contribution_type: d.equipment_contribution_type ?? "",
    insurance_commercial_approved: Boolean(d.insurance_commercial_approved),
    hire_date: d.hire_date?.slice(0, 10) ?? "",
    termination_date: d.termination_date?.slice(0, 10) ?? "",
    agree_info_accurate: Boolean(d.agree_info_accurate),
    agree_background_check: Boolean(d.agree_background_check),
    agree_dot_compliance: Boolean(d.agree_dot_compliance),
    notes: d.notes ?? "",
  };
}

function fmtDateTime(v: string | null | undefined) {
  if (!v) return "—";
  const d = new Date(v);
  if (Number.isNaN(d.getTime())) return v;
  return d.toLocaleString();
}

type DriverFormState = {
  license_number: string;
  license_region: string;
  license_expiry: string;
  is_active: boolean;
};

function hasActiveDriverRole(d: PeopleDetail): boolean {
  return d.roles.some((r) => r.role_code.toUpperCase() === "DRIVER" && r.is_active);
}

function hasActiveOperationalDriver(d: PeopleDetail): boolean {
  return d.operational_drivers.some((od) => od.is_active);
}

function formatRoleAttachedAt(iso: string | null | undefined): string {
  if (iso == null || iso === "") return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
}

function compensationHasPayeeLink(c: PeopleDetail["compensation"]): boolean {
  return c.payee_id != null && c.payee_id !== undefined;
}

function PeopleRolesReadOnlySection({ detail }: { detail: PeopleDetail }) {
  const activeRoles = detail.roles.filter((r) => r.is_active);
  const inactiveRoles = detail.roles.filter((r) => !r.is_active);

  const badgeCls =
    "inline-block rounded px-1.5 py-0.5 font-mono text-[10px] uppercase tracking-wide text-[var(--trk-text-muted)]";
  const badgeWrap = "mt-2 flex flex-wrap gap-1";

  const renderRoleRow = (r: (typeof detail.roles)[number]) => {
    const isDriver = r.role_code.trim().toUpperCase() === "DRIVER";
    return (
      <li
        key={r.id}
        className="rounded-lg border px-3 py-2.5"
        style={{ borderColor: C.border, background: "var(--trk-bg)" }}
      >
        <div className="flex flex-wrap items-baseline gap-x-2 gap-y-1">
          <span className="font-mono text-sm" style={{ color: C.text }}>
            {r.role_code}
          </span>
          {r.is_primary ? (
            <span
              className="rounded px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide"
              style={{ background: `${C.accent}22`, color: C.accent }}
            >
              Primary
            </span>
          ) : null}
        </div>
        <div className="mt-1 text-[11px]" style={{ color: C.muted }}>
          Attached {formatRoleAttachedAt(r.created_at)}
        </div>
        {isDriver ? (
          <div className={badgeWrap}>
            {detail.driver_profile ? (
              <span className={badgeCls} style={{ border: `1px solid ${C.border}` }}>
                Driver profile
              </span>
            ) : null}
            {detail.driver_person_extension ? (
              <span className={badgeCls} style={{ border: `1px solid ${C.border}` }}>
                Role config (driver)
              </span>
            ) : null}
            {detail.operational_drivers.length > 0 ? (
              <span className={badgeCls} style={{ border: `1px solid ${C.border}` }}>
                Operational roster ({detail.operational_drivers.length})
              </span>
            ) : null}
            {compensationHasPayeeLink(detail.compensation) ? (
              <span className={badgeCls} style={{ border: `1px solid ${C.border}` }}>
                Compensation payee
              </span>
            ) : null}
          </div>
        ) : (
          <p className="mt-2 text-[11px] leading-snug" style={{ color: C.muted }}>
            No dedicated People maintenance surface exists for this role yet.
          </p>
        )}
      </li>
    );
  };

  if (detail.roles.length === 0) {
    return (
      <section className="rounded-2xl border p-5" style={{ borderColor: C.border, background: C.card }}>
        <h3 className="mb-3 text-sm font-semibold" style={{ color: C.text }}>
          Roles
        </h3>
        <p className="text-xs" style={{ color: C.muted }}>
          No roles attached.
        </p>
      </section>
    );
  }

  return (
    <section className="rounded-2xl border p-5" style={{ borderColor: C.border, background: C.card }}>
      <h3 className="mb-3 text-sm font-semibold" style={{ color: C.text }}>
        Roles
      </h3>
      <p className="mb-4 text-[11px] leading-relaxed" style={{ color: C.muted }}>
        Read-only view of roles on this person. Role changes continue through onboarding and provisioning flows.
      </p>
      <div className="space-y-5">
        <div>
          <h4 className="mb-2 text-xs font-semibold uppercase tracking-wide" style={{ color: C.muted }}>
            Active roles
          </h4>
          {activeRoles.length === 0 ? (
            <p className="text-xs" style={{ color: C.muted }}>
              None.
            </p>
          ) : (
            <ul className="space-y-2 text-xs">{activeRoles.map(renderRoleRow)}</ul>
          )}
        </div>
        <div>
          <h4 className="mb-2 text-xs font-semibold uppercase tracking-wide" style={{ color: C.muted }}>
            Inactive roles
          </h4>
          {inactiveRoles.length === 0 ? (
            <p className="text-xs" style={{ color: C.muted }}>
              None.
            </p>
          ) : (
            <ul className="space-y-2 text-xs">{inactiveRoles.map(renderRoleRow)}</ul>
          )}
        </div>
      </div>
    </section>
  );
}

function peopleMaintenanceAuditActionLabel(action: string): string {
  switch (action) {
    case "people_core_patch":
      return "Person — core fields";
    case "people_driver_profile_patch":
      return "Driver profile / license";
    case "people_compensation_patch":
      return "Compensation";
    case "people_driver_role_configuration_patch":
      return "Role-attached configuration (driver)";
    default:
      return action;
  }
}

function formatAuditValue(v: unknown): string {
  if (v === null || v === undefined) return "—";
  if (typeof v === "object") {
    try {
      return JSON.stringify(v);
    } catch {
      return String(v);
    }
  }
  return String(v);
}

function PersonAgreementsReadOnlySection({ detail }: { detail: PeopleDetail }) {
  const rows = [
    { key: "agree_info_accurate", label: "Certified all information is accurate and complete" },
    { key: "agree_background_check", label: "Authorized background / MVR / PSP checks" },
    { key: "agree_dot_compliance", label: "Agreed to DOT regulations and company policies" },
  ] as const;
  return (
    <section className="pd-card" style={{ borderColor: C.border, background: C.card }}>
      <h2 style={{ margin: 0, fontSize: 15, fontWeight: 600, color: C.text }}>
        Agreements &amp; certifications
      </h2>
      <p className="pd-sub" style={{ margin: "6px 0 12px" }}>
        Read-only acknowledgements stored on the person record. Editable in classic layout or Employment when wired.
      </p>
      <ul style={{ margin: 0, padding: 0, listStyle: "none", display: "flex", flexDirection: "column", gap: 10 }}>
        {rows.map((r) => {
          const on = Boolean(detail[r.key]);
          return (
            <li key={r.key} style={{ display: "flex", gap: 10, alignItems: "flex-start", fontSize: 13 }}>
              <span aria-hidden="true">{on ? "✅" : "⬜"}</span>
              <span style={{ color: on ? C.text : C.muted }}>{r.label}</span>
            </li>
          );
        })}
      </ul>
      <p className="pd-sub" style={{ margin: "12px 0 0", fontSize: 11 }}>
        Acknowledged at: {fmtDateTime(detail.application_compliance_acknowledged_at)}
      </p>
    </section>
  );
}

function SavePersonCoreButton({
  saving,
  onSave,
}: {
  saving: boolean;
  onSave: () => void;
}) {
  return (
    <button
      type="button"
      disabled={saving}
      onClick={() => void onSave()}
      className="rounded-lg px-6 py-2.5 text-sm font-bold text-[var(--trk-bg)] disabled:opacity-50"
      style={{ background: C.accent }}
    >
      {saving ? "Saving…" : "Save person fields"}
    </button>
  );
}

function detailToDriverForm(d: PeopleDetail): DriverFormState {
  const dp = d.driver_profile;
  const exp = dp?.license_expiry;
  return {
    license_number: dp?.license_number ?? "",
    license_region: dp?.license_region ?? "",
    license_expiry: typeof exp === "string" && exp.length >= 10 ? exp.slice(0, 10) : "",
    is_active: dp?.is_active ?? true,
  };
}

export type PersonDetailViewProps = {
  embedInDirectory?: boolean;
  directoryTab?: string;
};

export function PersonDetailView({ embedInDirectory, directoryTab }: PersonDetailViewProps = {}) {
  const { personId } = useParams<{ personId: string }>();
  const navigate = useNavigate();
  const id = personId ? Number(personId) : NaN;

  const [detail, setDetail] = useState<PeopleDetail | null>(null);
  const [form, setForm] = useState<FormState | null>(null);
  const [jobs, setJobs] = useState<PeopleJobEntry[]>([{ ...EMPTY_PEOPLE_JOB }]);
  const [refs, setRefs] = useState<PeopleRefEntry[]>([
    { ...EMPTY_PEOPLE_REF },
    { ...EMPTY_PEOPLE_REF },
  ]);
  const [driverForm, setDriverForm] = useState<DriverFormState | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [savingDriver, setSavingDriver] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [auditEntries, setAuditEntries] = useState<PeopleAuditLogEntry[]>([]);
  const [lifecycleBusy, setLifecycleBusy] = useState(false);
  const [lifecycleAction, setLifecycleAction] = useState<"suspend" | "disable" | null>(null);
  const [peopleDocsSync, setPeopleDocsSync] = useState(0);
  const bumpPeopleDocs = useCallback(() => setPeopleDocsSync((n) => n + 1), []);
  const [lifecycleReason, setLifecycleReason] = useState("");

  const fetchMaintenanceAudit = useCallback(async (): Promise<PeopleAuditLogEntry[]> => {
    if (!Number.isFinite(id)) return [];
    try {
      return await listPersonWorkspaceAuditLog(id, { limit: 100 });
    } catch {
      return [];
    }
  }, [id]);

  const load = useCallback(async () => {
    if (!Number.isFinite(id)) return;
    setLoading(true);
    setError(null);
    setNotice(null);
    try {
      const [d, audit] = await Promise.all([getPersonWorkspaceDetail(id), fetchMaintenanceAudit()]);
      setDetail(d);
      setForm(detailToForm(d));
      setJobs(parseJobsFromDetail(d));
      setRefs(parseRefsFromDetail(d));
      setDriverForm(detailToDriverForm(d));
      setAuditEntries(audit);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed to load person.");
      setDetail(null);
      setForm(null);
      setJobs([{ ...EMPTY_PEOPLE_JOB }]);
      setRefs([{ ...EMPTY_PEOPLE_REF }, { ...EMPTY_PEOPLE_REF }]);
      setDriverForm(null);
      setAuditEntries([]);
    } finally {
      setLoading(false);
    }
  }, [id, fetchMaintenanceAudit]);

  useEffect(() => {
    void load();
  }, [load]);

  const onSave = async () => {
    if (!Number.isFinite(id) || !form) return;
    setSaving(true);
    setError(null);
    setNotice(null);
    try {
      const res = await patchPersonWorkspaceCore(id, {
        first_name: form.first_name.trim(),
        last_name: form.last_name.trim(),
        middle_name: form.middle_name.trim() || null,
        date_of_birth: form.date_of_birth.trim() || null,
        sex: form.sex.trim() || null,
        height: form.height.trim() || null,
        phone: form.phone.trim() || null,
        mobile_phone: form.mobile_phone.trim() || null,
        home_phone: form.home_phone.trim() || null,
        work_phone: form.work_phone.trim() || null,
        email: form.email.trim() || null,
        street_address: form.street_address.trim() || null,
        city: form.city.trim() || null,
        region: form.region.trim() || null,
        postal_code: form.postal_code.trim() || null,
        zip_code: form.zip_code.trim() || null,
        country: form.country.trim() || null,
        emergency_contact_name: form.emergency_contact_name.trim() || null,
        emergency_contact_relationship: form.emergency_contact_relationship.trim() || null,
        emergency_contact_phone: form.emergency_contact_phone.trim() || null,
        nationality: form.nationality.trim() || null,
        tax_id_last4: form.tax_id_last4.trim() || null,
        tax_id_type: form.tax_id_type.trim() || null,
        tax_id_country: form.tax_id_country.trim() || null,
        driver_license_number: form.driver_license_number.trim() || null,
        license_region: form.license_region.trim() || null,
        license_issuing_country: form.license_issuing_country.trim() || null,
        license_issue_date: form.license_issue_date.trim() || null,
        license_expiry: form.license_expiry.trim() || null,
        cdl_class: form.cdl_class.trim() || null,
        endorsements: form.endorsements.trim() || null,
        restrictions: form.restrictions.trim() || null,
        conditions: form.conditions.trim() || null,
        dot_medical_card_expiry: form.dot_medical_card_expiry.trim() || null,
        years_experience: form.years_experience.trim() || null,
        total_miles: form.total_miles.trim() || null,
        equipment_types: form.equipment_types.trim() || null,
        accidents_last_3_years: form.accidents_last_3_years.trim() || null,
        violations_last_3_years: form.violations_last_3_years.trim() || null,
        employment_relationship_type: form.employment_relationship_type.trim() || null,
        driver_operating_subtype: form.driver_operating_subtype.trim() || null,
        is_team_driver: form.is_team_driver,
        team_role_type: form.team_role_type.trim() || null,
        provides_own_truck: form.provides_own_truck,
        provides_own_trailer: form.provides_own_trailer,
        equipment_contribution_type: form.equipment_contribution_type.trim() || null,
        insurance_commercial_approved: form.insurance_commercial_approved,
        hire_date: form.hire_date.trim() || null,
        termination_date: form.termination_date.trim() || null,
        agree_info_accurate: form.agree_info_accurate,
        agree_background_check: form.agree_background_check,
        agree_dot_compliance: form.agree_dot_compliance,
        employment_history: jobsPayloadForPatch(jobs),
        personal_references: refsPayloadForPatch(refs),
        notes: form.notes.trim() || null,
      });
      setDetail(res.person);
      setForm(detailToForm(res.person));
      setJobs(parseJobsFromDetail(res.person));
      setRefs(parseRefsFromDetail(res.person));
      setDriverForm(detailToDriverForm(res.person));
      const syncMsg =
        res.linked_operational_driver_ids.length > 0
          ? ` Linked operational driver row(s): ${res.linked_operational_driver_ids.join(", ")}.`
          : "";
      setNotice(`Saved.${syncMsg}`);
      setAuditEntries(await fetchMaintenanceAudit());
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Save failed.");
    } finally {
      setSaving(false);
    }
  };

  const onConfirmLifecycle = async () => {
    if (!Number.isFinite(id) || !lifecycleAction) return;
    const reason = lifecycleReason.trim();
    if (!reason) {
      setError(`A reason is required to ${lifecycleAction} a person.`);
      return;
    }
    setLifecycleBusy(true);
    setError(null);
    setNotice(null);
    try {
      const res =
        lifecycleAction === "suspend"
          ? await suspendPersonWorkspace(id, reason)
          : await disablePersonWorkspace(id, reason);
      setDetail(res.person);
      setForm(detailToForm(res.person));
      setDriverForm(detailToDriverForm(res.person));
      setLifecycleAction(null);
      setLifecycleReason("");
      setNotice(lifecycleAction === "suspend" ? "Person suspended." : "Person disabled.");
      setAuditEntries(await fetchMaintenanceAudit());
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : `${lifecycleAction} failed.`);
    } finally {
      setLifecycleBusy(false);
    }
  };

  const onReactivate = async () => {
    if (!Number.isFinite(id)) return;
    setLifecycleBusy(true);
    setError(null);
    setNotice(null);
    try {
      const res = await reactivatePersonWorkspace(id);
      setDetail(res.person);
      setForm(detailToForm(res.person));
      setDriverForm(detailToDriverForm(res.person));
      setNotice("Person reactivated.");
      setAuditEntries(await fetchMaintenanceAudit());
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Reactivate failed.");
    } finally {
      setLifecycleBusy(false);
    }
  };

  const onSaveDriverProfile = async () => {
    if (!Number.isFinite(id) || !driverForm || !detail) return;
    if (!hasActiveDriverRole(detail)) return;
    setSavingDriver(true);
    setError(null);
    setNotice(null);
    try {
      const res = await patchPersonDriverProfile(id, {
        license_number: driverForm.license_number.trim() || null,
        license_region: driverForm.license_region.trim() || null,
        license_expiry: driverForm.license_expiry.trim() || null,
        is_active: driverForm.is_active,
      });
      setDetail(res.person);
      setForm(detailToForm(res.person));
      setDriverForm(detailToDriverForm(res.person));
      const syncMsg =
        res.linked_operational_driver_ids.length > 0
          ? ` Linked operational driver row(s): ${res.linked_operational_driver_ids.join(", ")}.`
          : "";
      setNotice(`Driver license saved.${syncMsg}`);
      setAuditEntries(await fetchMaintenanceAudit());
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Save failed.");
    } finally {
      setSavingDriver(false);
    }
  };

  if (!Number.isFinite(id)) {
    return (
      <div className="p-8 text-rose-300" style={{ background: embedInDirectory ? undefined : C.bg, margin: embedInDirectory ? 0 : -24 }}>
        Invalid person id.
      </div>
    );
  }

  if (loading || !form || !detail || !driverForm) {
    return (
      <div
        className={embedInDirectory ? "p-4" : "min-h-screen p-8"}
        style={{ background: embedInDirectory ? undefined : C.bg, margin: embedInDirectory ? 0 : -24, color: C.muted }}
      >
        {error ? <div className="text-rose-300">{error}</div> : "Loading…"}
      </div>
    );
  }

  const show = (keys: PersonTabId[]) => showPersonDirectoryTab(directoryTab, keys, embedInDirectory);
  const hideGridPanels = embedInDirectory && directoryTab === "overview";

  return (
    <div
      className={embedInDirectory ? "overflow-x-hidden pb-6 text-[var(--trk-text)]" : "min-h-screen overflow-x-hidden pb-12 text-[var(--trk-text)]"}
      style={{ background: embedInDirectory ? undefined : C.bg, margin: embedInDirectory ? 0 : -24 }}
    >
      <div className={embedInDirectory ? "relative" : "relative px-8 py-8"}>
        {!embedInDirectory ? (
          <button
            type="button"
            onClick={() => navigate(OPS.PEOPLE)}
            className="mb-6 text-sm hover:underline"
            style={{ color: C.accent }}
          >
            ← Back to People
          </button>
        ) : null}

        {!embedInDirectory ? (
        <div className="mb-6 flex flex-wrap items-baseline justify-between gap-4">
          <div>
            <h1 className="font-['Barlow_Condensed',sans-serif] text-3xl font-bold" style={{ color: C.text }}>
              {[form.first_name, form.last_name].filter(Boolean).join(" ") || `Person #${id}`}
            </h1>
            <p className="mt-1 font-mono text-xs" style={{ color: C.muted }}>
              Person #{id}
              {detail.employee_number != null ? ` · Employee ID ${detail.employee_number}` : ""}
              {detail.platform_user_id ? ` · platform user ${detail.platform_user_id}` : ""}
            </p>
            {(() => {
              const st = peopleStatusBadgeStyle(detail.status);
              return (
                <span
                  className="mt-2 inline-block rounded px-2 py-0.5 font-mono text-[11px] uppercase tracking-wide"
                  style={{
                    border: `1px solid ${st.border}`,
                    color: st.color,
                    background: `${st.color}12`,
                  }}
                >
                  {detail.status || "ACTIVE"}
                </span>
              );
            })()}
          </div>
          <div className="flex flex-wrap gap-2">
            {detail.status === "ACTIVE" ? (
              <>
                <button
                  type="button"
                  disabled={lifecycleBusy}
                  onClick={() => {
                    setLifecycleReason("");
                    setLifecycleAction("suspend");
                  }}
                  className="rounded-lg border px-4 py-2 text-sm font-semibold disabled:opacity-50"
                  style={{ borderColor: "rgba(245, 158, 11, 0.45)", color: "#fcd34d" }}
                >
                  Suspend person
                </button>
                <button
                  type="button"
                  disabled={lifecycleBusy}
                  onClick={() => {
                    setLifecycleReason("");
                    setLifecycleAction("disable");
                  }}
                  className="rounded-lg border px-4 py-2 text-sm font-semibold disabled:opacity-50"
                  style={{ borderColor: "rgba(244, 63, 94, 0.45)", color: "#fda4af" }}
                >
                  Disable person
                </button>
              </>
            ) : (
              <>
                {detail.status === "SUSPENDED" ? (
                  <button
                    type="button"
                    disabled={lifecycleBusy}
                    onClick={() => {
                      setLifecycleReason("");
                      setLifecycleAction("disable");
                    }}
                    className="rounded-lg border px-4 py-2 text-sm font-semibold disabled:opacity-50"
                    style={{ borderColor: "rgba(244, 63, 94, 0.45)", color: "#fda4af" }}
                  >
                    Disable person
                  </button>
                ) : null}
                <button
                  type="button"
                  disabled={lifecycleBusy}
                  onClick={() => void onReactivate()}
                  className="rounded-lg px-4 py-2 text-sm font-semibold text-[var(--trk-bg)] disabled:opacity-50"
                  style={{ background: C.accent }}
                >
                  {lifecycleBusy ? "Working…" : "Reactivate person"}
                </button>
              </>
            )}
          </div>
        </div>
        ) : null}

        {show(["employment", "classic"]) && lifecycleAction && (
          <div
            className="mb-4 rounded-2xl border p-4"
            style={{
              borderColor:
                lifecycleAction === "disable" ? "rgba(244, 63, 94, 0.35)" : "rgba(245, 158, 11, 0.35)",
              background:
                lifecycleAction === "disable" ? "rgba(244, 63, 94, 0.08)" : "rgba(245, 158, 11, 0.08)",
            }}
          >
            <h3 className="mb-2 text-sm font-semibold" style={{ color: C.text }}>
              {lifecycleAction === "suspend" ? "Suspend person" : "Disable person"}
            </h3>
            <p className="mb-3 text-xs" style={{ color: C.muted }}>
              {lifecycleAction === "suspend"
                ? "Temporary operational hold. Person stays visible in People but cannot receive new assignments. Reason required."
                : "Person stays in history and is hidden from the default list. Reason required."}
            </p>
            <textarea
              value={lifecycleReason}
              onChange={(e) => setLifecycleReason(e.target.value)}
              rows={3}
              placeholder="Reason required…"
              className="mb-3 w-full rounded-lg border px-3 py-2 text-sm outline-none"
              style={{ borderColor: C.border, background: "var(--trk-bg)", color: C.text }}
            />
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                disabled={lifecycleBusy || !lifecycleReason.trim()}
                onClick={() => void onConfirmLifecycle()}
                className="rounded-lg px-4 py-2 text-sm font-semibold text-white disabled:opacity-50"
                style={{ background: lifecycleAction === "disable" ? "#e11d48" : "#d97706" }}
              >
                {lifecycleBusy
                  ? "Working…"
                  : lifecycleAction === "suspend"
                    ? "Confirm suspend"
                    : "Confirm disable"}
              </button>
              <button
                type="button"
                disabled={lifecycleBusy}
                onClick={() => {
                  setLifecycleAction(null);
                  setLifecycleReason("");
                }}
                className="rounded-lg border px-4 py-2 text-sm disabled:opacity-50"
                style={{ borderColor: C.border, color: C.muted }}
              >
                Cancel
              </button>
            </div>
          </div>
        )}

        {error && (
          <div className="mb-4 rounded-lg border border-rose-500/30 bg-rose-500/10 px-4 py-3 text-sm text-rose-200">{error}</div>
        )}
        {notice && (
          <div className="mb-4 rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-4 py-3 text-sm text-emerald-200">
            {notice}
          </div>
        )}

        {show(["overview"]) ? (
          <div className="mb-6 space-y-4">
            <div className="pd-tiles">
              <button
                type="button"
                className="pd-tile"
                disabled={!embedInDirectory}
                title={embedInDirectory ? undefined : "Not available yet"}
                onClick={() => embedInDirectory && navigate(PEOPLE_DIR.person(id, "employment"))}
              >
                <span>Person status</span>
                <b>{detail.status || "ACTIVE"}</b>
                <small className="pd-sub">
                  {detail.termination_date ? `Ended ${detail.termination_date}` : detail.hire_date ? `Since ${detail.hire_date}` : "—"}
                </small>
              </button>
              <button type="button" className="pd-tile" disabled title="Not available yet">
                <span>Login</span>
                <b>{detail.platform_user_id ? "Linked" : "None"}</b>
                <small className="pd-sub">—</small>
              </button>
              <button
                type="button"
                className="pd-tile"
                disabled={!embedInDirectory}
                onClick={() => embedInDirectory && navigate(PEOPLE_DIR.person(id, "access"))}
              >
                <span>Access</span>
                <b>{(detail.active_role_codes ?? []).length ? "Roles on file" : "No roles"}</b>
                <small className="pd-sub">Workspace policy not wired</small>
              </button>
            </div>
            <div className="pd-card">
              <h2 style={{ margin: 0, fontSize: 15, fontWeight: 600 }}>Contact</h2>
              <div className="pd-kv">
                <div>
                  <span className="pd-sub">Mobile</span>
                  <b>{fmt(form.mobile_phone || form.phone)}</b>
                </div>
                <div>
                  <span className="pd-sub">Email</span>
                  <b>{fmt(form.email)}</b>
                </div>
                <div>
                  <span className="pd-sub">City</span>
                  <b>{[form.city, form.region].filter(Boolean).join(", ") || "—"}</b>
                </div>
                <div>
                  <span className="pd-sub">Emergency</span>
                  <b>{fmt(form.emergency_contact_name)}</b>
                </div>
              </div>
            </div>
            <div className="pd-card">
              <h2 style={{ margin: 0, fontSize: 15, fontWeight: 600 }}>Recent changes</h2>
              {auditEntries.length === 0 ? (
                <p className="pd-sub" style={{ margin: 0 }}>
                  No recorded maintenance changes yet.
                </p>
              ) : (
                <ul style={{ margin: 0, padding: 0, listStyle: "none" }}>
                  {auditEntries.slice(0, 3).map((a) => (
                    <li key={a.id} className="pd-sub" style={{ padding: "6px 0", borderBottom: "1px solid var(--pd-line)" }}>
                      <b style={{ color: C.text }}>{peopleMaintenanceAuditActionLabel(a.action)}</b>
                      <span> · {new Date(a.created_at).toLocaleString()}</span>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        ) : null}

        {show(["security"]) ? (
          <div className="mb-6">
            <PeoplePersonAccountSections personId={id} />
          </div>
        ) : null}

        {!hideGridPanels ? (
        <div className="grid gap-6 lg:grid-cols-3">
          <div className="space-y-4 lg:col-span-2">
            {show(["compliance"]) ? (
              <PersonComplianceChecklist detail={detail} hasDriverRole={hasActiveDriverRole(detail)} />
            ) : null}
            {show(["compliance", "classic"]) ? (
              <PeopleDocumentsPanel
                key={`people-docs-license-${peopleDocsSync}`}
                personId={detail.id}
                hasDriverRole={hasActiveDriverRole(detail)}
                section="license"
                onDocumentsMutated={bumpPeopleDocs}
              />
            ) : null}
            {show(["documents", "classic"]) ? (
              <PeopleDocumentsPanel
                key={`people-docs-step4-tab-${peopleDocsSync}`}
                personId={detail.id}
                hasDriverRole={hasActiveDriverRole(detail)}
                section="step4"
                onDocumentsMutated={bumpPeopleDocs}
              />
            ) : null}
            {show(["agreements"]) ? <PersonAgreementsReadOnlySection detail={detail} /> : null}
            {show(["application"]) ? <PeopleHireApplicationPanel personId={detail.id} /> : null}
            {show(["personal", "classic"]) ? (
            <>
            <section className="rounded-2xl border p-5" style={{ borderColor: C.border, background: C.card }}>
              <h2 className="mb-4 font-semibold" style={{ color: C.text }}>
                Identity & personal
              </h2>
              <div className="grid gap-4 sm:grid-cols-2">
                <FormField label="First name">
                  <input
                    value={form.first_name}
                    onChange={(e) => setForm((f) => (f ? { ...f, first_name: e.target.value } : f))}
                    className="w-full rounded-lg border px-3 py-2 text-sm outline-none"
                    style={{ borderColor: C.border, background: "var(--trk-bg)", color: C.text }}
                  />
                </FormField>
                <FormField label="Last name">
                  <input
                    value={form.last_name}
                    onChange={(e) => setForm((f) => (f ? { ...f, last_name: e.target.value } : f))}
                    className="w-full rounded-lg border px-3 py-2 text-sm outline-none"
                    style={{ borderColor: C.border, background: "var(--trk-bg)", color: C.text }}
                  />
                </FormField>
                <FormField label="Middle name">
                  <input
                    value={form.middle_name}
                    onChange={(e) => setForm((f) => (f ? { ...f, middle_name: e.target.value } : f))}
                    className="w-full rounded-lg border px-3 py-2 text-sm outline-none"
                    style={{ borderColor: C.border, background: "var(--trk-bg)", color: C.text }}
                  />
                </FormField>
                <FormField label="Date of birth">
                  <input
                    type="date"
                    value={form.date_of_birth}
                    onChange={(e) => setForm((f) => (f ? { ...f, date_of_birth: e.target.value } : f))}
                    className="w-full rounded-lg border px-3 py-2 text-sm outline-none"
                    style={{ borderColor: C.border, background: "var(--trk-bg)", color: C.text }}
                  />
                </FormField>
                <FormField label="Sex">
                  <input
                    value={form.sex}
                    onChange={(e) => setForm((f) => (f ? { ...f, sex: e.target.value } : f))}
                    className="w-full rounded-lg border px-3 py-2 text-sm outline-none"
                    style={{ borderColor: C.border, background: "var(--trk-bg)", color: C.text }}
                  />
                </FormField>
                <FormField label="Height">
                  <input
                    value={form.height}
                    onChange={(e) => setForm((f) => (f ? { ...f, height: e.target.value } : f))}
                    className="w-full rounded-lg border px-3 py-2 text-sm outline-none"
                    style={{ borderColor: C.border, background: "var(--trk-bg)", color: C.text }}
                  />
                </FormField>
              </div>
            </section>

            <section className="rounded-2xl border p-5" style={{ borderColor: C.border, background: C.card }}>
              <h2 className="mb-4 font-semibold" style={{ color: C.text }}>
                Contact & address
              </h2>
              <div className="grid gap-4 sm:grid-cols-2">
                <FormField label="Primary phone (dispatch)">
                  <input
                    value={form.phone}
                    onChange={(e) => setForm((f) => (f ? { ...f, phone: e.target.value } : f))}
                    className="w-full rounded-lg border px-3 py-2 text-sm outline-none"
                    style={{ borderColor: C.border, background: "var(--trk-bg)", color: C.text }}
                  />
                </FormField>
                <FormField label="Mobile">
                  <input
                    value={form.mobile_phone}
                    onChange={(e) => setForm((f) => (f ? { ...f, mobile_phone: e.target.value } : f))}
                    className="w-full rounded-lg border px-3 py-2 text-sm outline-none"
                    style={{ borderColor: C.border, background: "var(--trk-bg)", color: C.text }}
                  />
                </FormField>
                <FormField label="Home phone">
                  <input
                    value={form.home_phone}
                    onChange={(e) => setForm((f) => (f ? { ...f, home_phone: e.target.value } : f))}
                    className="w-full rounded-lg border px-3 py-2 text-sm outline-none"
                    style={{ borderColor: C.border, background: "var(--trk-bg)", color: C.text }}
                  />
                </FormField>
                <FormField label="Work phone">
                  <input
                    value={form.work_phone}
                    onChange={(e) => setForm((f) => (f ? { ...f, work_phone: e.target.value } : f))}
                    className="w-full rounded-lg border px-3 py-2 text-sm outline-none"
                    style={{ borderColor: C.border, background: "var(--trk-bg)", color: C.text }}
                  />
                </FormField>
                <FormField label="Email">
                  <input
                    type="email"
                    value={form.email}
                    onChange={(e) => setForm((f) => (f ? { ...f, email: e.target.value } : f))}
                    className="w-full rounded-lg border px-3 py-2 text-sm outline-none"
                    style={{ borderColor: C.border, background: "var(--trk-bg)", color: C.text }}
                  />
                </FormField>
                <FormField label="Street">
                  <input
                    value={form.street_address}
                    onChange={(e) => setForm((f) => (f ? { ...f, street_address: e.target.value } : f))}
                    className="w-full rounded-lg border px-3 py-2 text-sm outline-none sm:col-span-2"
                    style={{ borderColor: C.border, background: "var(--trk-bg)", color: C.text }}
                  />
                </FormField>
                <FormField label="City">
                  <input
                    value={form.city}
                    onChange={(e) => setForm((f) => (f ? { ...f, city: e.target.value } : f))}
                    className="w-full rounded-lg border px-3 py-2 text-sm outline-none"
                    style={{ borderColor: C.border, background: "var(--trk-bg)", color: C.text }}
                  />
                </FormField>
                <FormField label="State / province">
                  <input
                    value={form.region}
                    onChange={(e) => setForm((f) => (f ? { ...f, region: e.target.value } : f))}
                    className="w-full rounded-lg border px-3 py-2 text-sm outline-none"
                    style={{ borderColor: C.border, background: "var(--trk-bg)", color: C.text }}
                  />
                </FormField>
                <FormField label="Postal code">
                  <input
                    value={form.postal_code}
                    onChange={(e) => setForm((f) => (f ? { ...f, postal_code: e.target.value } : f))}
                    className="w-full rounded-lg border px-3 py-2 text-sm outline-none"
                    style={{ borderColor: C.border, background: "var(--trk-bg)", color: C.text }}
                  />
                </FormField>
                <FormField label="ZIP">
                  <input
                    value={form.zip_code}
                    onChange={(e) => setForm((f) => (f ? { ...f, zip_code: e.target.value } : f))}
                    className="w-full rounded-lg border px-3 py-2 text-sm outline-none"
                    style={{ borderColor: C.border, background: "var(--trk-bg)", color: C.text }}
                  />
                </FormField>
                <FormField label="Country">
                  <input
                    value={form.country}
                    onChange={(e) => setForm((f) => (f ? { ...f, country: e.target.value } : f))}
                    className="w-full rounded-lg border px-3 py-2 text-sm outline-none"
                    style={{ borderColor: C.border, background: "var(--trk-bg)", color: C.text }}
                  />
                </FormField>
                <FormField label="Nationality">
                  <input
                    value={form.nationality}
                    onChange={(e) => setForm((f) => (f ? { ...f, nationality: e.target.value } : f))}
                    className="w-full rounded-lg border px-3 py-2 text-sm outline-none"
                    style={{ borderColor: C.border, background: "var(--trk-bg)", color: C.text }}
                  />
                </FormField>
              </div>
              <h3 className="mb-3 mt-6 text-sm font-semibold" style={{ color: C.text }}>
                Tax identifier (display only)
              </h3>
              <p className="mb-3 text-xs" style={{ color: C.muted }}>
                Last four digits and type for admin reference. Full SSN/SIN is not stored in this form.
              </p>
              <div className="grid gap-4 sm:grid-cols-3">
                <FormField label="Last 4">
                  <input
                    value={form.tax_id_last4}
                    onChange={(e) => setForm((f) => (f ? { ...f, tax_id_last4: e.target.value } : f))}
                    maxLength={4}
                    inputMode="numeric"
                    className="w-full rounded-lg border px-3 py-2 text-sm outline-none"
                    style={{ borderColor: C.border, background: "var(--trk-bg)", color: C.text }}
                  />
                </FormField>
                <FormField label="Type">
                  <select
                    value={form.tax_id_type}
                    onChange={(e) => setForm((f) => (f ? { ...f, tax_id_type: e.target.value } : f))}
                    className="w-full rounded-lg border px-3 py-2 text-sm outline-none"
                    style={{ borderColor: C.border, background: "var(--trk-bg)", color: C.text }}
                  >
                    <option value="">—</option>
                    <option value="SSN">SSN</option>
                    <option value="SIN">SIN</option>
                  </select>
                </FormField>
                <FormField label="Tax country">
                  <input
                    value={form.tax_id_country}
                    onChange={(e) => setForm((f) => (f ? { ...f, tax_id_country: e.target.value } : f))}
                    className="w-full rounded-lg border px-3 py-2 text-sm outline-none"
                    style={{ borderColor: C.border, background: "var(--trk-bg)", color: C.text }}
                  />
                </FormField>
              </div>
              <h3 className="mb-3 mt-6 text-sm font-semibold" style={{ color: C.text }}>
                Emergency contact
              </h3>
              <div className="grid gap-4 sm:grid-cols-2">
                <FormField label="Name">
                  <input
                    value={form.emergency_contact_name}
                    onChange={(e) => setForm((f) => (f ? { ...f, emergency_contact_name: e.target.value } : f))}
                    className="w-full rounded-lg border px-3 py-2 text-sm outline-none sm:col-span-2"
                    style={{ borderColor: C.border, background: "var(--trk-bg)", color: C.text }}
                  />
                </FormField>
                <FormField label="Relationship">
                  <input
                    value={form.emergency_contact_relationship}
                    onChange={(e) =>
                      setForm((f) => (f ? { ...f, emergency_contact_relationship: e.target.value } : f))
                    }
                    className="w-full rounded-lg border px-3 py-2 text-sm outline-none"
                    style={{ borderColor: C.border, background: "var(--trk-bg)", color: C.text }}
                  />
                </FormField>
                <FormField label="Phone">
                  <input
                    value={form.emergency_contact_phone}
                    onChange={(e) => setForm((f) => (f ? { ...f, emergency_contact_phone: e.target.value } : f))}
                    className="w-full rounded-lg border px-3 py-2 text-sm outline-none"
                    style={{ borderColor: C.border, background: "var(--trk-bg)", color: C.text }}
                  />
                </FormField>
              </div>
              <div className="mt-4">
                <FormField label="Notes">
                  <textarea
                    value={form.notes}
                    onChange={(e) => setForm((f) => (f ? { ...f, notes: e.target.value } : f))}
                    rows={3}
                    className="w-full rounded-lg border px-3 py-2 text-sm outline-none"
                    style={{ borderColor: C.border, background: "var(--trk-bg)", color: C.text }}
                  />
                </FormField>
              </div>
            </section>
            </>
            ) : null}

            {show(["compliance", "classic"]) ? (
            <>
            <section className="rounded-2xl border p-5" style={{ borderColor: C.border, background: C.card }}>
              <h2 className="mb-1 font-semibold" style={{ color: C.text }}>
                License & driving experience
              </h2>
              <p className="mb-4 text-xs" style={{ color: C.muted }}>
                Canonical on <span className="font-mono">people</span>; dispatch list reads these fields (with driver profile fallback).
              </p>
              <div className="grid gap-4 sm:grid-cols-2">
                <FormField label="License number">
                  <input
                    value={form.driver_license_number}
                    onChange={(e) => setForm((f) => (f ? { ...f, driver_license_number: e.target.value } : f))}
                    className="w-full rounded-lg border px-3 py-2 text-sm outline-none"
                    style={{ borderColor: C.border, background: "var(--trk-bg)", color: C.text }}
                  />
                </FormField>
                <FormField label="License state / region">
                  <input
                    value={form.license_region}
                    onChange={(e) => setForm((f) => (f ? { ...f, license_region: e.target.value } : f))}
                    className="w-full rounded-lg border px-3 py-2 text-sm outline-none"
                    style={{ borderColor: C.border, background: "var(--trk-bg)", color: C.text }}
                  />
                </FormField>
                <FormField label="Issuing country">
                  <input
                    value={form.license_issuing_country}
                    onChange={(e) => setForm((f) => (f ? { ...f, license_issuing_country: e.target.value } : f))}
                    className="w-full rounded-lg border px-3 py-2 text-sm outline-none"
                    style={{ borderColor: C.border, background: "var(--trk-bg)", color: C.text }}
                  />
                </FormField>
                <FormField label="CDL class">
                  <input
                    value={form.cdl_class}
                    onChange={(e) => setForm((f) => (f ? { ...f, cdl_class: e.target.value } : f))}
                    className="w-full rounded-lg border px-3 py-2 text-sm outline-none"
                    style={{ borderColor: C.border, background: "var(--trk-bg)", color: C.text }}
                  />
                </FormField>
                <FormField label="Issue date">
                  <input
                    type="date"
                    value={form.license_issue_date}
                    onChange={(e) => setForm((f) => (f ? { ...f, license_issue_date: e.target.value } : f))}
                    className="w-full rounded-lg border px-3 py-2 text-sm outline-none"
                    style={{ borderColor: C.border, background: "var(--trk-bg)", color: C.text }}
                  />
                </FormField>
                <FormField label="Expiry">
                  <input
                    type="date"
                    value={form.license_expiry}
                    onChange={(e) => setForm((f) => (f ? { ...f, license_expiry: e.target.value } : f))}
                    className="w-full rounded-lg border px-3 py-2 text-sm outline-none"
                    style={{ borderColor: C.border, background: "var(--trk-bg)", color: C.text }}
                  />
                </FormField>
                <FormField label="DOT medical card expiry">
                  <input
                    type="date"
                    value={form.dot_medical_card_expiry}
                    onChange={(e) => setForm((f) => (f ? { ...f, dot_medical_card_expiry: e.target.value } : f))}
                    className="w-full rounded-lg border px-3 py-2 text-sm outline-none"
                    style={{ borderColor: C.border, background: "var(--trk-bg)", color: C.text }}
                  />
                </FormField>
                <FormField label="Years experience">
                  <input
                    value={form.years_experience}
                    onChange={(e) => setForm((f) => (f ? { ...f, years_experience: e.target.value } : f))}
                    className="w-full rounded-lg border px-3 py-2 text-sm outline-none"
                    style={{ borderColor: C.border, background: "var(--trk-bg)", color: C.text }}
                  />
                </FormField>
                <FormField label="Total miles">
                  <input
                    value={form.total_miles}
                    onChange={(e) => setForm((f) => (f ? { ...f, total_miles: e.target.value } : f))}
                    className="w-full rounded-lg border px-3 py-2 text-sm outline-none"
                    style={{ borderColor: C.border, background: "var(--trk-bg)", color: C.text }}
                  />
                </FormField>
                <FormField label="Equipment types">
                  <textarea
                    value={form.equipment_types}
                    onChange={(e) => setForm((f) => (f ? { ...f, equipment_types: e.target.value } : f))}
                    rows={2}
                    className="w-full rounded-lg border px-3 py-2 text-sm outline-none sm:col-span-2"
                    style={{ borderColor: C.border, background: "var(--trk-bg)", color: C.text }}
                  />
                </FormField>
                <FormField label="Accidents (last 3 years)">
                  <input
                    value={form.accidents_last_3_years}
                    onChange={(e) => setForm((f) => (f ? { ...f, accidents_last_3_years: e.target.value } : f))}
                    className="w-full rounded-lg border px-3 py-2 text-sm outline-none"
                    style={{ borderColor: C.border, background: "var(--trk-bg)", color: C.text }}
                  />
                </FormField>
                <FormField label="Violations (last 3 years)">
                  <input
                    value={form.violations_last_3_years}
                    onChange={(e) => setForm((f) => (f ? { ...f, violations_last_3_years: e.target.value } : f))}
                    className="w-full rounded-lg border px-3 py-2 text-sm outline-none"
                    style={{ borderColor: C.border, background: "var(--trk-bg)", color: C.text }}
                  />
                </FormField>
                <FormField label="Endorsements">
                  <textarea
                    value={form.endorsements}
                    onChange={(e) => setForm((f) => (f ? { ...f, endorsements: e.target.value } : f))}
                    rows={2}
                    className="w-full rounded-lg border px-3 py-2 text-sm outline-none sm:col-span-2"
                    style={{ borderColor: C.border, background: "var(--trk-bg)", color: C.text }}
                  />
                </FormField>
                <FormField label="Restrictions">
                  <textarea
                    value={form.restrictions}
                    onChange={(e) => setForm((f) => (f ? { ...f, restrictions: e.target.value } : f))}
                    rows={2}
                    className="w-full rounded-lg border px-3 py-2 text-sm outline-none"
                    style={{ borderColor: C.border, background: "var(--trk-bg)", color: C.text }}
                  />
                </FormField>
                <FormField label="Conditions">
                  <textarea
                    value={form.conditions}
                    onChange={(e) => setForm((f) => (f ? { ...f, conditions: e.target.value } : f))}
                    rows={2}
                    className="w-full rounded-lg border px-3 py-2 text-sm outline-none"
                    style={{ borderColor: C.border, background: "var(--trk-bg)", color: C.text }}
                  />
                </FormField>
              </div>
              <div className="mt-6">
                <SavePersonCoreButton saving={saving} onSave={onSave} />
              </div>
            </section>
            </>
            ) : null}

            {show(["employment", "classic"]) ? (
            <>
            <section className="rounded-2xl border p-5" style={{ borderColor: C.border, background: C.card }}>
              <h2 className="mb-4 font-semibold" style={{ color: C.text }}>
                Workforce & equipment (driver)
              </h2>
              <div className="grid gap-4 sm:grid-cols-2">
                <FormField label="Employment relationship">
                  <input
                    value={form.employment_relationship_type}
                    onChange={(e) =>
                      setForm((f) => (f ? { ...f, employment_relationship_type: e.target.value } : f))
                    }
                    className="w-full rounded-lg border px-3 py-2 text-sm outline-none"
                    style={{ borderColor: C.border, background: "var(--trk-bg)", color: C.text }}
                  />
                </FormField>
                <FormField label="Operating subtype">
                  <input
                    value={form.driver_operating_subtype}
                    onChange={(e) =>
                      setForm((f) => (f ? { ...f, driver_operating_subtype: e.target.value } : f))
                    }
                    className="w-full rounded-lg border px-3 py-2 text-sm outline-none"
                    style={{ borderColor: C.border, background: "var(--trk-bg)", color: C.text }}
                  />
                </FormField>
                <FormField label="Team role type">
                  <input
                    value={form.team_role_type}
                    onChange={(e) => setForm((f) => (f ? { ...f, team_role_type: e.target.value } : f))}
                    className="w-full rounded-lg border px-3 py-2 text-sm outline-none"
                    style={{ borderColor: C.border, background: "var(--trk-bg)", color: C.text }}
                  />
                </FormField>
                <label className="flex items-center gap-2 text-sm" style={{ color: C.text }}>
                  <input
                    type="checkbox"
                    checked={form.is_team_driver}
                    onChange={(e) => setForm((f) => (f ? { ...f, is_team_driver: e.target.checked } : f))}
                  />
                  Team driver
                </label>
                <label className="flex items-center gap-2 text-sm" style={{ color: C.text }}>
                  <input
                    type="checkbox"
                    checked={form.provides_own_truck}
                    onChange={(e) => setForm((f) => (f ? { ...f, provides_own_truck: e.target.checked } : f))}
                  />
                  Provides own truck
                </label>
                <label className="flex items-center gap-2 text-sm" style={{ color: C.text }}>
                  <input
                    type="checkbox"
                    checked={form.provides_own_trailer}
                    onChange={(e) => setForm((f) => (f ? { ...f, provides_own_trailer: e.target.checked } : f))}
                  />
                  Provides own trailer
                </label>
                <FormField label="Equipment contribution">
                  <input
                    value={form.equipment_contribution_type}
                    onChange={(e) =>
                      setForm((f) => (f ? { ...f, equipment_contribution_type: e.target.value } : f))
                    }
                    placeholder="company_equipment, driver_truck_only, …"
                    className="w-full rounded-lg border px-3 py-2 text-sm outline-none sm:col-span-2"
                    style={{ borderColor: C.border, background: "var(--trk-bg)", color: C.text }}
                  />
                </FormField>
                <label className="flex items-center gap-2 text-sm" style={{ color: C.text }}>
                  <input
                    type="checkbox"
                    checked={form.insurance_commercial_approved}
                    onChange={(e) =>
                      setForm((f) => (f ? { ...f, insurance_commercial_approved: e.target.checked } : f))
                    }
                  />
                  Commercial insurance approved
                </label>
              </div>
            </section>

            <section className="rounded-2xl border p-5" style={{ borderColor: C.border, background: C.card }}>
              <h2 className="mb-4 font-semibold" style={{ color: C.text }}>
                Employment period & compliance
              </h2>
              <div className="grid gap-4 sm:grid-cols-2">
                <FormField label="Hire date">
                  <input
                    type="date"
                    value={form.hire_date}
                    onChange={(e) => setForm((f) => (f ? { ...f, hire_date: e.target.value } : f))}
                    className="w-full rounded-lg border px-3 py-2 text-sm outline-none"
                    style={{ borderColor: C.border, background: "var(--trk-bg)", color: C.text }}
                  />
                </FormField>
                <FormField label="Termination date">
                  <input
                    type="date"
                    value={form.termination_date}
                    onChange={(e) => setForm((f) => (f ? { ...f, termination_date: e.target.value } : f))}
                    className="w-full rounded-lg border px-3 py-2 text-sm outline-none"
                    style={{ borderColor: C.border, background: "var(--trk-bg)", color: C.text }}
                  />
                </FormField>
                <p className="text-xs sm:col-span-2" style={{ color: C.muted }}>
                  Compliance acknowledged at: {fmtDateTime(detail.application_compliance_acknowledged_at)}
                </p>
              </div>
              <div className="mt-6">
                <SavePersonCoreButton saving={saving} onSave={onSave} />
              </div>
            </section>
            </>
            ) : null}

            {show(["work", "classic"]) ? (
            <section className="rounded-2xl border p-5" style={{ borderColor: C.border, background: C.card }}>
              <h3 className="mb-3 text-sm font-semibold" style={{ color: C.text }}>
                Employment history
              </h3>
              <p className="mb-3 text-xs" style={{ color: C.muted }}>
                Same shape as onboarding intake (`jobs`). Up to 5 positions; blank rows are dropped on save.
              </p>
              <div className="space-y-4">
                {jobs.map((job, i) => (
                  <div
                    key={`job-${i}`}
                    className="rounded-xl border p-4"
                    style={{ borderColor: C.border, background: "var(--trk-bg)" }}
                  >
                    <div className="mb-3 flex items-center justify-between gap-2">
                      <span className="text-xs font-semibold" style={{ color: C.muted }}>
                        Job {i + 1}
                      </span>
                      {jobs.length > 1 ? (
                        <button
                          type="button"
                          className="text-xs text-rose-500"
                          onClick={() => setJobs((j) => j.filter((_, idx) => idx !== i))}
                        >
                          Remove
                        </button>
                      ) : null}
                    </div>
                    <div className="grid gap-3 sm:grid-cols-2">
                      <FormField label="Company">
                        <input
                          value={job.company_name}
                          onChange={(e) =>
                            setJobs((list) =>
                              list.map((row, idx) => (idx === i ? { ...row, company_name: e.target.value } : row)),
                            )
                          }
                          className="w-full rounded-lg border px-3 py-2 text-sm outline-none"
                          style={{ borderColor: C.border, background: C.card, color: C.text }}
                        />
                      </FormField>
                      <FormField label="Position">
                        <input
                          value={job.position_title}
                          onChange={(e) =>
                            setJobs((list) =>
                              list.map((row, idx) => (idx === i ? { ...row, position_title: e.target.value } : row)),
                            )
                          }
                          className="w-full rounded-lg border px-3 py-2 text-sm outline-none"
                          style={{ borderColor: C.border, background: C.card, color: C.text }}
                        />
                      </FormField>
                      <FormField label="Start date">
                        <input
                          type="date"
                          value={job.start_date?.slice(0, 10) ?? ""}
                          onChange={(e) =>
                            setJobs((list) =>
                              list.map((row, idx) => (idx === i ? { ...row, start_date: e.target.value } : row)),
                            )
                          }
                          className="w-full rounded-lg border px-3 py-2 text-sm outline-none"
                          style={{ borderColor: C.border, background: C.card, color: C.text }}
                        />
                      </FormField>
                      <FormField label="End date">
                        <input
                          type="date"
                          value={job.end_date?.slice(0, 10) ?? ""}
                          onChange={(e) =>
                            setJobs((list) =>
                              list.map((row, idx) => (idx === i ? { ...row, end_date: e.target.value } : row)),
                            )
                          }
                          className="w-full rounded-lg border px-3 py-2 text-sm outline-none"
                          style={{ borderColor: C.border, background: C.card, color: C.text }}
                        />
                      </FormField>
                      <FormField label="City / state">
                        <input
                          value={job.city_state}
                          onChange={(e) =>
                            setJobs((list) =>
                              list.map((row, idx) => (idx === i ? { ...row, city_state: e.target.value } : row)),
                            )
                          }
                          className="w-full rounded-lg border px-3 py-2 text-sm outline-none"
                          style={{ borderColor: C.border, background: C.card, color: C.text }}
                        />
                      </FormField>
                      <FormField label="Supervisor name">
                        <input
                          value={job.supervisor_name}
                          onChange={(e) =>
                            setJobs((list) =>
                              list.map((row, idx) => (idx === i ? { ...row, supervisor_name: e.target.value } : row)),
                            )
                          }
                          className="w-full rounded-lg border px-3 py-2 text-sm outline-none"
                          style={{ borderColor: C.border, background: C.card, color: C.text }}
                        />
                      </FormField>
                      <FormField label="Supervisor phone">
                        <input
                          value={job.supervisor_phone}
                          onChange={(e) =>
                            setJobs((list) =>
                              list.map((row, idx) => (idx === i ? { ...row, supervisor_phone: e.target.value } : row)),
                            )
                          }
                          className="w-full rounded-lg border px-3 py-2 text-sm outline-none"
                          style={{ borderColor: C.border, background: C.card, color: C.text }}
                        />
                      </FormField>
                      <FormField label="Reason for leaving">
                        <input
                          value={job.reason_for_leaving}
                          onChange={(e) =>
                            setJobs((list) =>
                              list.map((row, idx) => (idx === i ? { ...row, reason_for_leaving: e.target.value } : row)),
                            )
                          }
                          className="w-full rounded-lg border px-3 py-2 text-sm outline-none sm:col-span-2"
                          style={{ borderColor: C.border, background: C.card, color: C.text }}
                        />
                      </FormField>
                      <FormField label="Subject to FMCSA">
                        <input
                          value={job.subject_to_fmcsa}
                          onChange={(e) =>
                            setJobs((list) =>
                              list.map((row, idx) => (idx === i ? { ...row, subject_to_fmcsa: e.target.value } : row)),
                            )
                          }
                          className="w-full rounded-lg border px-3 py-2 text-sm outline-none"
                          style={{ borderColor: C.border, background: C.card, color: C.text }}
                        />
                      </FormField>
                    </div>
                  </div>
                ))}
                {jobs.length < 5 ? (
                  <button
                    type="button"
                    className="text-xs font-semibold"
                    style={{ color: C.accent }}
                    onClick={() => setJobs((j) => [...j, { ...EMPTY_PEOPLE_JOB }])}
                  >
                    + Add job
                  </button>
                ) : null}
              </div>

              <h3 className="mb-3 mt-8 text-sm font-semibold" style={{ color: C.text }}>
                Personal references
              </h3>
              <p className="mb-3 text-xs" style={{ color: C.muted }}>
                Same shape as onboarding (`refs`). Up to 10 references.
              </p>
              <div className="space-y-4">
                {refs.map((ref, i) => (
                  <div
                    key={`ref-${i}`}
                    className="rounded-xl border p-4"
                    style={{ borderColor: C.border, background: "var(--trk-bg)" }}
                  >
                    <div className="mb-3 flex items-center justify-between gap-2">
                      <span className="text-xs font-semibold" style={{ color: C.muted }}>
                        Reference {i + 1}
                      </span>
                      {refs.length > 1 ? (
                        <button
                          type="button"
                          className="text-xs text-rose-500"
                          onClick={() => setRefs((r) => r.filter((_, idx) => idx !== i))}
                        >
                          Remove
                        </button>
                      ) : null}
                    </div>
                    <div className="grid gap-3 sm:grid-cols-2">
                      <FormField label="Full name">
                        <input
                          value={ref.full_name}
                          onChange={(e) =>
                            setRefs((list) =>
                              list.map((row, idx) => (idx === i ? { ...row, full_name: e.target.value } : row)),
                            )
                          }
                          className="w-full rounded-lg border px-3 py-2 text-sm outline-none"
                          style={{ borderColor: C.border, background: C.card, color: C.text }}
                        />
                      </FormField>
                      <FormField label="Relationship">
                        <input
                          value={ref.relationship}
                          onChange={(e) =>
                            setRefs((list) =>
                              list.map((row, idx) => (idx === i ? { ...row, relationship: e.target.value } : row)),
                            )
                          }
                          className="w-full rounded-lg border px-3 py-2 text-sm outline-none"
                          style={{ borderColor: C.border, background: C.card, color: C.text }}
                        />
                      </FormField>
                      <FormField label="Company">
                        <input
                          value={ref.company}
                          onChange={(e) =>
                            setRefs((list) =>
                              list.map((row, idx) => (idx === i ? { ...row, company: e.target.value } : row)),
                            )
                          }
                          className="w-full rounded-lg border px-3 py-2 text-sm outline-none"
                          style={{ borderColor: C.border, background: C.card, color: C.text }}
                        />
                      </FormField>
                      <FormField label="Phone">
                        <input
                          value={ref.phone}
                          onChange={(e) =>
                            setRefs((list) =>
                              list.map((row, idx) => (idx === i ? { ...row, phone: e.target.value } : row)),
                            )
                          }
                          className="w-full rounded-lg border px-3 py-2 text-sm outline-none"
                          style={{ borderColor: C.border, background: C.card, color: C.text }}
                        />
                      </FormField>
                      <FormField label="Email">
                        <input
                          value={ref.email}
                          onChange={(e) =>
                            setRefs((list) =>
                              list.map((row, idx) => (idx === i ? { ...row, email: e.target.value } : row)),
                            )
                          }
                          className="w-full rounded-lg border px-3 py-2 text-sm outline-none"
                          style={{ borderColor: C.border, background: C.card, color: C.text }}
                        />
                      </FormField>
                      <FormField label="Known duration">
                        <input
                          value={ref.known_duration}
                          onChange={(e) =>
                            setRefs((list) =>
                              list.map((row, idx) => (idx === i ? { ...row, known_duration: e.target.value } : row)),
                            )
                          }
                          className="w-full rounded-lg border px-3 py-2 text-sm outline-none"
                          style={{ borderColor: C.border, background: C.card, color: C.text }}
                        />
                      </FormField>
                    </div>
                  </div>
                ))}
                {refs.length < 10 ? (
                  <button
                    type="button"
                    className="text-xs font-semibold"
                    style={{ color: C.accent }}
                    onClick={() => setRefs((r) => [...r, { ...EMPTY_PEOPLE_REF }])}
                  >
                    + Add reference
                  </button>
                ) : null}
              </div>
              <div className="mt-6">
                <SavePersonCoreButton saving={saving} onSave={onSave} />
              </div>
            </section>
            ) : null}
            {show(["classic"]) ? (
              <>
                <PeopleDocumentsPanel
                  key={`people-docs-step4-classic-${peopleDocsSync}`}
                  personId={detail.id}
                  hasDriverRole={hasActiveDriverRole(detail)}
                  section="step4"
                  onDocumentsMutated={bumpPeopleDocs}
                  agreements={{
                    agree_info_accurate: detail.agree_info_accurate,
                    agree_background_check: detail.agree_background_check,
                    agree_dot_compliance: detail.agree_dot_compliance,
                  }}
                />
                <PersonAgreementsReadOnlySection detail={detail} />
              </>
            ) : null}
            {show(["personal"]) ? (
              <div className="mt-4">
                <SavePersonCoreButton saving={saving} onSave={onSave} />
              </div>
            ) : null}
          </div>

          <div className="space-y-4">
            {show(["access", "classic"]) ? (
              <>
                <PeopleRolesReadOnlySection detail={detail} />
                <div className="pd-card pd-sub">
                  <h3 style={{ margin: "0 0 8px", fontSize: 14, fontWeight: 600, color: C.text }}>Access policy</h3>
                  <p style={{ margin: 0 }}>Workspace access policy preview is not wired. Use Admin → Roles &amp; Permissions.</p>
                  <button type="button" className="pd-btn" disabled title="Not available yet" style={{ marginTop: 10 }}>
                    Change access
                  </button>
                </div>
              </>
            ) : null}

            {show(["work", "classic"]) && jobs.filter(jobRowHasContent).length > 0 ? (
              <section className="rounded-2xl border p-5" style={{ borderColor: C.border, background: C.card }}>
                <h3 className="mb-3 text-sm font-semibold" style={{ color: C.text }}>
                  Work history (from hire)
                </h3>
                <div className="space-y-3">
                  {jobs.filter(jobRowHasContent).map((job, i) => (
                    <div
                      key={`ro-job-${i}`}
                      className="rounded-lg border p-3 text-xs"
                      style={{ borderColor: C.border, background: "var(--trk-bg)" }}
                    >
                      <p className="font-semibold" style={{ color: C.text }}>
                        {[job.company_name, job.position_title].filter(Boolean).join(" · ") || `Job ${i + 1}`}
                      </p>
                      <p className="mt-1" style={{ color: C.muted }}>
                        {[job.start_date?.slice(0, 10), job.end_date?.slice(0, 10)].filter(Boolean).join(" → ") || "—"}
                        {job.city_state ? ` · ${job.city_state}` : ""}
                      </p>
                      <p className="mt-1" style={{ color: C.text }}>
                        Supervisor: {[job.supervisor_name, job.supervisor_phone].filter(Boolean).join(" · ") || "—"}
                      </p>
                      <p className="mt-1" style={{ color: C.text }}>
                        Reason for leaving: {job.reason_for_leaving?.trim() || "—"}
                      </p>
                      <p className="mt-1" style={{ color: C.text }}>
                        Subject to FMCSA: {fmtFmcsa(job.subject_to_fmcsa)}
                      </p>
                    </div>
                  ))}
                </div>
              </section>
            ) : null}

            {show(["work", "classic"]) && refs.filter(refRowHasContent).length > 0 ? (
              <section className="rounded-2xl border p-5" style={{ borderColor: C.border, background: C.card }}>
                <h3 className="mb-3 text-sm font-semibold" style={{ color: C.text }}>
                  References (from hire)
                </h3>
                <div className="space-y-3">
                  {refs.filter(refRowHasContent).map((ref, i) => (
                    <div
                      key={`ro-ref-${i}`}
                      className="rounded-lg border p-3 text-xs"
                      style={{ borderColor: C.border, background: "var(--trk-bg)" }}
                    >
                      <p className="font-semibold" style={{ color: C.text }}>
                        {ref.full_name?.trim() || `Reference ${i + 1}`}
                      </p>
                      <p className="mt-1" style={{ color: C.muted }}>
                        {[ref.relationship, ref.company].filter(Boolean).join(" · ") || "—"}
                      </p>
                      <p className="mt-1" style={{ color: C.text }}>
                        {[ref.phone, ref.email].filter(Boolean).join(" · ") || "—"}
                      </p>
                      <p className="mt-1" style={{ color: C.text }}>
                        Known: {ref.known_duration?.trim() || "—"}
                      </p>
                    </div>
                  ))}
                </div>
              </section>
            ) : null}

            {show(["employment", "classic"]) ? (
            <>
            <section className="rounded-2xl border p-5" style={{ borderColor: C.border, background: C.card }}>
              <h3 className="mb-3 text-sm font-semibold" style={{ color: C.text }}>
                Driver profile (license)
              </h3>
              {!hasActiveDriverRole(detail) ? (
                <p className="text-xs" style={{ color: C.muted }}>
                  This person does not have an active DRIVER role. Activate or assign the role before editing license fields.
                </p>
              ) : (
                <>
                  {!detail.driver_profile && (
                    <p className="mb-3 text-xs" style={{ color: C.muted }}>
                      No driver profile row yet — saving will create one.
                    </p>
                  )}
                  <div className="space-y-3 text-xs">
                    <FormField label="License number">
                      <input
                        value={driverForm.license_number}
                        onChange={(e) => setDriverForm((f) => (f ? { ...f, license_number: e.target.value } : f))}
                        className="w-full rounded-lg border px-3 py-2 font-mono text-sm outline-none"
                        style={{ borderColor: C.border, background: "var(--trk-bg)", color: C.text }}
                      />
                    </FormField>
                    <FormField label="Issuing region (state/province)">
                      <input
                        value={driverForm.license_region}
                        onChange={(e) => setDriverForm((f) => (f ? { ...f, license_region: e.target.value } : f))}
                        className="w-full rounded-lg border px-3 py-2 text-sm outline-none"
                        style={{ borderColor: C.border, background: "var(--trk-bg)", color: C.text }}
                      />
                    </FormField>
                    <FormField label="Expiry">
                      <input
                        type="date"
                        value={driverForm.license_expiry}
                        onChange={(e) => setDriverForm((f) => (f ? { ...f, license_expiry: e.target.value } : f))}
                        className="w-full rounded-lg border px-3 py-2 text-sm outline-none"
                        style={{ borderColor: C.border, background: "var(--trk-bg)", color: C.text }}
                      />
                    </FormField>
                    <label className="flex cursor-pointer items-center gap-2 text-sm" style={{ color: C.muted }}>
                      <input
                        type="checkbox"
                        checked={driverForm.is_active}
                        onChange={(e) => setDriverForm((f) => (f ? { ...f, is_active: e.target.checked } : f))}
                        className="rounded border"
                        style={{ borderColor: C.border }}
                      />
                      Driver profile active
                    </label>
                  </div>
                  <div className="mt-4">
                    <button
                      type="button"
                      disabled={savingDriver}
                      onClick={() => void onSaveDriverProfile()}
                      className="rounded-lg px-5 py-2 text-sm font-bold text-[var(--trk-bg)] disabled:opacity-50"
                      style={{ background: C.accent }}
                    >
                      {savingDriver ? "Saving…" : "Save license"}
                    </button>
                  </div>
                  <p className="mt-3 text-[11px] leading-relaxed" style={{ color: "var(--trk-text-muted)" }}>
                    Updates the canonical <span className="font-mono">driver_profiles</span> row and copies license fields onto active operational{" "}
                    <span className="font-mono">drivers</span> rows for this person.
                  </p>
                </>
              )}
            </section>

            <section className="rounded-2xl border p-5" style={{ borderColor: C.border, background: C.card }}>
              <h3 className="mb-3 text-sm font-semibold" style={{ color: C.text }}>
                Role-attached configuration (driver)
              </h3>
              <p className="mb-3 text-xs leading-relaxed" style={{ color: C.muted }}>
                Classification and equipment rules for the <strong className="font-normal">driver</strong> role live on{" "}
                <span className="font-mono">driver_person_extensions</span> — not on <span className="font-mono">people</span>. Edit here
                as the maintained path; onboarding is workflow only.
              </p>
              {!hasActiveDriverRole(detail) ? (
                <div className="rounded-lg border border-amber-500/25 bg-amber-500/10 px-3 py-2 text-xs text-amber-100/90">
                  <strong className="font-semibold">Editing blocked:</strong> this person needs an <strong>active</strong> DRIVER role before
                  role-attached configuration can be saved. Assign the role, then return here — first save will create the extension row if
                  none exists.
                </div>
              ) : (
                <DriverPersonExtensionAdminPanel
                  key={`people-dpe-${id}`}
                  mode="people"
                  personId={id}
                  editable
                  onAfterPersist={() => void load()}
                />
              )}
            </section>

            <section className="rounded-2xl border p-5" style={{ borderColor: C.border, background: C.card }}>
              <h3 className="mb-3 text-sm font-semibold" style={{ color: C.text }}>
                Operational driver
              </h3>
              {detail.operational_drivers.length === 0 ? (
                <p className="text-xs" style={{ color: C.muted }}>
                  No dispatch roster row for this person.
                </p>
              ) : (
                <ul className="space-y-2 text-xs" style={{ color: C.muted }}>
                  {detail.operational_drivers.map((d) => (
                    <li key={d.driver_id} className="font-mono">
                      Driver #{d.driver_id}
                      {d.is_active ? "" : " (inactive)"}
                      {d.payee_id != null ? ` · payee #${d.payee_id}` : ""}
                    </li>
                  ))}
                </ul>
              )}
              <p className="mt-3 text-[11px]" style={{ color: "var(--trk-text-muted)" }}>
                Name/phone/email on roster rows update when you save core fields here (canonical <span className="font-mono">people</span>).
              </p>
            </section>

            <section className="rounded-2xl border p-5" style={{ borderColor: C.border, background: C.card }}>
              <h3 className="mb-3 text-sm font-semibold" style={{ color: C.text }}>
                Compensation
              </h3>
              <p className="mb-3 text-xs leading-relaxed" style={{ color: C.muted }}>
                Pay model and rates are stored on the tenant <span className="font-mono">payees</span> and{" "}
                <span className="font-mono">compensation_profiles</span> linked from the active operational driver row — not on{" "}
                <span className="font-mono">people</span>.
              </p>
              {!hasActiveOperationalDriver(detail) ? (
                <div className="rounded-lg border border-amber-500/25 bg-amber-500/10 px-3 py-2 text-xs text-amber-100/90">
                  <strong className="font-semibold">Editing blocked:</strong> this person has no <strong>active</strong> operational{" "}
                  <span className="font-mono">drivers</span> row. Create or activate a roster driver linked to this person (and ensure{" "}
                  <span className="font-mono">drivers.payee_id</span> is set, or save driver classification first so a payee can be
                  bootstrapped) before correcting compensation here.
                </div>
              ) : (
                <>
                  <div className="mb-3 text-[11px] leading-relaxed" style={{ color: "var(--trk-text-muted)" }}>
                    If <span className="font-mono">payee_id</span> is empty on the roster row, saving below requires a{" "}
                    <span className="font-mono">driver_person_extensions</span> row (driver classification) so worker type is known when
                    creating the payee.
                  </div>
                  <DriverCompensationSetupAdminPanel
                    key={`people-comp-${id}`}
                    mode="person"
                    personId={id}
                    editable
                    onAfterPersist={() => void load()}
                  />
                </>
              )}
              {detail.latest_application && (
                <Link
                  className="mt-4 inline-block text-xs font-medium hover:underline"
                  style={{ color: C.accent }}
                  to={OPS.DRIVER_ONBOARDING_REVIEW_DETAIL(detail.latest_application.id)}
                >
                  Open linked onboarding application (workflow history) →
                </Link>
              )}
            </section>
            </>
            ) : null}

            {show(["activity", "classic"]) ? (
            <section className="rounded-2xl border p-5" style={{ borderColor: C.border, background: C.card }}>
              <h3 className="mb-2 text-sm font-semibold" style={{ color: C.text }}>
                Correction history
              </h3>
              <p className="mb-3 text-xs leading-relaxed" style={{ color: C.muted }}>
                Changes made from this People workspace (core, profile, compensation, and role-attached configuration). Workflow-only
                onboarding edits are not listed here unless they used the same audit actions.
              </p>
              {auditEntries.length === 0 ? (
                <p className="text-xs" style={{ color: C.muted }}>
                  {loading ? "Loading…" : "No recorded maintenance changes yet."}
                </p>
              ) : (
                <div className="max-h-[480px] space-y-3 overflow-y-auto pr-1">
                  {auditEntries.map((a) => (
                    <div
                      key={a.id}
                      className="rounded-lg border p-3 text-xs"
                      style={{ borderColor: C.border, background: "var(--trk-bg)" }}
                    >
                      <div className="font-semibold" style={{ color: C.text }}>
                        {peopleMaintenanceAuditActionLabel(a.action)}
                      </div>
                      <div className="mt-0.5" style={{ color: C.muted }}>
                        {new Date(a.created_at).toLocaleString()}
                      </div>
                      <div className="mt-0.5" style={{ color: C.muted }}>
                        Actor:{" "}
                        {a.actor_email?.trim()
                          ? a.actor_email
                          : a.actor_user_id != null
                            ? `Platform member #${a.actor_user_id}`
                            : "—"}
                      </div>
                      {a.changed_keys.length > 0 && (
                        <div className="mt-2 text-[11px]" style={{ color: "var(--trk-text-muted)" }}>
                          Fields: <span className="font-mono text-[var(--trk-text-muted)]">{a.changed_keys.join(", ")}</span>
                        </div>
                      )}
                      {Object.keys(a.snapshot).length > 0 && (
                        <div className="mt-2 space-y-1 border-t pt-2" style={{ borderColor: C.border }}>
                          {Object.entries(a.snapshot).map(([field, raw]) => {
                            const delta = raw as { before?: unknown; after?: unknown };
                            return (
                              <div key={field} className="font-mono text-[11px] leading-snug" style={{ color: C.muted }}>
                                <span style={{ color: C.text }}>{field}</span>: {formatAuditValue(delta.before)} →{" "}
                                {formatAuditValue(delta.after)}
                              </div>
                            );
                          })}
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </section>
            ) : null}

            {show(["groups", "classic"]) ? (
              <div className="pd-card pd-sub">
                <p style={{ margin: 0 }}>Person groups are not configured in this tenant. No groups table exists yet.</p>
              </div>
            ) : null}
          </div>
        </div>
        ) : null}
      </div>
    </div>
  );
}

/** Classic list + detail without Directory shell (parity reference until cutover). */
export function LegacyPeopleWorkspaceRoutes() {
  return (
    <Routes>
      <Route index element={<PeopleListView />} />
      <Route path=":personId" element={<PersonDetailView />} />
    </Routes>
  );
}

export default function PeopleWorkspacePage() {
  return (
    <Routes>
      <Route path="legacy/*" element={<LegacyPeopleWorkspaceRoutes />} />
      <Route path="*" element={<PeopleDirectoryRoutes />} />
    </Routes>
  );
}
