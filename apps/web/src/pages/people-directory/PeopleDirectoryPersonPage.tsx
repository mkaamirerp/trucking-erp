import { useMemo } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { PEOPLE_DIR, PERSON_TABS, type PersonTabId } from "./constants";
import { PersonDetailView } from "../PeopleWorkspacePage";

const RESERVED = new Set(PERSON_TABS.map((t) => t.id));

export default function PeopleDirectoryPersonPage() {
  const { personId, tab } = useParams<{ personId: string; tab?: string }>();
  const navigate = useNavigate();
  const id = personId ? Number(personId) : NaN;
  const activeTab = (tab && RESERVED.has(tab as PersonTabId) ? tab : "overview") as PersonTabId;

  const blade = useMemo(() => {
    let lastGroup = "";
    return PERSON_TABS.map((t) => {
      const showGrp = t.group && t.group !== lastGroup;
      if (t.group) lastGroup = t.group;
      return { ...t, showGrp };
    });
  }, []);

  if (!Number.isFinite(id)) {
    return <p className="pd-sub">Invalid person id.</p>;
  }

  return (
    <>
      <div className="pd-phead">
        <div className="pd-avatar" aria-hidden="true">
          ?
        </div>
        <div style={{ minWidth: 0 }}>
          <h1 className="pd-title" style={{ fontSize: 22 }}>
            Person #{id}
          </h1>
          <p className="pd-sub" style={{ margin: 0 }}>
            Universal profile · job roles here · workspace login permissions under Account &amp; security and Admin Roles
          </p>
          <Link to={PEOPLE_DIR.legacyPerson(id)} className="pd-link" style={{ fontSize: 12 }}>
            Open full classic layout (parity reference)
          </Link>
        </div>
      </div>

      <div className="pd-blade">
        <nav className="pd-bnav" aria-label="Person sections">
          {blade.map((t) => (
            <span key={t.id}>
              {t.showGrp && t.group ? <div className="pd-bgrp">{t.group}</div> : null}
              <Link
                to={PEOPLE_DIR.person(id, t.id)}
                className={activeTab === t.id ? "pd-active" : undefined}
                onClick={(e) => {
                  e.preventDefault();
                  navigate(PEOPLE_DIR.person(id, t.id));
                }}
              >
                {t.label}
              </Link>
            </span>
          ))}
        </nav>
        <div className="pd-bmain pd-embed-legacy">
          {activeTab === "groups" ? (
            <div className="pd-card pd-sub">
              <p style={{ margin: 0 }}>Person groups are not configured. No groups table exists in the database.</p>
            </div>
          ) : (
            <PersonDetailView embedInDirectory directoryTab={activeTab} />
          )}
        </div>
      </div>
    </>
  );
}
