import { useEffect, useMemo, useState } from "react";
import { listPeopleDocuments, type PeopleDetail, type PeopleDocumentOut } from "../../api";

const DOC_TYPES_DRIVER = ["dot_medical", "mvr", "drug_test"] as const;

function docAccepted(docs: PeopleDocumentOut[], docType: string): boolean {
  return docs.some((d) => d.is_active && d.doc_type === docType && d.review_status === "ACCEPTED");
}

function cdlOnFile(docs: PeopleDocumentOut[]): boolean {
  return (
    docAccepted(docs, "CDL_FRONT") &&
    docAccepted(docs, "CDL_BACK")
  );
}

export default function PersonComplianceChecklist({
  detail,
  hasDriverRole,
}: {
  detail: PeopleDetail;
  hasDriverRole: boolean;
}) {
  const [docs, setDocs] = useState<PeopleDocumentOut[]>([]);

  useEffect(() => {
    let cancelled = false;
    void (async () => {
      try {
        const rows = await listPeopleDocuments(detail.id);
        if (!cancelled) setDocs(rows);
      } catch {
        if (!cancelled) setDocs([]);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [detail.id]);

  const items = useMemo(() => {
    const rows: { label: string; status: string; variant: "ok" | "warn" | "bad" }[] = [
      {
        label: "Work eligibility & agreements",
        status:
          detail.agree_info_accurate && detail.agree_background_check && detail.agree_dot_compliance
            ? "Complete"
            : "Review",
        variant:
          detail.agree_info_accurate && detail.agree_background_check && detail.agree_dot_compliance ? "ok" : "warn",
      },
    ];
    if (hasDriverRole) {
      rows.push({
        label: "Driver licence on file (front & back)",
        status: cdlOnFile(docs) ? "On file" : "Missing or pending",
        variant: cdlOnFile(docs) ? "ok" : "bad",
      });
      for (const dt of DOC_TYPES_DRIVER) {
        rows.push({
          label: dt === "dot_medical" ? "DOT medical" : dt === "mvr" ? "MVR" : "Drug & alcohol test",
          status: docAccepted(docs, dt) ? "Accepted" : "Not accepted",
          variant: docAccepted(docs, dt) ? "ok" : "warn",
        });
      }
      const jobs = detail.employment_history ?? [];
      const verified = jobs.some((j) => j && (j.company_name || j.position_title));
      rows.push({
        label: "Previous employers verified",
        status: verified ? "History on record" : "Not verified",
        variant: verified ? "ok" : "warn",
      });
    }
    return rows;
  }, [detail, docs, hasDriverRole]);

  return (
    <div className="pd-card">
      <h2 style={{ margin: 0, fontSize: 15, fontWeight: 600 }}>Requirement checklist</h2>
      <p className="pd-sub" style={{ margin: "6px 0 0" }}>
        Derived from job roles and document review status on this person (no HR approval queue).
      </p>
      <ul style={{ listStyle: "none", margin: "12px 0 0", padding: 0, display: "flex", flexDirection: "column", gap: 8 }}>
        {items.map((row) => (
          <li
            key={row.label}
            style={{
              display: "flex",
              justifyContent: "space-between",
              gap: 12,
              padding: "8px 10px",
              border: "1px solid var(--pd-line)",
              borderRadius: 8,
              background: "var(--pd-panel2)",
              fontSize: 13,
            }}
          >
            <span>{row.label}</span>
            <span
              className={`pd-pill ${
                row.variant === "ok" ? "pd-p-ok" : row.variant === "bad" ? "pd-p-bad" : "pd-p-warn"
              }`}
              style={{ flexShrink: 0 }}
            >
              {row.status}
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}
