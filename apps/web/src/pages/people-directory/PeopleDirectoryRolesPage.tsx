import { Link } from "react-router-dom";
import { PEOPLE_DIR } from "./constants";

export default function PeopleDirectoryRolesPage() {
  return (
    <>
      <div>
        <div className="pd-eyebrow">Monitor / Authorization</div>
        <h1 className="pd-title">Roles &amp; access</h1>
        <p className="pd-sub">
          <strong>Workspace authorization</strong> — who can sign in and what modules they may use in TruckERP.
        </p>
      </div>
      <div className="pd-card pd-sub">
        <p style={{ margin: "0 0 12px" }}>
          This is not where you assign occupational roles (Driver, Dispatcher, HR, …). Job roles are maintained on each person under <strong>Job roles</strong> in their profile.
        </p>
        <p style={{ margin: 0 }}>
          Mock policy templates, add-ons, and module grids from the HTML prototype are not implemented — use Admin Roles for RBAC.
        </p>
      </div>
      <Link to="/admin/roles" className="pd-btn pd-btn-primary" style={{ display: "inline-flex", alignItems: "center", width: "fit-content", textDecoration: "none" }}>
        Open Admin → Roles &amp; Permissions
      </Link>
      <div style={{ marginTop: 16 }}>
        <Link to={PEOPLE_DIR.overview} className="pd-link">
          ← Directory overview
        </Link>
      </div>
    </>
  );
}
