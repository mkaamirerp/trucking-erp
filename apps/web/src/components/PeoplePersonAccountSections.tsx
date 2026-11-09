import { useCallback, useEffect, useMemo, useState } from "react";
import {
  getPersonSignInSecurity,
  getPersonWorkspaceAccount,
  patchPersonWorkspaceAccessLevel,
  reactivatePersonWorkspaceAccess,
  removePersonWorkspaceAccess,
  resendPersonWorkspaceInvite,
  suspendPersonWorkspaceAccess,
  unlockPersonSignIn,
  type SignInSecurity,
  type UserMember,
} from "../api";
import {
  fetchRbacMatrix,
  fetchRbacMemberEffective,
  fetchRbacMembers,
  RbacApiError,
  rbacErrorUserMessage,
  type RbacEffectiveResponse,
  type RbacMatrixResponse,
  type RbacMember,
} from "../api/rbacAdmin";
import { hasFullAccess, useMe } from "../hooks/useMe";
import UserHubAccessTab from "../pages/adminUserHub/UserHubAccessTab";

type TabId = "account" | "access";

type Props = {
  personId: number;
};

function findPlatformMember(members: RbacMember[], user: UserMember): RbacMember | null {
  const email = user.email.trim().toLowerCase();
  return (
    members.find((m) => m.member_source === "platform" && m.email.trim().toLowerCase() === email) ?? null
  );
}

function workspaceRoleLabel(accessLevel: string): string {
  return accessLevel === "FULL_ACCESS" ? "Admin" : "Member";
}

export default function PeoplePersonAccountSections({ personId }: Props) {
  const { me } = useMe();
  const canManage = hasFullAccess(me?.roles ?? []);

  const [tab, setTab] = useState<TabId>("account");
  const [user, setUser] = useState<UserMember | null>(null);
  const [rbacMember, setRbacMember] = useState<RbacMember | null>(null);
  const [matrix, setMatrix] = useState<RbacMatrixResponse | null>(null);
  const [effective, setEffective] = useState<RbacEffectiveResponse | null>(null);
  const [sec, setSec] = useState<SignInSecurity | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [rbacError, setRbacError] = useState<string | null>(null);
  const [actionLoading, setActionLoading] = useState(false);
  const [unlockBusy, setUnlockBusy] = useState(false);
  const [unlockMsg, setUnlockMsg] = useState<string | null>(null);
  const [accessLevelBusy, setAccessLevelBusy] = useState(false);

  const reloadRbac = useCallback(async (member: RbacMember) => {
    try {
      const [mx, eff] = await Promise.all([fetchRbacMatrix(), fetchRbacMemberEffective(member.member_source, member.member_id)]);
      setMatrix(mx);
      setEffective(eff);
      setRbacError(null);
    } catch (e) {
      if (e instanceof RbacApiError) {
        setRbacError(rbacErrorUserMessage(e.code, e.message));
      } else {
        setRbacError(e instanceof Error ? e.message : "Could not load access data.");
      }
    }
  }, []);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const account = await getPersonWorkspaceAccount(personId);
      setUser(account);
      const security = await getPersonSignInSecurity(personId);
      setSec(security);
      try {
        const members = await fetchRbacMembers();
        const rm = findPlatformMember(members, account);
        setRbacMember(rm);
        if (rm) {
          await reloadRbac(rm);
        }
      } catch (e) {
        if (e instanceof RbacApiError) {
          setRbacError(rbacErrorUserMessage(e.code, e.message));
        }
      }
    } catch (e) {
      setUser(null);
      setError(e instanceof Error ? e.message : "No workspace login linked to this person.");
    } finally {
      setLoading(false);
    }
  }, [personId, reloadRbac]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const runAction = async (fn: () => Promise<void>) => {
    setActionLoading(true);
    setError(null);
    try {
      await fn();
      await loadAll();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Action failed.");
    } finally {
      setActionLoading(false);
    }
  };

  const handleUnlock = async () => {
    setUnlockBusy(true);
    setUnlockMsg(null);
    try {
      const res = await unlockPersonSignIn(personId);
      setUnlockMsg(res.operator_message ?? res.note);
      const security = await getPersonSignInSecurity(personId);
      setSec(security);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Unlock failed.");
    } finally {
      setUnlockBusy(false);
    }
  };

  const onReloadAccess = useCallback(async () => {
    if (rbacMember) {
      await reloadRbac(rbacMember);
    }
  }, [rbacMember, reloadRbac]);

  const pwdAtLimit = useMemo(() => {
    if (!sec) return false;
    const rs = sec.restriction_summary as { password_fail_at_limit?: boolean } | undefined;
    return Boolean(rs?.password_fail_at_limit) || sec.sign_in_status === "locked";
  }, [sec]);

  const canShowUnlock = canManage && sec && !sec.all_clear;
  const st = (user?.membership_status ?? "").toLowerCase();
  const accessReady = Boolean(rbacMember && matrix && effective);
  const displayName = user?.username ?? "Workspace login";

  if (loading) {
    return (
      <p className="text-sm text-[var(--trk-text-muted)]">Loading workspace login…</p>
    );
  }

  if (error && !user) {
    return (
      <section className="rounded-2xl border border-dashed border-[var(--trk-border-strong)] p-4 text-sm text-[var(--trk-text-muted)]">
        {error}
      </section>
    );
  }

  if (!user) {
    return null;
  }

  return (
    <section className="rounded-2xl border border-[var(--trk-border-strong)] bg-[var(--trk-bg)]/40 p-4">
      <h2 className="text-sm font-semibold uppercase tracking-wider text-[var(--trk-text-muted)]">
        Workspace login &amp; access
      </h2>

      {error ? (
        <div className="mt-3 rounded-lg border border-red-900/50 bg-red-950/20 p-3 text-sm text-red-400">{error}</div>
      ) : null}

      <div className="mt-4 flex gap-2">
        {(["account", "access"] as const).map((t) => (
          <button
            key={t}
            type="button"
            className={`rounded-lg px-3 py-1.5 text-sm capitalize ${
              tab === t
                ? "border border-[#2f4a70] bg-[#1b2a40] font-semibold text-white"
                : "border border-transparent text-[var(--trk-text-muted)]"
            }`}
            onClick={() => setTab(t)}
          >
            {t}
          </button>
        ))}
      </div>

      {tab === "account" ? (
        <div className="mt-4 flex flex-col gap-4">
          <dl className="grid grid-cols-1 gap-3 sm:grid-cols-[170px_1fr] text-sm">
            <dt className="text-[var(--trk-text-muted)]">Email</dt>
            <dd>{user.email}</dd>
            <dt className="text-[var(--trk-text-muted)]">Phone</dt>
            <dd>{user.phone ?? "—"}</dd>
            <dt className="text-[var(--trk-text-muted)]">Status</dt>
            <dd className="capitalize">{user.membership_status}</dd>
            <dt className="text-[var(--trk-text-muted)]">Workspace access</dt>
            <dd className="flex flex-wrap items-center gap-2">
              <span className="rounded-full border border-[var(--trk-border-strong)] px-2 py-0.5 text-xs">
                {workspaceRoleLabel(user.access_level)}
              </span>
              {canManage ? (
                <select
                  disabled={accessLevelBusy}
                  className="rounded border border-[var(--trk-border-strong)] bg-transparent px-2 py-1 text-xs"
                  value={user.access_level}
                  onChange={(e) => {
                    const next = e.target.value;
                    void (async () => {
                      setAccessLevelBusy(true);
                      setError(null);
                      try {
                        await patchPersonWorkspaceAccessLevel(personId, next);
                        await loadAll();
                      } catch (err) {
                        setError(err instanceof Error ? err.message : "Could not change access level.");
                      } finally {
                        setAccessLevelBusy(false);
                      }
                    })();
                  }}
                >
                  <option value="READ_ONLY">Member</option>
                  <option value="FULL_ACCESS">Admin</option>
                </select>
              ) : null}
            </dd>
          </dl>

          {canManage ? (
            <div className="flex flex-wrap gap-2">
              {st === "invited" ? (
                <button
                  type="button"
                  disabled={actionLoading}
                  className="rounded-lg border border-[var(--trk-border-strong)] px-3 py-2 text-sm disabled:opacity-50"
                  onClick={() => void runAction(() => resendPersonWorkspaceInvite(personId).then(() => undefined))}
                >
                  Resend invite
                </button>
              ) : null}
              {st === "active" ? (
                <button
                  type="button"
                  disabled={actionLoading}
                  className="rounded-lg border border-red-900/50 px-3 py-2 text-sm text-red-300 disabled:opacity-50"
                  onClick={() => void runAction(() => suspendPersonWorkspaceAccess(personId).then(() => undefined))}
                >
                  Suspend
                </button>
              ) : null}
              {st === "suspended" ? (
                <button
                  type="button"
                  disabled={actionLoading}
                  className="rounded-lg border border-[var(--trk-border-strong)] px-3 py-2 text-sm disabled:opacity-50"
                  onClick={() => void runAction(() => reactivatePersonWorkspaceAccess(personId).then(() => undefined))}
                >
                  Reactivate
                </button>
              ) : null}
              <button
                type="button"
                disabled={actionLoading}
                className="rounded-lg border border-red-900/50 px-3 py-2 text-sm text-red-300 disabled:opacity-50"
                onClick={() => {
                  if (window.confirm(`Remove ${user.email} from this workspace?`)) {
                    void runAction(() => removePersonWorkspaceAccess(personId).then(() => undefined));
                  }
                }}
              >
                Remove workspace access
              </button>
            </div>
          ) : null}

          <div className="rounded-xl border border-[var(--trk-border-strong)] p-4">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-[var(--trk-text-muted)]">Sign-in security</h3>
            {sec ? (
              <p className="mt-2 text-sm">
                {sec.all_clear ? (
                  <span className="text-emerald-400">All clear</span>
                ) : (
                  <span className="text-amber-300">Restricted ({sec.sign_in_status})</span>
                )}
              </p>
            ) : null}
            {unlockMsg ? <p className="mt-2 text-sm text-emerald-400">{unlockMsg}</p> : null}
            {canShowUnlock ? (
              <button
                type="button"
                disabled={unlockBusy}
                className="mt-3 rounded-lg border border-[var(--trk-border-strong)] px-3 py-2 text-sm disabled:opacity-50"
                onClick={() => void handleUnlock()}
              >
                Unlock sign-in
              </button>
            ) : null}
            {sec && pwdAtLimit ? (
              <p className="mt-2 text-xs text-[var(--trk-text-muted)]">Wrong-password limit may be active.</p>
            ) : null}
          </div>
        </div>
      ) : null}

      {tab === "access" ? (
        <div className="mt-4">
          {rbacError ? (
            <p className="text-sm text-amber-200">{rbacError}</p>
          ) : !rbacMember ? (
            <p className="text-sm text-[var(--trk-text-muted)]">
              Could not match this login to an RBAC member row.
            </p>
          ) : accessReady ? (
            <UserHubAccessTab
              displayName={displayName}
              member={rbacMember}
              matrix={matrix!}
              effective={effective}
              canEdit={canManage}
              onReload={onReloadAccess}
            />
          ) : (
            <p className="text-[var(--trk-text-muted)]">Loading access…</p>
          )}
        </div>
      ) : null}
    </section>
  );
}
