import { useEffect, useState } from "react";
import { Navigate, useNavigate, useParams } from "react-router-dom";
import { resolvePersonFromPlatformUser } from "../api";
import { OPS } from "../routes";

export function AdminUsersListRedirect() {
  return <Navigate to={OPS.PEOPLE} replace />;
}

export function AdminUserHubRedirect() {
  const { userId } = useParams<{ userId: string }>();
  const navigate = useNavigate();
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    if (!userId) {
      navigate(OPS.PEOPLE, { replace: true });
      return;
    }
    void (async () => {
      try {
        const res = await resolvePersonFromPlatformUser(userId);
        if (res.person_id != null) {
          navigate(OPS.PEOPLE_DETAIL(res.person_id), { replace: true });
        } else {
          setFailed(true);
        }
      } catch {
        setFailed(true);
      }
    })();
  }, [userId, navigate]);

  if (failed) {
    return <Navigate to={OPS.PEOPLE} replace />;
  }

  return (
    <div className="flex min-h-[40vh] items-center justify-center text-sm text-[var(--trk-text-muted)]">
      Redirecting to People…
    </div>
  );
}
