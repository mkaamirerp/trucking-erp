import { Fragment, useCallback, useEffect, useMemo, useState } from "react";
import {
  fetchRbacAudit,
  fetchRbacMatrix,
  postRbacPolicy,
  postRbacSeed,
  putRbacPolicy,
  policyLockedUserMessage,
  RbacApiError,
  stalePolicyUserMessage,
  type RbacAuditEntry,
  type RbacMatrixItem,
  type RbacMatrixResponse,
  type RbacPolicy,
} from "../api/rbacAdmin";

type DraftMap = Record<number, Record<string, string>>;

function defaultCell(item: RbacMatrixItem): string {
  return item.type === "L" ? "None" : "Off";
}

function cellLabel(item: RbacMatrixItem, value: string): string {
  if (item.type === "X") return "Locked";
  if (item.type === "S") return value === "On" ? "On" : "Off";
  return value;
}

function cycleCell(item: RbacMatrixItem, value: string): string {
  if (item.type === "X") return value;
  if (item.type === "S") return value === "On" ? "Off" : "On";
  if (value === "None") return "View";
  if (value === "View") return "Edit";
  return "None";
}

function policyCells(policy: RbacPolicy, drafts: DraftMap): Record<string, string> {
  return drafts[policy.id] ?? policy.cells;
}

function policyDiffs(
  policy: RbacPolicy,
  items: RbacMatrixItem[],
  drafts: DraftMap,
): { item: RbacMatrixItem; from: string; to: string }[] {
  const draft = drafts[policy.id];
  if (!draft) return [];
  const out: { item: RbacMatrixItem; from: string; to: string }[] = [];
  for (const it of items) {
    if (it.type === "X") continue;
    const from = policy.cells[it.id] ?? defaultCell(it);
    const to = draft[it.id] ?? from;
    if (from !== to) out.push({ item: it, from, to });
  }
  return out;
}

function allDiffs(
  policies: RbacPolicy[],
  items: RbacMatrixItem[],
  drafts: DraftMap,
): { policy: RbacPolicy; item: RbacMatrixItem; from: string; to: string }[] {
  const out: { policy: RbacPolicy; item: RbacMatrixItem; from: string; to: string }[] = [];
  for (const p of policies) {
    for (const d of policyDiffs(p, items, drafts)) {
      out.push({ policy: p, ...d });
    }
  }
  return out;
}

function uniquePolicyName(base: string, policies: RbacPolicy[]): string {
  const taken = new Set(policies.map((p) => p.name.toLowerCase()));
  let name = base;
  let i = 2;
  while (taken.has(name.toLowerCase())) {
    name = `${base} ${i}`;
    i += 1;
  }
  return name;
}

function formatAuditWhen(iso: string): string {
  try {
    const d = new Date(iso);
    return d.toLocaleString(undefined, {
      month: "short",
      day: "numeric",
      hour: "numeric",
      minute: "2-digit",
    });
  } catch {
    return iso;
  }
}

function LockIcon() {
  return (
    <svg
      className="mx-auto h-4 w-4 text-[var(--trk-text-muted)]"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      aria-hidden
    >
      <rect x="5" y="11" width="14" height="9" rx="2" />
      <path d="M8 11V8a4 4 0 018 0v3" />
    </svg>
  );
}

function CellDisplay({ item, value }: { item: RbacMatrixItem; value: string }) {
  if (item.type === "X") return <LockIcon />;
  if (item.type === "S") {
    return value === "On" ? (
      <span className="inline-block min-w-[50px] rounded-md bg-[var(--trk-accent)] px-2 py-0.5 text-xs font-semibold text-[var(--trk-btn-text)]">
        On
      </span>
    ) : (
      <span className="inline-block min-w-[50px] text-xs font-normal text-[var(--trk-text-muted)]">—</span>
    );
  }
  if (value === "None") {
    return <span className="inline-block min-w-[50px] text-xs font-normal text-[var(--trk-text-muted)]">—</span>;
  }
  if (value === "View") {
    return (
      <span className="inline-block min-w-[50px] rounded-md bg-[var(--trk-surface-2)] px-2 py-0.5 text-xs font-semibold text-[var(--trk-accent)]">
        View
      </span>
    );
  }
  return (
    <span className="inline-block min-w-[50px] rounded-md bg-[var(--trk-accent)] px-2 py-0.5 text-xs font-semibold text-[var(--trk-btn-text)]">
      {value}
    </span>
  );
}

export default function AdminRolesPage() {
  const [loading, setLoading] = useState(true);
  const [notInstalled, setNotInstalled] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [matrix, setMatrix] = useState<RbacMatrixResponse | null>(null);
  const [drafts, setDrafts] = useState<DraftMap>({});
  const [area, setArea] = useState("All");
  const [search, setSearch] = useState("");
  const [diffOnly, setDiffOnly] = useState(false);
  const [modal, setModal] = useState<"audit" | "review" | "new" | null>(null);
  const [toast, setToast] = useState<string | null>(null);
  const [newName, setNewName] = useState("");
  const [newFromId, setNewFromId] = useState<number | "">("");
  const [newError, setNewError] = useState("");
  const [auditRows, setAuditRows] = useState<RbacAuditEntry[]>([]);
  const [auditLoading, setAuditLoading] = useState(false);
  const [seedBusy, setSeedBusy] = useState(false);
  const [saveBusy, setSaveBusy] = useState(false);
  const [actionBusy, setActionBusy] = useState(false);

  const showToast = useCallback((msg: string) => {
    setToast(msg);
    window.setTimeout(() => setToast(null), 2600);
  }, []);

  const loadMatrix = useCallback(async () => {
    setLoadError(null);
    setNotInstalled(false);
    try {
      const data = await fetchRbacMatrix();
      setMatrix(data);
      setDrafts({});
      setNewFromId((prev) => (prev === "" ? (data.policies[0]?.id ?? "") : prev));
    } catch (err) {
      if (err instanceof RbacApiError && err.code === "RBAC_NOT_INSTALLED") {
        setNotInstalled(true);
        setMatrix(null);
      } else {
        setLoadError(err instanceof Error ? err.message : "Failed to load roles");
      }
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadMatrix();
  }, [loadMatrix]);

  useEffect(() => {
    if (modal !== "audit") return;
    setAuditLoading(true);
    fetchRbacAudit()
      .then((r) => setAuditRows(r.items))
      .catch(() => setAuditRows([]))
      .finally(() => setAuditLoading(false));
  }, [modal]);

  const items = matrix?.items ?? [];
  const policies = matrix?.policies ?? [];

  const areas = useMemo(() => {
    const seen = new Set<string>();
    const out = ["All"];
    for (const it of items) {
      if (!seen.has(it.area)) {
        seen.add(it.area);
        out.push(it.area);
      }
    }
    return out;
  }, [items]);

  const visibleItems = useMemo(() => {
    const q = search.trim().toLowerCase();
    return items.filter((it) => {
      if (area !== "All" && it.area !== area) return false;
      if (q && !(it.name + " " + it.description).toLowerCase().includes(q)) return false;
      if (diffOnly && it.type !== "X") {
        if (policies.length === 0) return true;
        const first = policyCells(policies[0], drafts)[it.id] ?? defaultCell(it);
        const same = policies.every(
          (p) => (policyCells(p, drafts)[it.id] ?? defaultCell(it)) === first,
        );
        if (same) return false;
      }
      return true;
    });
  }, [items, area, search, diffOnly, policies, drafts]);

  const diffs = useMemo(() => allDiffs(policies, items, drafts), [policies, items, drafts]);

  const handleCellClick = (policy: RbacPolicy, item: RbacMatrixItem) => {
    if (policy.locked || policy.kind !== "custom") return;
    setDrafts((prev) => {
      const base = { ...(prev[policy.id] ?? policy.cells) };
      const cur = base[item.id] ?? policy.cells[item.id] ?? defaultCell(item);
      base[item.id] = cycleCell(item, cur);
      const next = { ...prev, [policy.id]: base };
      const stillDirty = policyDiffs(policy, items, next).length > 0;
      if (!stillDirty) {
        const copy = { ...next };
        delete copy[policy.id];
        return copy;
      }
      return next;
    });
  };

  const handleDiscard = () => setDrafts({});

  const handleSeed = async () => {
    setSeedBusy(true);
    try {
      const r = await postRbacSeed();
      await loadMatrix();
      showToast(
        r.created.length
          ? `Created ${r.created.length} default ${r.created.length === 1 ? "policy" : "policies"}.`
          : "Default policies were already set up.",
      );
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Seed failed");
    } finally {
      setSeedBusy(false);
    }
  };

  const handleCopy = async (policy: RbacPolicy) => {
    setActionBusy(true);
    try {
      const name = uniquePolicyName(`${policy.name} copy`, policies);
      const created = await postRbacPolicy({ name, copy_from_policy_id: policy.id });
      await loadMatrix();
      showToast(`Created ${created.name}. Click its cells to change it.`);
    } catch (err) {
      if (err instanceof RbacApiError && err.code === "POLICY_NAME_CONFLICT") {
        showToast("A policy with that name already exists.");
      } else {
        showToast(err instanceof Error ? err.message : "Copy failed");
      }
    } finally {
      setActionBusy(false);
    }
  };

  const handleCreatePolicy = async () => {
    const name = newName.trim();
    if (!name) {
      setNewError("Give the policy a name.");
      return;
    }
    if (policies.some((p) => p.name.toLowerCase() === name.toLowerCase())) {
      setNewError("A policy with that name already exists.");
      return;
    }
    const fromId = typeof newFromId === "number" ? newFromId : policies[0]?.id;
    if (!fromId) return;
    setActionBusy(true);
    setNewError("");
    try {
      await postRbacPolicy({ name, copy_from_policy_id: fromId });
      setModal(null);
      setNewName("");
      await loadMatrix();
      showToast(`Created ${name}.`);
    } catch (err) {
      if (err instanceof RbacApiError && err.code === "POLICY_NAME_CONFLICT") {
        setNewError("A policy with that name already exists.");
      } else {
        setNewError(err instanceof Error ? err.message : "Create failed");
      }
    } finally {
      setActionBusy(false);
    }
  };

  const handleSave = async () => {
    if (!matrix) return;
    setSaveBusy(true);
    try {
      const byPolicy = new Map<number, typeof diffs>();
      for (const d of diffs) {
        const list = byPolicy.get(d.policy.id) ?? [];
        list.push(d);
        byPolicy.set(d.policy.id, list);
      }
      for (const [policyId, changes] of byPolicy) {
        const policy = policies.find((p) => p.id === policyId);
        if (!policy) continue;
        const cells: Record<string, string> = {};
        for (const c of changes) {
          cells[c.item.id] = c.to;
        }
        try {
          await putRbacPolicy(policyId, {
            cells,
            expected_updated_at: policy.updated_at,
          });
        } catch (err) {
          if (err instanceof RbacApiError && err.code === "STALE_POLICY") {
            showToast(stalePolicyUserMessage());
            setModal(null);
            setDrafts({});
            await loadMatrix();
            return;
          }
          if (err instanceof RbacApiError && err.code === "POLICY_LOCKED") {
            showToast(policyLockedUserMessage(err.message));
            return;
          }
          throw err;
        }
      }
      setModal(null);
      setDrafts({});
      await loadMatrix();
      showToast(`Saved ${diffs.length}${diffs.length === 1 ? " change" : " changes"}. Recorded in the audit log.`);
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Save failed");
    } finally {
      setSaveBusy(false);
    }
  };

  const openNewModal = () => {
    setNewError("");
    setNewName("");
    setNewFromId(policies[0]?.id ?? "");
    setModal("new");
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center py-16 text-[var(--trk-text-muted)]">
        Loading roles & permissions…
      </div>
    );
  }

  if (notInstalled) {
    return (
      <div className="mx-auto max-w-xl py-16 text-center">
        <h1 className="font-['Barlow_Condensed'] text-3xl font-bold text-[var(--trk-text)]">
          Roles & Permissions
        </h1>
        <p className="mt-4 text-[var(--trk-text-muted)]">
          Roles are not set up for this workspace yet. Contact support.
        </p>
      </div>
    );
  }

  if (loadError) {
    return (
      <div className="rounded-lg border border-red-900/50 bg-red-950/20 p-4 text-red-400">{loadError}</div>
    );
  }

  if (!matrix) return null;

  const emptyPolicies = policies.length === 0;

  return (
    <div className="pb-28">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="font-['Barlow_Condensed'] text-3xl font-bold tracking-tight text-[var(--trk-text)]">
            Roles & Permissions
          </h1>
          <p className="mt-2 max-w-2xl text-sm text-[var(--trk-text-muted)]">
            Every permission against every policy, on one screen. Change a custom policy by clicking its cells.
            Changes apply to this workspace only and are recorded in the audit log.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            className="rounded-lg border border-[var(--trk-border-strong)] bg-[var(--trk-surface)] px-4 py-2 text-sm font-medium text-[var(--trk-text)] hover:border-[var(--trk-text-muted)]"
            onClick={() => setModal("audit")}
          >
            Audit log
          </button>
          <button
            type="button"
            className="rounded-lg bg-[var(--trk-accent)] px-4 py-2 text-sm font-semibold text-[var(--trk-btn-text)] hover:opacity-95 disabled:opacity-50"
            onClick={openNewModal}
            disabled={emptyPolicies || actionBusy}
          >
            New custom role
          </button>
        </div>
      </div>

      {!emptyPolicies && (
        <div className="mt-6 flex flex-wrap items-center gap-3">
          <input
            type="search"
            className="w-full max-w-xs rounded-lg border border-[var(--trk-border-strong)] bg-[var(--trk-surface)] px-3 py-2 text-sm text-[var(--trk-text)]"
            placeholder="Search permissions"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            aria-label="Search permissions"
          />
          <div className="flex flex-wrap gap-1.5">
            {areas.map((a) => (
              <button
                key={a}
                type="button"
                aria-pressed={area === a}
                className={
                  area === a
                    ? "rounded-full bg-[var(--trk-accent)] px-3 py-1 text-xs font-semibold text-[var(--trk-btn-text)]"
                    : "rounded-full border border-[var(--trk-border-strong)] px-3 py-1 text-xs text-[var(--trk-text-muted)]"
                }
                onClick={() => setArea(a)}
              >
                {a}
              </button>
            ))}
          </div>
          <label className="ml-auto flex items-center gap-2 text-xs text-[var(--trk-text-muted)]">
            <input
              type="checkbox"
              checked={diffOnly}
              onChange={(e) => setDiffOnly(e.target.checked)}
              className="h-4 w-4 accent-[var(--trk-accent)]"
            />
            Show only rows that differ
          </label>
        </div>
      )}

      <div className="mt-4 overflow-hidden rounded-2xl border border-[var(--trk-border)] bg-[var(--trk-surface)]">
        {emptyPolicies ? (
          <div className="px-6 py-14 text-center">
            <p className="text-[var(--trk-text-muted)]">No policies yet. Set up the default policy set to get started.</p>
            <button
              type="button"
              className="mt-6 rounded-lg bg-[var(--trk-accent)] px-5 py-2.5 text-sm font-semibold text-[var(--trk-btn-text)] disabled:opacity-50"
              onClick={() => void handleSeed()}
              disabled={seedBusy}
            >
              Set up default policies
            </button>
          </div>
        ) : visibleItems.length === 0 ? (
          <div className="px-6 py-12 text-center text-[var(--trk-text-muted)]">
            No permissions match. Clear the search or filters.
          </div>
        ) : (
          <>
            <div className="max-w-full overflow-x-auto">
              <table className="min-w-[980px] w-full table-fixed border-separate border-spacing-0">
                <colgroup>
                  <col className="w-[290px]" />
                  {policies.map((p) => (
                    <col key={p.id} />
                  ))}
                  <col className="w-[90px]" />
                </colgroup>
                <thead>
                  <tr>
                    <th
                      scope="col"
                      className="sticky left-0 top-0 z-[3] border-b border-[var(--trk-border-strong)] bg-[var(--trk-surface)] px-5 py-3 text-left text-[11px] font-medium uppercase tracking-wider text-[var(--trk-text-muted)]"
                    >
                      Permission
                    </th>
                    {policies.map((p) => {
                      const dirty = policyDiffs(p, items, drafts).length > 0;
                      return (
                        <th
                          key={p.id}
                          scope="col"
                          className="sticky top-0 z-[2] border-b border-[var(--trk-border-strong)] bg-[var(--trk-surface)] px-2 py-3 text-center align-top"
                          title={p.name}
                        >
                          <div className="flex flex-col items-center gap-1">
                            <span className="flex items-center gap-1 text-sm font-semibold text-[var(--trk-text)]">
                              {p.name}
                              {dirty ? (
                                <span
                                  className="inline-block h-1.5 w-1.5 rounded-full bg-[var(--trk-accent)]"
                                  title="Unsaved changes"
                                />
                              ) : null}
                            </span>
                            <span className="text-[11px] font-normal text-[var(--trk-text-muted)]">
                              {p.kind === "custom" ? "Custom" : "System"} · {p.member_count}
                            </span>
                            <div className="mt-1 flex gap-1">
                              <button
                                type="button"
                                className="rounded-md border border-[var(--trk-border-strong)] px-1.5 py-0.5 text-[11px] text-[var(--trk-text-muted)] hover:text-[var(--trk-text)] disabled:opacity-40"
                                onClick={() => void handleCopy(p)}
                                disabled={actionBusy}
                              >
                                Copy
                              </button>
                              <button
                                type="button"
                                className="rounded-md border border-[var(--trk-border-strong)] px-1.5 py-0.5 text-[11px] text-[var(--trk-text-muted)] opacity-40"
                                disabled
                                title="View as (coming soon)"
                              >
                                View as
                              </button>
                            </div>
                          </div>
                        </th>
                      );
                    })}
                    <th
                      scope="col"
                      className="sticky top-0 z-[2] border-b border-[var(--trk-border-strong)] bg-[var(--trk-surface)] px-2 py-3"
                    >
                      <button
                        type="button"
                        className="rounded-md border border-[var(--trk-border-strong)] px-2 py-1 text-[11px] text-[var(--trk-text-muted)]"
                        onClick={openNewModal}
                      >
                        + New
                      </button>
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {visibleItems.map((it, idx) => {
                    const showArea =
                      idx === 0 || visibleItems[idx - 1]?.area !== it.area;
                    return (
                      <Fragment key={it.id}>
                        {showArea ? (
                          <tr>
                            <th
                              colSpan={policies.length + 2}
                              scope="colgroup"
                              className="border-b border-[var(--trk-border)] bg-[var(--trk-bg)] px-5 py-2 text-left text-[11px] font-medium uppercase tracking-wider text-[var(--trk-text-muted)]"
                            >
                              {it.area}
                            </th>
                          </tr>
                        ) : null}
                        <tr className="hover:bg-white/[0.02]">
                          <th
                            scope="row"
                            className="sticky left-0 z-[1] border-b border-[var(--trk-border)] bg-[var(--trk-surface)] px-5 py-2 text-left text-sm font-medium text-[var(--trk-text)]"
                            title={it.description}
                          >
                            {it.name}
                            {it.tag ? (
                              <span className="ml-2 rounded bg-[var(--trk-surface-2)] px-1.5 py-0.5 text-[9px] font-semibold uppercase italic text-[var(--trk-accent)]">
                                {it.tag}
                              </span>
                            ) : null}
                            {it.known_gap ? (
                              <span className="ml-2 inline-block whitespace-nowrap rounded bg-[var(--trk-warning)]/15 px-1.5 py-0.5 text-[9px] font-semibold leading-none text-[var(--trk-warning)]">
                                Not enforced yet
                              </span>
                            ) : null}
                          </th>
                          {policies.map((p) => {
                            const cells = policyCells(p, drafts);
                            const val = cells[it.id] ?? p.cells[it.id] ?? defaultCell(it);
                            const baseline = p.cells[it.id] ?? defaultCell(it);
                            const changed = val !== baseline;
                            const editable = it.type !== "X" && p.kind === "custom" && !p.locked;
                            return (
                              <td
                                key={p.id}
                                className={`border-b border-[var(--trk-border)] ${changed ? "bg-[var(--trk-accent)]/10" : ""}`}
                              >
                                {it.type === "X" ? (
                                  <div className="flex min-h-[38px] items-center justify-center">
                                    <LockIcon />
                                  </div>
                                ) : (
                                  <button
                                    type="button"
                                    className="flex min-h-[38px] w-full items-center justify-center disabled:cursor-default"
                                    disabled={!editable}
                                    aria-label={`${it.name}, ${p.name}: ${cellLabel(it, val)}${editable ? ". Click to change." : ". Locked."}`}
                                    onClick={() => handleCellClick(p, it)}
                                  >
                                    <CellDisplay item={it} value={val} />
                                  </button>
                                )}
                              </td>
                            );
                          })}
                          <td className="border-b border-[var(--trk-border)]" />
                        </tr>
                      </Fragment>
                    );
                  })}
                </tbody>
              </table>
            </div>
            <div className="flex flex-wrap gap-4 border-t border-[var(--trk-border)] px-5 py-3 text-xs text-[var(--trk-text-muted)]">
              <span>
                <span className="mr-1 inline-block min-w-[42px] rounded-md bg-[var(--trk-accent)] px-1 py-0.5 text-center font-semibold text-[var(--trk-btn-text)]">
                  Edit
                </span>
                view and change
              </span>
              <span>
                <span className="mr-1 inline-block min-w-[42px] rounded-md bg-[var(--trk-surface-2)] px-1 py-0.5 text-center font-semibold text-[var(--trk-accent)]">
                  View
                </span>
                read only
              </span>
              <span>
                <span className="mr-1 inline-block text-[var(--trk-text-muted)]">—</span> none / off
              </span>
              <span className="text-[var(--trk-text-muted)]">
                System policies are locked. Click Copy to make a version you can change, then click any cell.
              </span>
            </div>
          </>
        )}
      </div>

      {!emptyPolicies && (
        <div
          className={`fixed inset-x-0 bottom-0 z-20 border-t border-[var(--trk-border-strong)] bg-[var(--trk-surface)] px-4 py-3 ${
            diffs.length ? "" : "opacity-90"
          }`}
        >
          <div className="mx-auto flex max-w-[1320px] flex-wrap items-center justify-between gap-3">
            <span className={`min-w-0 flex-1 text-sm ${diffs.length ? "text-[var(--trk-accent)]" : "text-[var(--trk-text-muted)]"}`}>
              {diffs.length
                ? `${diffs.length} unsaved change${diffs.length === 1 ? "" : "s"}: ${diffs
                    .slice(0, 3)
                    .map((d) => `${d.policy.name} – ${d.item.name} (${cellLabel(d.item, d.from)} to ${cellLabel(d.item, d.to)})`)
                    .join(", ")}${diffs.length > 3 ? ` and ${diffs.length - 3} more` : ""}`
                : "No unsaved changes."}
            </span>
            <div className="flex gap-2">
              <button
                type="button"
                className="rounded-lg border border-[var(--trk-border-strong)] px-3 py-1.5 text-sm disabled:opacity-40"
                disabled={!diffs.length}
                onClick={handleDiscard}
              >
                Discard
              </button>
              <button
                type="button"
                className="rounded-lg bg-[var(--trk-accent)] px-3 py-1.5 text-sm font-semibold text-[var(--trk-btn-text)] disabled:opacity-40"
                disabled={!diffs.length || saveBusy}
                onClick={() => setModal("review")}
              >
                Review & save
              </button>
            </div>
          </div>
        </div>
      )}

      {modal === "review" && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-5"
          role="presentation"
          onClick={(e) => {
            if (e.target === e.currentTarget) setModal(null);
          }}
        >
          <div className="max-h-[90vh] w-full max-w-lg overflow-auto rounded-2xl border border-[var(--trk-border-strong)] bg-[var(--trk-surface)]" role="dialog" aria-modal aria-label="Review changes">
            <header className="sticky top-0 flex items-center justify-between border-b border-[var(--trk-border)] bg-[var(--trk-surface)] px-5 py-4">
              <h3 className="font-['Barlow_Condensed'] text-xl font-bold text-[var(--trk-text)]">Review changes</h3>
              <button type="button" className="text-2xl text-[var(--trk-text-muted)]" onClick={() => setModal(null)} aria-label="Close">
                ×
              </button>
            </header>
            <div className="px-5 py-4">
              <p className="text-sm text-[var(--trk-text-muted)]">
                Changes apply immediately to everyone who has the policy, and are recorded in the audit log.
              </p>
              {Array.from(
                diffs.reduce((m, d) => {
                  const list = m.get(d.policy.id) ?? [];
                  list.push(d);
                  m.set(d.policy.id, list);
                  return m;
                }, new Map<number, typeof diffs>()),
              ).map(([pid, rows]) => {
                const pol = policies.find((p) => p.id === pid);
                if (!pol) return null;
                return (
                  <div key={pid}>
                    <div className="mt-4 text-xs font-semibold tracking-wide text-[var(--trk-accent)]">
                      {pol.name} · {pol.member_count} people
                    </div>
                    {rows.map((d, i) => (
                      <div
                        key={d.item.id}
                        className={`flex justify-between gap-3 border-t border-[var(--trk-border)] py-2 text-sm ${i === 0 ? "border-t-0" : ""}`}
                      >
                        <span>{d.item.name}</span>
                        <span>
                          <s className="text-[var(--trk-text-muted)]">{cellLabel(d.item, d.from)}</s>
                          {" → "}
                          <b>{cellLabel(d.item, d.to)}</b>
                        </span>
                      </div>
                    ))}
                  </div>
                );
              })}
            </div>
            <footer className="flex justify-end gap-2 border-t border-[var(--trk-border)] px-5 py-3">
              <button type="button" className="rounded-lg border border-[var(--trk-border-strong)] px-4 py-2 text-sm" onClick={() => setModal(null)}>
                Keep editing
              </button>
              <button
                type="button"
                className="rounded-lg bg-[var(--trk-accent)] px-4 py-2 text-sm font-semibold text-[var(--trk-btn-text)] disabled:opacity-50"
                disabled={saveBusy}
                onClick={() => void handleSave()}
              >
                Save changes
              </button>
            </footer>
          </div>
        </div>
      )}

      {modal === "new" && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-5"
          role="presentation"
          onClick={(e) => {
            if (e.target === e.currentTarget) setModal(null);
          }}
        >
          <div className="w-full max-w-lg rounded-2xl border border-[var(--trk-border-strong)] bg-[var(--trk-surface)]" role="dialog" aria-modal aria-label="New policy">
            <header className="flex items-center justify-between border-b border-[var(--trk-border)] px-5 py-4">
              <h3 className="font-['Barlow_Condensed'] text-xl font-bold">New policy</h3>
              <button type="button" className="text-2xl text-[var(--trk-text-muted)]" onClick={() => setModal(null)} aria-label="Close">
                ×
              </button>
            </header>
            <div className="px-5 py-4">
              <label className="block text-sm text-[var(--trk-text-muted)]" htmlFor="nrName">
                Policy name
              </label>
              <input
                id="nrName"
                className="mt-1 w-full rounded-lg border border-[var(--trk-border-strong)] bg-[var(--trk-bg)] px-3 py-2 text-sm"
                maxLength={40}
                placeholder="For example, Night Dispatcher"
                value={newName}
                onChange={(e) => setNewName(e.target.value)}
              />
              <label className="mt-4 block text-sm text-[var(--trk-text-muted)]" htmlFor="nrFrom">
                Start from
              </label>
              <select
                id="nrFrom"
                className="mt-1 w-full rounded-lg border border-[var(--trk-border-strong)] bg-[var(--trk-bg)] px-3 py-2 text-sm"
                value={newFromId}
                onChange={(e) => setNewFromId(Number(e.target.value))}
              >
                {policies.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name}
                  </option>
                ))}
              </select>
              {newError ? <p className="mt-2 text-sm text-red-400">{newError}</p> : null}
            </div>
            <footer className="flex justify-end gap-2 border-t border-[var(--trk-border)] px-5 py-3">
              <button type="button" className="rounded-lg border border-[var(--trk-border-strong)] px-4 py-2 text-sm" onClick={() => setModal(null)}>
                Cancel
              </button>
              <button
                type="button"
                className="rounded-lg bg-[var(--trk-accent)] px-4 py-2 text-sm font-semibold text-[var(--trk-btn-text)] disabled:opacity-50"
                disabled={actionBusy}
                onClick={() => void handleCreatePolicy()}
              >
                Create policy
              </button>
            </footer>
          </div>
        </div>
      )}

      {modal === "audit" && (
        <div
          className="fixed inset-0 z-50 flex justify-end bg-black/70"
          role="presentation"
          onClick={(e) => {
            if (e.target === e.currentTarget) setModal(null);
          }}
        >
          <div
            className="flex h-full w-full max-w-md flex-col border-l border-[var(--trk-border-strong)] bg-[var(--trk-surface)]"
            role="dialog"
            aria-modal
            aria-label="Audit log"
          >
            <header className="flex items-center justify-between border-b border-[var(--trk-border)] px-5 py-4">
              <h3 className="font-['Barlow_Condensed'] text-xl font-bold">Audit log</h3>
              <button type="button" className="text-2xl text-[var(--trk-text-muted)]" onClick={() => setModal(null)} aria-label="Close">
                ×
              </button>
            </header>
            <div className="flex-1 overflow-auto px-5 py-4">
              {auditLoading ? (
                <p className="text-sm text-[var(--trk-text-muted)]">Loading…</p>
              ) : auditRows.length === 0 ? (
                <p className="text-sm text-[var(--trk-text-muted)]">No RBAC audit entries yet.</p>
              ) : (
                auditRows.map((a) => (
                  <div key={a.id} className="border-t border-[var(--trk-border)] py-3 first:border-t-0">
                    <small className="block text-xs text-[var(--trk-text-muted)]">
                      {formatAuditWhen(a.event_at)} · {a.actor_label}
                    </small>
                    <span className="text-sm text-[var(--trk-text)]">{a.summary || a.action}</span>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      )}

      {toast ? (
        <div className="fixed bottom-24 left-1/2 z-[60] max-w-[calc(100%-2rem)] -translate-x-1/2 rounded-xl bg-[var(--trk-text)] px-4 py-2 text-sm font-medium text-[var(--trk-bg)]" role="status">
          {toast}
        </div>
      ) : null}
    </div>
  );
}
