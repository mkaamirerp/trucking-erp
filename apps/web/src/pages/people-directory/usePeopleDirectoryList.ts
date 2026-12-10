import { useCallback, useEffect, useMemo, useState } from "react";
import { useLocation } from "react-router-dom";
import { listPeopleForWorkspace, type PeopleListItem } from "../../api";
import { useScreenState } from "../../lib/screenState";
import { usePeopleDirectorySearch } from "./PeopleDirectorySearchContext";

const PEOPLE_LIST_ROLE_FILTER_NONE = "__none_active__";
const PEOPLE_LIST_ROLE_FILTER_ALL = "";
const PEOPLE_LIST_ONBOARDING_FILTER_NONE = "__no_application__";
const PEOPLE_LIST_ONBOARDING_FILTER_ALL = "";

export function usePeopleDirectoryList(options?: { includeDisabledDefault?: boolean }) {
  const { query } = usePeopleDirectorySearch();
  const urlStatus = (new URLSearchParams(useLocation().search).get("status") || "").toUpperCase();
  const initialStatus = ["ACTIVE", "SUSPENDED", "DISABLED"].includes(urlStatus) ? urlStatus : "";
  const [items, setItems] = useState<PeopleListItem[]>([]);
  const [roleFilter, setRoleFilter] = useScreenState("people.role", PEOPLE_LIST_ROLE_FILTER_ALL);
  const [onboardingFilter, setOnboardingFilter] = useScreenState("people.application", PEOPLE_LIST_ONBOARDING_FILTER_ALL);
  const [statusFilter, setStatusFilter] = useScreenState<string>("people.status", initialStatus);
  const [includeDisabled, setIncludeDisabled] = useScreenState(
    "people.includeDisabled",
    (options?.includeDisabledDefault ?? false) || initialStatus === "DISABLED",
  );
  // A link with ?status= (Overview tiles) wins over the remembered filter.
  useEffect(() => {
    if (!initialStatus) return;
    setStatusFilter(initialStatus);
    if (initialStatus === "DISABLED") setIncludeDisabled(true);
  }, [initialStatus, setStatusFilter, setIncludeDisabled]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await listPeopleForWorkspace({
        q: query.trim() || undefined,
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
  }, [query, includeDisabled]);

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

  const roleFilteredItems = useMemo(() => {
    let r = items;
    if (roleFilter === PEOPLE_LIST_ROLE_FILTER_NONE) {
      r = r.filter((p) => !(p.active_role_codes && p.active_role_codes.length > 0));
    } else if (roleFilter !== PEOPLE_LIST_ROLE_FILTER_ALL) {
      r = r.filter((p) => (p.active_role_codes ?? []).includes(roleFilter));
    }
    if (statusFilter) {
      r = r.filter((p) => String(p.status || "").toUpperCase() === statusFilter.toUpperCase());
    }
    if (onboardingFilter === PEOPLE_LIST_ONBOARDING_FILTER_NONE) {
      r = r.filter((p) => !p.latest_application);
    } else if (onboardingFilter !== PEOPLE_LIST_ONBOARDING_FILTER_ALL) {
      r = r.filter((p) => p.latest_application?.status === onboardingFilter);
    }
    return r;
  }, [items, roleFilter, statusFilter, onboardingFilter]);

  return {
    items,
    filteredItems: roleFilteredItems,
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
    roleFilterAll: PEOPLE_LIST_ROLE_FILTER_ALL,
    roleFilterNone: PEOPLE_LIST_ROLE_FILTER_NONE,
    onboardingFilterAll: PEOPLE_LIST_ONBOARDING_FILTER_ALL,
    onboardingFilterNone: PEOPLE_LIST_ONBOARDING_FILTER_NONE,
  };
}
