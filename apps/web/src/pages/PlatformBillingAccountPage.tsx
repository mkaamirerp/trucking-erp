import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { PLATFORM } from "../routes";
import { platformAdminJson, PlatformAdminUnauthorizedError } from "../lib/platformAdminFetch";
import { signalPlatformAdminUnauthorized } from "../components/PlatformShellLayout";
import PlatformTenantBillingPanel from "../components/PlatformTenantBillingPanel";
import type { TenantBilling } from "../types/platformBilling";

export default function PlatformBillingAccountPage() {
  const { tenantId: idParam } = useParams<{ tenantId: string }>();
  const tenantId = idParam ? parseInt(idParam, 10) : NaN;
  const [head, setHead] = useState<TenantBilling | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!Number.isFinite(tenantId)) return;
    platformAdminJson<TenantBilling>(`/platform/billing/tenants/${tenantId}`)
      .then((d) => { setHead(d); setError(null); })
      .catch((e) => {
        if (e instanceof PlatformAdminUnauthorizedError) { signalPlatformAdminUnauthorized(); return; }
        setError(e instanceof Error ? e.message : "Failed to load the billing account");
      });
  }, [tenantId]);

  if (!Number.isFinite(tenantId)) return <p className="text-sm text-red-400">Invalid account.</p>;

  return (
    <div data-testid="platform-billing-account">
      <div className="text-sm text-slate-400">
        <Link to={PLATFORM.BILLING} className="text-sky-400 hover:underline">← Billing</Link>
      </div>
      <h1 className="mt-2 text-xl font-semibold text-white tracking-tight">Account {head?.account_no ?? ""}</h1>
      {head ? (
        <p className="mt-1 text-sm text-slate-400">
          {head.name} · {head.slug} ·{" "}
          <Link className="text-sky-400 hover:underline" to={PLATFORM.TENANT_DETAIL(head.tenant_id)}>Tenant {head.tenant_id} technical page</Link>
        </p>
      ) : null}
      {error ? <p className="mt-4 text-sm text-red-400">{error}</p> : null}
      <PlatformTenantBillingPanel tenantId={tenantId} />
    </div>
  );
}
