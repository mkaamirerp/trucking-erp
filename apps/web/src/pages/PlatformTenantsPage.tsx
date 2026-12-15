import { useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { PLATFORM } from "../routes";
import {
  hasPlatformAdminCredentials,
  platformAdminJson,
  PlatformAdminUnauthorizedError,
} from "../lib/platformAdminFetch";
import { signalPlatformAdminUnauthorized } from "../components/PlatformShellLayout";
import type { PlatformTenantRow } from "../types/platformAdmin";

export default function PlatformTenantsPage() {
  const [rows, setRows] = useState<PlatformTenantRow[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState("");

  const load = useCallback(async () => {
    setError(null);
    setLoading(true);
    if (!hasPlatformAdminCredentials()) {
      setRows(null);
      setLoading(false);
      setError(null);
      return;
    }
    try {
      const data = await platformAdminJson<PlatformTenantRow[]>("/platform/tenants");
      setRows(Array.isArray(data) ? data : []);
    } catch (e) {
      if (e instanceof PlatformAdminUnauthorizedError) {
        signalPlatformAdminUnauthorized();
        setRows(null);
        setError(null);
        return;
      }
      setRows(null);
      setError(e instanceof Error ? e.message : "Failed to load tenants");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const visible = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!rows || !q) return rows;
    return rows.filter((t) =>
      [t.slug, t.name, t.owner_email ?? "", t.status, t.account_no ?? ""].some((v) => v.toLowerCase().includes(q)),
    );
  }, [rows, search]);

  return (
    <div>
      <div className="flex items-center justify-between gap-4">
        <h1 className="text-xl font-semibold text-white tracking-tight">Platform tenants</h1>
        <button
          type="button"
          onClick={() => void load()}
          disabled={loading}
          className="text-sm rounded border border-slate-600 px-3 py-1 text-slate-300 hover:bg-slate-800 disabled:opacity-50"
        >
          Refresh
        </button>
      </div>

      <input
        type="search"
        value={search}
        onChange={(e) => setSearch(e.target.value)}
        placeholder="Search account, slug, company, owner email, status"
        aria-label="Search tenants"
        className="mt-4 w-full max-w-md rounded border border-slate-700 bg-slate-900 px-3 py-1.5 text-sm text-slate-100"
      />

      {error ? <p className="mt-4 text-sm text-red-400">{error}</p> : null}

      {loading ? <p className="mt-6 text-sm text-slate-400">Loading…</p> : null}

      {!loading && rows && rows.length === 0 ? (
        <p className="mt-6 text-sm text-slate-400">No tenants.</p>
      ) : null}

      {!loading && rows && rows.length > 0 && visible && visible.length === 0 ? (
        <p className="mt-6 text-sm text-slate-400">No tenants match your search.</p>
      ) : null}

      {!loading && visible && visible.length > 0 ? (
        <div className="mt-6 overflow-x-auto rounded-lg border border-slate-800">
          <table className="min-w-full text-left text-sm">
            <thead className="bg-slate-900/80 text-slate-400">
              <tr>
                <th className="px-3 py-2 font-medium">Account</th>
                <th className="px-3 py-2 font-medium">Slug</th>
                <th className="px-3 py-2 font-medium">Company</th>
                <th className="px-3 py-2 font-medium">Owner email</th>
                <th className="px-3 py-2 font-medium">Status</th>
                <th className="px-3 py-2 font-medium">Created</th>
                <th className="px-3 py-2 font-medium">DB</th>
                <th className="px-3 py-2 font-medium">Sign-in</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800">
              {visible.map((t) => (
                <tr key={t.id} className="hover:bg-slate-900/40">
                  <td className="px-3 py-2 whitespace-nowrap">
                    <Link className="text-sky-400 hover:underline" to={PLATFORM.BILLING_ACCOUNT(t.id)}>
                      {t.account_no}
                    </Link>
                  </td>
                  <td className="px-3 py-2 text-slate-300">{t.slug}</td>
                  <td className="px-3 py-2">
                    <Link className="text-sky-400 hover:underline" to={PLATFORM.TENANT_DETAIL(t.id)}>
                      {t.name}
                    </Link>
                  </td>
                  <td className="px-3 py-2 text-slate-300">{t.owner_email ?? "—"}</td>
                  <td className="px-3 py-2 text-slate-300">{t.status}</td>
                  <td className="px-3 py-2 text-slate-300 whitespace-nowrap">
                    {t.created_at ? new Date(t.created_at).toLocaleDateString() : "—"}
                  </td>
                  <td className="px-3 py-2 text-slate-300">{t.db_status ?? "—"}</td>
                  <td className="px-3 py-2">
                    <Link
                      className="text-indigo-400 hover:text-indigo-300 hover:underline whitespace-nowrap"
                      to={`${PLATFORM.TENANT_DETAIL(t.id)}#unlock-sign-in`}
                    >
                      Unlock sign-in
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}
    </div>
  );
}
