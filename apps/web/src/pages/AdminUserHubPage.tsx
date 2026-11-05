import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import {
  getTenantUserSignInSecurity,
  listTenantUsers,
  reactivateTenantUser,
  removeTenantUserFromWorkspace,
  resendTenantUserInvite,
  suspendTenantUser,
  unlockTenantUserSignIn,
  type SignInSecurity,
  type UserMember,
} from "../api";
import {
  fetchRbacMatrix,
  fetchRbacMemberEffective,
  fetchRbacMemberPerson,
  fetchRbacMembers,
  RbacApiError,
  rbacErrorUserMessage,
  type RbacEffectiveResponse,
  type RbacMatrixResponse,
  type RbacMember,
  type RbacMemberPerson,
} from "../api/rbacAdmin";
import { ADMIN, OPS } from "../routes";
import { hasFullAccess, useMe } from "../hooks/useMe";
import UserHubAccessTab from "./adminUserHub/UserHubAccessTab";

type TabId = "account" | "access" | "record";

const TABS: { id: TabId; label: string }[] = [
  { id: "account", label: "Account" },
  { id: "access", label: "Access" },
  { id: "record", label: "Their record" },
];

function findPlatformMember(members: RbacMember[], user: UserMember): RbacMember | null {
  const email = user.email.trim().toLowerCase();
  return (
    members.find((m) => m.member_source === "platform" && m.email.trim().toLowerCase() === email) ?? null
  );
}

function initials(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return "?";
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
}

function workspaceRoleLabel(accessLevel: string): string {
  return accessLevel === "FULL_ACCESS" ? "Admin" : "Member";
}

export default function AdminUserHubPage() {
  const { userId } = useParams<{ userId: string }>();
  const navigate = useNavigate();
  const { me } = useMe();
  const canManage = hasFullAccess(me?.roles ?? []);

  const [tab, setTab] = useState<TabId>("account");
  const [user, setUser] = useState<UserMember | null>(null);
  const [rbacMember, setRbacMember] = useState<RbacMember | null>(null);
  const [matrix, setMatrix] = useState<RbacMatrixResponse | null>(null);
  const [effective, setEffective] = useState<RbacEffectiveResponse | null>(null);
  const [person, setPerson] = useState<RbacMemberPerson | null>(null);
  const [sec, setSec] = useState<SignInSecurity | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [rbacError, setRbacError] = useState<string | null>(null);
  const [actionLoading, setActionLoading] = useState(false);
  const [unlockBusy, setUnlockBusy] = useState(false);
  const [unlockMsg, setUnlockMsg] = useState<string | null>(null);

  const reloadRbac = useCallback(async (member: RbacMember) => {
    try {
      const [mx, eff, pr] = await Promise.all([
        fetchRbacMatrix(),
        fetchRbacMemberEffective(member.member_source, member.member_id),
        fetchRbacMemberPerson(member.member_source, member.member_id),
      ]);
      setMatrix(mx);
      setEffective(eff);
      setPerson(pr);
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
    if (!userId) return;
    setLoading(true);
    setError(null);
    try {
      const users = await listTenantUsers();
      const found = users.find((u) => u.user_id === userId) ?? null;
      if (!found) {
        setUser(null);
        setError("User not found in this workspace.");
        return;
      }
      setUser(found);
      const security = await getTenantUserSignInSecurity(found.user_id);
      setSec(security);
      try {
        const members = await fetchRbacMembers();
        const rm = findPlatformMember(members, found);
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
      setError(e instanceof Error ? e.message : "Failed to load user.");
    } finally {
      setLoading(false);
    }
  }, [reloadRbac, userId]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const onReloadAccess = useCallback(async () => {
    if (!rbacMember) return;
    const members = await fetchRbacMembers();
    const userRow = user ? findPlatformMember(members, user) : null;
    if (userRow) {
      setRbacMember(userRow);
      await reloadRbac(userRow);
    }
  }, [rbacMember, reloadRbac, user]);

  const st = (user?.membership_status || "").toLowerCase();
  const canShowUnlock =
    canManage && (st === "active" || st === "invited") && sec && !sec.all_clear;

  const hrRoles = person?.linked ? person.roles : [];

  const displayName = user?.username ?? "User";

  const pwdAtLimit =
    sec?.restriction_summary &&
    typeof sec.restriction_summary === "object" &&
    (sec.restriction_summary as Record<string, unknown>).wrong_password_attempts_at_limit === true;

  const handleUnlock = async () => {
    if (!user) return;
    setUnlockBusy(true);
    setUnlockMsg(null);
    try {
      const data = await unlockTenantUserSignIn(user.user_id);
      setUnlockMsg(data.operator_message?.trim() || "Sign-in limits cleared.");
      const security = await getTenantUserSignInSecurity(user.user_id);
      setSec(security);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Unlock failed.");
    } finally {
      setUnlockBusy(false);
    }
  };

  const runAction = async (fn: () => Promise<void>) => {
    setActionLoading(true);
    try {
      await fn();
      await loadAll();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Action failed.");
    } finally {
      setActionLoading(false);
    }
  };

  const accessReady = matrix && rbacMember && !rbacError;

  if (loading && !user) {
    return (
      <div className="flex items-center justify-center py-16 text-[var(--trk-text-muted)]">Loading user hub…</div>
    );
  }

  if (!user) {
    return (
      <div className="space-y-4">
        <p className="text-red-400">{error ?? "User not found."}</p>
        <Link to={ADMIN.USERS} className="text-sky-400 hover:text-sky-300">
          Back to Users
        </Link>
      </div>
    );
  }

  return (
    <div className="space-y-6 pb-10">
      <nav className="text-xs text-[var(--trk-text-muted)]">
        FleetPro / Admin /{" "}
        <Link to={ADMIN.USERS} className="hover:text-[var(--trk-text)]">
          Users
        </Link>{" "}
        / <span className="text-[var(--trk-text)]">{displayName}</span>
      </nav>

      <div className="flex flex-wrap items-center gap-4">
        <div className="flex h-14 w-14 items-center justify-center rounded-full border border-[#2f4a70] bg-[#1b2a40] text-lg font-bold text-[#cfe5ff]">
          {initials(displayName)}
        </div>
        <div className="min-w-[200px] flex-1">
          <h1 className="font-['Barlow_Condensed'] text-3xl font-bold text-[var(--trk-text)]">{displayName}</h1>
          <div className="mt-2 flex flex-wrap gap-2">
            <span
              className={`rounded-full px-2 py-0.5 text-xs font-semibold ${
                st === "active" ? "bg-emerald-900/40 text-emerald-400" : "bg-amber-900/40 text-amber-300"
              }`}
            >
              {user.membership_status}
            </span>
            <span className="rounded-full border border-[var(--trk-border-strong)] px-2 py-0.5 text-xs text-[var(--trk-text-muted)]">
              Workspace role: {workspaceRoleLabel(user.access_level)}
            </span>
          </div>
        </div>
        <button
          type="button"
          className="rounded-lg border border-[var(--trk-border-strong)] px-4 py-2 text-sm text-[var(--trk-text)] hover:border-[var(--trk-text-muted)]"
          onClick={() => navigate(ADMIN.USERS)}
        >
          Back to Users
        </button>
      </div>

      {error ? (
        <div className="rounded-lg border border-red-900/50 bg-red-950/20 p-3 text-sm text-red-400">{error}</div>
      ) : null}

      <div className="flex flex-col gap-6 lg:flex-row lg:items-start">
        <aside className="w-full shrink-0 rounded-xl border border-[var(--trk-border-strong)] bg-[var(--trk-bg)]/50 p-2 lg:w-56">
          {TABS.map((t) => (
            <button
              key={t.id}
              type="button"
              className={`mb-1 flex w-full min-h-[42px] items-center rounded-lg px-3 text-left text-sm ${
                tab === t.id
                  ? "border border-[#2f4a70] bg-[#1b2a40] font-semibold text-white"
                  : "border border-transparent text-[var(--trk-text-muted)] hover:bg-[var(--trk-surface)]/40"
              }`}
              onClick={() => setTab(t.id)}
            >
              {t.label}
            </button>
          ))}
        </aside>

        <div className="min-w-0 flex-1">
          {tab === "account" ? (
            <div className="flex flex-col gap-4">
              <div className="rounded-xl border border-[var(--trk-border-strong)] bg-[var(--trk-bg)]/50">
                <div className="flex flex-wrap items-center justify-between gap-2 px-4 pt-4">
                  <span className="text-xs font-semibold uppercase tracking-wider text-[var(--trk-text-muted)]">Login</span>
                  <span className="text-xs text-[var(--trk-text-muted)]">Source: workspace users · editable here</span>
                </div>
                <dl className="grid grid-cols-1 gap-3 px-4 py-4 sm:grid-cols-[170px_1fr] sm:gap-x-4">
                  <dt className="text-[var(--trk-text-muted)]">Name</dt>
                  <dd>{user.username}</dd>
                  <dt className="text-[var(--trk-text-muted)]">Email</dt>
                  <dd>{user.email}</dd>
                  <dt className="text-[var(--trk-text-muted)]">Phone</dt>
                  <dd>{user.phone ?? "—"}</dd>
                  <dt className="text-[var(--trk-text-muted)]">Status</dt>
                  <dd className="capitalize">{user.membership_status}</dd>
                  <dt className="text-[var(--trk-text-muted)]">Workspace access level</dt>
                  <dd>
                    <span className="rounded-full border border-[var(--trk-border-strong)] px-2 py-0.5 text-xs">
                      {workspaceRoleLabel(user.access_level)}
                    </span>
                    <span className="ml-2 text-xs text-[var(--trk-text-muted)]">
                      Admin or Member. Permissions are on the Access tab.
                    </span>
                  </dd>
                  {hrRoles.length > 0 ? (
                    <>
                      <dt className="text-[var(--trk-text-muted)]">HR role</dt>
                      <dd className="flex flex-wrap gap-2">
                        {hrRoles.map((r) => (
                          <span key={r} className="rounded-full bg-[#16263b] px-2 py-0.5 text-xs text-[#8cc2ff]">
                            {r}
                          </span>
                        ))}
                        <span className="text-xs text-[var(--trk-text-muted)]">From linked People record</span>
                      </dd>
                    </>
                  ) : null}
                </dl>
                {canManage ? (
                  <div className="flex flex-wrap gap-2 px-4 pb-4">
                    {st === "invited" ? (
                      <button
                        type="button"
                        disabled={actionLoading}
                        className="rounded-lg border border-[var(--trk-border-strong)] px-3 py-2 text-sm disabled:opacity-50"
                        onClick={() => void runAction(() => resendTenantUserInvite(user.user_id))}
                      >
                        Resend invite
                      </button>
                    ) : null}
                    {st === "active" ? (
                      <button
                        type="button"
                        disabled={actionLoading}
                        className="rounded-lg border border-red-900/50 px-3 py-2 text-sm text-red-300 disabled:opacity-50"
                        onClick={() => void runAction(() => suspendTenantUser(user.user_id))}
                      >
                        Suspend
                      </button>
                    ) : null}
                    {st === "suspended" ? (
                      <button
                        type="button"
                        disabled={actionLoading}
                        className="rounded-lg border border-[var(--trk-border-strong)] px-3 py-2 text-sm disabled:opacity-50"
                        onClick={() => void runAction(() => reactivateTenantUser(user.user_id))}
                      >
                        Reactivate
                      </button>
                    ) : null}
                    <button
                      type="button"
                      disabled={actionLoading}
                      className="rounded-lg border border-red-900/50 px-3 py-2 text-sm text-red-300 disabled:opacity-50"
                      onClick={() => {
                        if (
                          window.confirm(`Remove ${user.email} from this workspace? You can invite them again afterward.`)
                        ) {
                          void runAction(async () => {
                            await removeTenantUserFromWorkspace(user.user_id);
                            navigate(ADMIN.USERS);
                          });
                        }
                      }}
                    >
                      Remove from workspace
                    </button>
                  </div>
                ) : null}
              </div>

              <div className="rounded-xl border border-[var(--trk-border-strong)] bg-[var(--trk-bg)]/50 p-4">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-[var(--trk-text-muted)]">
                  Sign-in security
                </h3>
                {sec ? (
                  <dl className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-[170px_1fr]">
                    <dt className="text-[var(--trk-text-muted)]">Wrong-password attempts</dt>
                    <dd>
                      {pwdAtLimit ? "At limit" : "0"}{" "}
                      <span className="text-xs text-[var(--trk-text-muted)]">
                        {pwdAtLimit ? "" : "(limit not reached)"}
                      </span>
                    </dd>
                    <dt className="text-[var(--trk-text-muted)]">Sign-in limits</dt>
                    <dd>
                      {sec.all_clear ? (
                        <span className="text-emerald-400">All clear</span>
                      ) : (
                        <span className="text-amber-300">Restricted</span>
                      )}
                    </dd>
                  </dl>
                ) : (
                  <p className="mt-3 text-sm text-[var(--trk-text-muted)]">Could not load sign-in security.</p>
                )}
                {unlockMsg ? <p className="mt-3 text-sm text-emerald-400">{unlockMsg}</p> : null}
                {canShowUnlock ? (
                  <button
                    type="button"
                    disabled={unlockBusy}
                    className="mt-4 rounded-lg border border-[var(--trk-border-strong)] px-3 py-2 text-sm disabled:opacity-50"
                    onClick={() => void handleUnlock()}
                  >
                    Unlock sign-in
                  </button>
                ) : (
                  <p className="mt-3 text-xs text-[var(--trk-text-muted)]">
                    Unlock is shown only when the account is at a sign-in limit.
                  </p>
                )}
              </div>
            </div>
          ) : null}

          {tab === "access" ? (
            rbacError ? (
              <div className="rounded-lg border border-amber-900/50 bg-amber-950/20 p-4 text-sm text-amber-200">
                {rbacError}
              </div>
            ) : !rbacMember ? (
              <p className="text-sm text-[var(--trk-text-muted)]">
                Could not match this login to an RBAC member. Access controls require a platform workspace user with a
                matching email on the members list.
              </p>
            ) : accessReady ? (
              <UserHubAccessTab
                displayName={displayName}
                member={rbacMember}
                matrix={matrix}
                effective={effective}
                canEdit={canManage}
                onReload={onReloadAccess}
              />
            ) : (
              <p className="text-[var(--trk-text-muted)]">Loading access…</p>
            )
          ) : null}

          {tab === "record" ? (
            person?.linked ? (
              <div className="rounded-xl border border-[var(--trk-border-strong)] bg-[var(--trk-bg)]/50">
                <div className="flex flex-wrap items-center justify-between gap-2 px-4 pt-4">
                  <span className="text-xs font-semibold uppercase tracking-wider text-[var(--trk-text-muted)]">
                    Their record
                  </span>
                  <span className="text-xs text-[var(--trk-text-muted)]">Read-only summary · data lives in People</span>
                </div>
                <dl className="grid grid-cols-1 gap-3 px-4 py-4 sm:grid-cols-[170px_1fr]">
                  <dt className="text-[var(--trk-text-muted)]">Login linked to person</dt>
                  <dd className="flex flex-wrap items-center gap-2">
                    <span className="text-emerald-400">Linked</span>
                    {person.name}
                    <button
                      type="button"
                      disabled
                      title="Link to person requires owner-approved write API (see USER_HUB_LINK_PROPOSAL.md)."
                      className="cursor-not-allowed rounded-lg border border-[var(--trk-border-strong)] px-2 py-1 text-xs opacity-50"
                    >
                      Change link
                    </button>
                  </dd>
                  <dt className="text-[var(--trk-text-muted)]">Person roles</dt>
                  <dd>{person.roles.length ? person.roles.join(", ") : "—"}</dd>
                  <dt className="text-[var(--trk-text-muted)]">Operational driver</dt>
                  <dd>{person.driver_id ? `Driver roster #${person.driver_id} · active` : "No driver roster row"}</dd>
                  <dt className="text-[var(--trk-text-muted)]">Onboarding</dt>
                  <dd>
                    {person.onboarding_application_id
                      ? `Application #${person.onboarding_application_id}`
                      : "No onboarding application on file"}
                  </dd>
                </dl>
                <div className="flex flex-wrap gap-2 px-4 pb-4">
                  {person.person_id ? (
                    <Link
                      to={OPS.PEOPLE_DETAIL(person.person_id)}
                      className="rounded-lg bg-[#5aa9ff] px-4 py-2 text-sm font-semibold text-[#07101c]"
                    >
                      Open in People ↗
                    </Link>
                  ) : null}
                  {person.onboarding_application_id ? (
                    <Link
                      to={OPS.DRIVER_ONBOARDING_REVIEW_DETAIL(person.onboarding_application_id)}
                      className="rounded-lg border border-[var(--trk-border-strong)] px-4 py-2 text-sm"
                    >
                      Open onboarding application ↗
                    </Link>
                  ) : null}
                </div>
              </div>
            ) : (
              <div className="space-y-4">
                <div className="rounded-xl border border-dashed border-[var(--trk-border-strong)] p-4">
                  <p className="text-xs font-semibold uppercase tracking-wider text-[var(--trk-text-muted)]">
                    No person linked
                  </p>
                  <p className="mt-2 text-sm leading-relaxed text-[var(--trk-text)]">
                    Common for invited users who have not gone through onboarding. Linking picks someone from People; nothing
                    is copied.
                  </p>
                  <button
                    type="button"
                    disabled
                    title="Link to person requires owner-approved write API (see USER_HUB_LINK_PROPOSAL.md)."
                    className="mt-3 cursor-not-allowed rounded-lg border border-[var(--trk-border-strong)] px-4 py-2 text-sm opacity-50"
                  >
                    Link to person
                  </button>
                </div>
              </div>
            )
          ) : null}
        </div>
      </div>
    </div>
  );
}
