import { ReactNode } from "react";
import { Navigate } from "react-router-dom";
import { useMe, isTenantAdmin } from "../hooks/useMe";

type Props = {
  children: ReactNode;
};

/** Temporary gating until RBAC router guards land. Tenant admin roles only. */
export default function AdminRouteGuard({ children }: Props) {
  const { me, loading } = useMe();

  if (loading || !me) {
    return (
      <div className="flex min-h-screen items-center justify-center text-sm text-[var(--trk-text-muted)]">
        Loading...
      </div>
    );
  }

  if (isTenantAdmin(me.roles ?? [])) {
    return <>{children}</>;
  }

  return <Navigate to="/dashboard" replace state={{ message: "Admin access required" }} />;
}
