import { useMemo, useState } from "react";
import {
  putRbacMemberLimits,
  putRbacMemberPolicies,
  RbacApiError,
  rbacErrorUserMessage,
  type RbacEffectiveResponse,
  type RbacMatrixItem,
  type RbacMatrixResponse,
  type RbacMember,
  type RbacPolicy,
} from "../../api/rbacAdmin";

type Props = {
  displayName: string;
  member: RbacMember;
  matrix: RbacMatrixResponse;
  effective: RbacEffectiveResponse | null;
  canEdit: boolean;
  onReload: () => Promise<void>;
};

function limitItems(items: RbacMatrixItem[]): RbacMatrixItem[] {
  return items.filter((i) => i.type === "L");
}

function policyById(policies: RbacPolicy[], id: number): RbacPolicy | undefined {
  return policies.find((p) => p.id === id);
}

export default function UserHubAccessTab({
  displayName,
  member,
  matrix,
  effective,
  canEdit,
  onReload,
}: Props) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [showAllEffective, setShowAllEffective] = useState(false);
  const [addPolicyId, setAddPolicyId] = useState("");
  const [addLimitItem, setAddLimitItem] = useState("");
  const [addLimitCap, setAddLimitCap] = useState("View");

  const attachedPolicies = useMemo(
    () =>
      member.policy_ids
        .map((id) => policyById(matrix.policies, id))
        .filter((p): p is RbacPolicy => p != null),
    [member.policy_ids, matrix.policies],
  );

  const availablePolicies = matrix.policies.filter((p) => !member.policy_ids.includes(p.id));

  const effectiveRows = useMemo(() => {
    if (!effective) return [];
    const rows: { item: RbacMatrixItem; eff: (typeof effective)["items"][string] }[] = [];
    for (const item of matrix.items) {
      const eff = effective.items[item.id];
      if (!eff) continue;
      if (item.type === "X") {
        rows.push({ item, eff: { ...eff, value: "Locked" } });
        continue;
      }
      if (!showAllEffective && (eff.value === "None" || eff.value === "Off")) continue;
      rows.push({ item, eff });
    }
    return rows;
  }, [effective, matrix.items, showAllEffective]);

  const shownCount = effectiveRows.length;
  const totalMatrix = matrix.items.length;

  const run = async (fn: () => Promise<void>) => {
    setError(null);
    setBusy(true);
    try {
      await fn();
      await onReload();
    } catch (e) {
      if (e instanceof RbacApiError) {
        setError(rbacErrorUserMessage(e.code, e.message));
      } else {
        setError(e instanceof Error ? e.message : "Update failed.");
      }
    } finally {
      setBusy(false);
    }
  };

  const removePolicy = (policyId: number) =>
    run(async () => {
      const next = member.policy_ids.filter((id) => id !== policyId);
      await putRbacMemberPolicies(member.member_source, member.member_id, next);
    });

  const addPolicy = () =>
    run(async () => {
      const pid = Number(addPolicyId);
      if (!Number.isFinite(pid) || pid <= 0) return;
      if (member.policy_ids.includes(pid)) return;
      await putRbacMemberPolicies(member.member_source, member.member_id, [...member.policy_ids, pid]);
      setAddPolicyId("");
    });

  const removeLimit = (itemId: string) =>
    run(async () => {
      const next = { ...member.limits };
      delete next[itemId];
      await putRbacMemberLimits(member.member_source, member.member_id, next);
    });

  const addLimit = () =>
    run(async () => {
      if (!addLimitItem) return;
      await putRbacMemberLimits(member.member_source, member.member_id, {
        ...member.limits,
        [addLimitItem]: addLimitCap,
      });
      setAddLimitItem("");
    });

  const limitDefs = limitItems(matrix.items);
  const limitEntries = Object.entries(member.limits);

  return (
    <div className="flex flex-col gap-4">
      {error ? (
        <div className="rounded-lg border border-red-900/50 bg-red-950/20 p-3 text-sm text-red-400">{error}</div>
      ) : null}

      <div className="rounded-xl border border-[var(--trk-border-strong)] bg-[var(--trk-bg)]/50 p-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="text-xs font-semibold uppercase tracking-wider text-[var(--trk-text-muted)]">Policies</span>
          <span className="text-xs text-[var(--trk-text-muted)]">Defined on Roles &amp; Permissions · assigned here</span>
        </div>
        <div className="mt-3 flex flex-wrap items-center gap-2">
          {attachedPolicies.map((p) => (
            <span
              key={p.id}
              className="inline-flex min-h-[34px] items-center gap-2 rounded-full border border-[#27456b] bg-[#16263b] px-3 text-sm font-semibold text-[#cfe5ff]"
            >
              {p.name}
              {canEdit && !member.bypass ? (
                <button
                  type="button"
                  disabled={busy}
                  aria-label={`Remove ${p.name} policy`}
                  className="flex h-6 w-6 items-center justify-center rounded-full bg-[#223a58] text-sm leading-none text-[#cfe5ff] disabled:opacity-50"
                  onClick={() => void removePolicy(p.id)}
                >
                  ×
                </button>
              ) : null}
            </span>
          ))}
          {member.bypass ? (
            <span className="text-sm text-[var(--trk-text-muted)]">Workspace admin — full access (policies not used).</span>
          ) : null}
          {canEdit && !member.bypass ? (
            <div className="flex flex-wrap items-center gap-2">
              <select
                value={addPolicyId}
                onChange={(e) => setAddPolicyId(e.target.value)}
                className="rounded-lg border border-[var(--trk-border-strong)] bg-[var(--trk-surface)] px-2 py-1.5 text-sm text-[var(--trk-text)]"
                disabled={busy}
              >
                <option value="">Add policy…</option>
                {availablePolicies.map((p) => (
                  <option key={p.id} value={String(p.id)}>
                    {p.name}
                  </option>
                ))}
              </select>
              <button
                type="button"
                disabled={busy || !addPolicyId}
                className="rounded-lg border border-[var(--trk-border-strong)] bg-[var(--trk-surface)] px-3 py-1.5 text-sm font-medium text-[var(--trk-text)] hover:border-[var(--trk-text-muted)] disabled:opacity-50"
                onClick={() => void addPolicy()}
              >
                + Add policy
              </button>
            </div>
          ) : null}
        </div>
        <p className="mt-3 text-xs text-[var(--trk-text-muted)]">
          The highest level across all policies applies. Limits below always win.
        </p>
      </div>

      <div className="rounded-xl border border-[var(--trk-border-strong)] bg-[var(--trk-bg)]/50 p-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="text-xs font-semibold uppercase tracking-wider text-[var(--trk-text-muted)]">Limits</span>
          {canEdit && !member.bypass ? (
            <div className="flex flex-wrap items-center gap-2">
              <select
                value={addLimitItem}
                onChange={(e) => setAddLimitItem(e.target.value)}
                className="rounded-lg border border-[var(--trk-border-strong)] bg-[var(--trk-surface)] px-2 py-1.5 text-sm"
                disabled={busy}
              >
                <option value="">Limit area…</option>
                {limitDefs
                  .filter((i) => !(i.id in member.limits))
                  .map((i) => (
                    <option key={i.id} value={i.id}>
                      {i.name}
                    </option>
                  ))}
              </select>
              <select
                value={addLimitCap}
                onChange={(e) => setAddLimitCap(e.target.value)}
                className="rounded-lg border border-[var(--trk-border-strong)] bg-[var(--trk-surface)] px-2 py-1.5 text-sm"
                disabled={busy}
              >
                <option value="View">View</option>
                <option value="Edit">Edit</option>
              </select>
              <button
                type="button"
                disabled={busy || !addLimitItem}
                className="rounded-lg border border-[var(--trk-border-strong)] px-3 py-1.5 text-sm disabled:opacity-50"
                onClick={() => void addLimit()}
              >
                + Add limit
              </button>
            </div>
          ) : null}
        </div>
        <div className="mt-3 space-y-2">
          {limitEntries.length === 0 ? (
            <p className="text-sm text-[var(--trk-text-muted)]">No limits set.</p>
          ) : (
            limitEntries.map(([itemId, cap]) => {
              const item = matrix.items.find((i) => i.id === itemId);
              return (
                <div
                  key={itemId}
                  className="flex flex-wrap items-center gap-3 rounded-lg border border-[var(--trk-border-strong)] bg-[var(--trk-surface)]/40 px-3 py-2 text-sm"
                >
                  <span className="font-semibold text-[var(--trk-text)]">{item?.name ?? itemId}</span>
                  <span className="text-xs text-[var(--trk-text-muted)]">can be no higher than</span>
                  <span className="rounded bg-[#223049] px-2 py-0.5 text-xs font-bold text-[#bcd9ff]">{cap}</span>
                  {canEdit && !member.bypass ? (
                    <button
                      type="button"
                      disabled={busy}
                      className="ml-auto text-sm text-[var(--trk-text-muted)] hover:text-white disabled:opacity-50"
                      onClick={() => void removeLimit(itemId)}
                    >
                      Remove limit
                    </button>
                  ) : null}
                </div>
              );
            })
          )}
        </div>
      </div>

      <div className="overflow-hidden rounded-xl border border-[var(--trk-border-strong)] bg-[var(--trk-bg)]/50">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--trk-border-strong)] px-4 py-3">
          <span className="text-xs font-semibold uppercase tracking-wider text-[var(--trk-text-muted)]">
            What {displayName} can do right now
          </span>
          <span className="text-xs text-[var(--trk-text-muted)]">
            Live result of policies and limits · {shownCount} of {totalMatrix} shown
          </span>
        </div>
        <div className="grid grid-cols-[2fr_90px_3fr] gap-2 border-b border-[var(--trk-border-strong)] bg-[var(--trk-surface)]/30 px-4 py-2 text-[11px] font-semibold uppercase tracking-wider text-[var(--trk-text-muted)]">
          <div>Permission</div>
          <div>Level</div>
          <div>Why</div>
        </div>
        {effectiveRows.map(({ item, eff }) => (
          <div
            key={item.id}
            className="grid grid-cols-[2fr_90px_3fr] gap-2 border-t border-[var(--trk-border-strong)] px-4 py-2 text-sm text-[var(--trk-text)]"
          >
            <div>{item.name}</div>
            <div>
              {item.type === "X" ? (
                <span className="text-xs text-[var(--trk-text-muted)]">Locked</span>
              ) : (
                <span
                  className={`rounded px-2 py-0.5 text-xs font-bold ${
                    eff.value === "Edit"
                      ? "bg-[#5aa9ff] text-[#07101c]"
                      : eff.value === "View" || eff.value === "On"
                        ? "bg-[#223049] text-[#bcd9ff]"
                        : "text-[var(--trk-text-muted)]"
                  }`}
                >
                  {eff.value}
                </span>
              )}
            </div>
            <div className="text-xs text-[var(--trk-text-muted)]">
              {item.type === "X"
                ? "Admin-only — never granted by a policy."
                : eff.source_policies.length
                  ? eff.source_policies.join(", ") + (eff.capped ? " · capped by limit" : "")
                  : "—"}
            </div>
          </div>
        ))}
        <div className="flex flex-wrap items-center gap-3 border-t border-[var(--trk-border-strong)] px-4 py-3">
          <button
            type="button"
            className="rounded-lg border border-[var(--trk-border-strong)] px-3 py-1.5 text-sm"
            onClick={() => setShowAllEffective((v) => !v)}
          >
            {showAllEffective ? "Show fewer" : "Show all 33"}
          </button>
          <span className="text-xs text-[var(--trk-text-muted)]">
            Admin-only items (users, roles, workspace settings) can never be handed out by a policy.
          </span>
        </div>
      </div>
    </div>
  );
}
