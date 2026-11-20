import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  hrApprovePersonApplicationForAdmin,
  listPersonApplicationsForAdmin,
  type PersonApplicationListItem,
} from "../../api";
import PersonCompensationSetupAdminPanel from "../../components/PersonCompensationSetupAdminPanel";
import PersonEmploymentSetupPanel from "../../components/PersonEmploymentSetupPanel";
import PersonWorkDetailsPanel from "../../components/PersonWorkDetailsPanel";
import { OPS } from "../../routes";
import { PEOPLE_DIR } from "./constants";

/**
 * New hire (Segmented mode): applications the hiring admin approved, waiting for HR.
 * These are applications, not people: nobody is in People (or in All users) until HR approves here.
 * Owner hard rule 2026-11-20, Onboarding MASTER section 1.0.
 */
export default function PeopleDirectoryNewHires() {
  const navigate = useNavigate();
  const [items, setItems] = useState<PersonApplicationListItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [openId, setOpenId] = useState<number | null>(null);
  const [employmentType, setEmploymentType] = useState<string | null>(null);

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

  const approve = async (a: PersonApplicationListItem) => {
    const name = [a.first_name, a.last_name].filter(Boolean).join(" ") || `application #${a.id}`;
    if (!window.confirm(`Approve ${name}? They become part of People as ACTIVE with the role ${a.requested_role_code ?? ""}.`)) return;
    setBusyId(a.id);
    setError(null);
    try {
      const done = await hrApprovePersonApplicationForAdmin(a.id);
      await load();
      if (done.person_id) navigate(PEOPLE_DIR.person(done.person_id, "application"));
    } catch (e: unknown) {
      const msg = e instanceof Error ? e.message : "Approval failed.";
      setError(msg.replace(/^\{.*"message":"([^"]+)".*\}$/, "$1"));
    } finally {
      setBusyId(null);
    }
  };

  return (
    <>
      <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", gap: 12, alignItems: "flex-end" }}>
        <div>
          <div className="pd-eyebrow">Manage / New hire</div>
          <h1 className="pd-title">New hire</h1>
          <p className="pd-sub">
            Approved by the hiring admin, waiting for HR. They are not in People until you approve here. Use Set up to
            choose the employment type and compensation, then Approve.
          </p>
        </div>
      </div>

      {error && (
        <div className="pd-sub" style={{ color: "#fca5a5", margin: "8px 0" }}>
          {error}
        </div>
      )}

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
              items.flatMap((a) => {
                const isOpen = openId === a.id;
                const isDriverForm = (a.application_type || "DRIVER").toUpperCase() === "DRIVER";
                const rows = [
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
                      <div style={{ display: "flex", gap: 8 }}>
                        <button
                          type="button"
                          className="pd-btn"
                          onClick={() => {
                            setEmploymentType(null);
                            setOpenId(isOpen ? null : a.id);
                          }}
                        >
                          {isOpen ? "Close" : "Set up"}
                        </button>
                        <Link
                          to={`/operations/application-onboarding-review/${a.id}`}
                          className="pd-btn"
                          style={{ display: "inline-flex", alignItems: "center", textDecoration: "none" }}
                        >
                          Application
                        </Link>
                        <button
                          type="button"
                          className="pd-btn pd-btn-primary"
                          disabled={busyId === a.id}
                          onClick={() => void approve(a)}
                        >
                          {busyId === a.id ? "Approving…" : "Approve"}
                        </button>
                      </div>
                    </td>
                  </tr>,
                ];
                if (isOpen) {
                  rows.push(
                    <tr key={`${a.id}-setup`}>
                      <td colSpan={5} style={{ background: "var(--trk-bg)" }}>
                        <div style={{ maxWidth: 760, padding: "8px 0" }}>
                          <PersonEmploymentSetupPanel
                            mode="application"
                            applicationId={a.id}
                            editable
                            onEmploymentTypeChange={setEmploymentType}
                          />
                          {isDriverForm && (
                            <PersonWorkDetailsPanel
                              mode="application"
                              applicationId={a.id}
                              editable
                              lockedEmploymentType={employmentType}
                            />
                          )}
                          <PersonCompensationSetupAdminPanel
                            key={`nh-comp-${a.id}-${employmentType ?? "none"}`}
                            mode="application"
                            applicationId={a.id}
                            editable
                          />
                        </div>
                      </td>
                    </tr>,
                  );
                }
                return rows;
              })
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
