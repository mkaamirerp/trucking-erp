import { Link } from "react-router-dom";
import { OPS } from "../../routes";
import { PEOPLE_DIR } from "./constants";

/**
 * Universal New Hires surface — bridges to existing person-application admin UI (currently driver-weighted APIs).
 */
export default function PeopleDirectoryNewHires() {
  return (
    <>
      <div>
        <div className="pd-eyebrow">Manage / Hiring</div>
        <h1 className="pd-title">New hires</h1>
        <p className="pd-sub">
          Occupation-independent queue for applications pending hire. Today the live admin workflow is tied to person applications (often driver-first); other application types are not claimed until supported.
        </p>
      </div>
      <div className="pd-card">
        <p className="pd-sub" style={{ margin: 0 }}>
          Combined vs Segmented hiring rules and HR final approval are backend-scoped. This page does not add hire buttons or second approval steps beyond what existing review screens already expose.
        </p>
      </div>
      <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
        <Link to={OPS.DRIVER_ONBOARDING_REVIEW} className="pd-btn pd-btn-primary" style={{ display: "inline-flex", alignItems: "center", textDecoration: "none" }}>
          Open application review queue
        </Link>
        <Link to={PEOPLE_DIR.directory} className="pd-btn" style={{ display: "inline-flex", alignItems: "center", textDecoration: "none" }}>
          Directory — all people
        </Link>
      </div>
      <div className="pd-note">
        When a universal application admin list ships, it will replace this bridge without changing the Directory rail label.
      </div>
    </>
  );
}
