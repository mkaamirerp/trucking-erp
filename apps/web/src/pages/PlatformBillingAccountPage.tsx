import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { PLATFORM } from "../routes";
import PlatformTenantBillingPanel from "../components/PlatformTenantBillingPanel";
import PlatformManualBillingPanel from "../components/PlatformManualBillingPanel";
import type { TenantBilling } from "../types/platformBilling";

export default function PlatformBillingAccountPage() {
  const { tenantId: idParam } = useParams<{ tenantId: string }>();
  const tenantId = idParam ? parseInt(idParam, 10) : NaN;
  const [head, setHead] = useState<TenantBilling | null>(null);   // filled by the panel's one load; the panel shows its own errors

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
      <PlatformManualBillingPanel tenantId={tenantId} />
      <PlatformTenantBillingPanel tenantId={tenantId} onLoaded={setHead} />
    </div>
  );
}
