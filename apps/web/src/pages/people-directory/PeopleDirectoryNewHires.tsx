import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  listPersonApplicationsForAdmin,
  type PersonApplicationListItem,
} from "../../api";
import { OPS } from "../../routes";
import { PEOPLE_DIR } from "./constants";

/**
 * New hire (Segmented mode): applications the hiring admin approved, waiting for HR.
 * These are applications, not people: nobody is in People (or in All users) until HR approves here.
 * Owner hard rule 2026-11-20, Onboarding MASTER section 1.0.
 */
export default function PeopleDirectoryNewHires() {
  const [items, setItems] = useState<PersonApplicationListItem[]>([]);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      setItems(await listPersonApplicationsForAdmin({ status: "SUBMITTED", lane: "hr_payroll", limit: 200 }));
    } catch {
      setItems([]);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  return (
    <>
      <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", gap: 12, alignItems: "flex-end" }}>
        <div>
          <div className="pd-eyebrow">Manage / New hire</div>
          <h1 className="pd-title">New hire</h1>
          <p className="pd-sub">
            Approved by the hiring admin, waiting for HR. They are not in People until the final
            approval. Open one to approve the application, set compensation and give the final approval.
          </p>
        </div>
      </div>

      <div className="pd-tablewrap">
        <table className="pd-table" style={{ minWidth: 720 }}>
          <thead>
            <tr>
              <th>Name</th>
              <th>Role</th>
              <th>Email</th>
              <th>Application</th>
              <th style={{ width: 240 }} />
            </tr>
          </thead>
          <tbody>
            {loading ? (
              <tr>
                <td colSpan={5} className="pd-sub">
                  Loading…
                </td>
              </tr>
            ) : items.length === 0 ? (
              <tr>
                <td colSpan={5} className="pd-sub">
                  Nobody is waiting for HR.
                </td>
              </tr>
            ) : (
              items.map((a) => (
                  <tr key={a.id}>
                    <td>
                      <b style={{ fontWeight: 600 }}>{[a.first_name, a.last_name].filter(Boolean).join(" ") || "—"}</b>
                      <div className="pd-sub">Waiting for HR</div>
                    </td>
                    <td>
                      <span className="pd-chip">{a.requested_role_code ?? "—"}</span>
                    </td>
                    <td className="pd-sub">{a.email ?? "—"}</td>
                    <td className="pd-sub">#{a.id}</td>
                    <td>
                      <Link
                        to={`/operations/application-onboarding-review/${a.id}?from=new-hire`}
                        className="pd-btn pd-btn-primary"
                        style={{ display: "inline-flex", alignItems: "center", textDecoration: "none" }}
                      >
                        Open
                      </Link>
                    </td>
                  </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginTop: 8 }}>
        <Link to={OPS.APPLICATION_ONBOARDING_REVIEW} className="pd-btn" style={{ display: "inline-flex", alignItems: "center", textDecoration: "none" }}>
          Onboarding (history)
        </Link>
        <Link to={PEOPLE_DIR.directory} className="pd-btn" style={{ display: "inline-flex", alignItems: "center", textDecoration: "none" }}>
          All users
        </Link>
      </div>
    </>
  );
}
