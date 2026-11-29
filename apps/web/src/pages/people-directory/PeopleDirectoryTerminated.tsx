import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { getPersonWorkspaceDetail, listPeopleForWorkspace, type PeopleDetail, type PeopleListItem } from "../../api";
import { PEOPLE_DIR } from "./constants";
import { lifecycleLabel, lifecyclePillClass, personDisplayName } from "./peopleDirectoryUtils";

async function mapPool<T, R>(items: T[], limit: number, fn: (item: T) => Promise<R | null>): Promise<(R | null)[]> {
  const out: (R | null)[] = new Array(items.length);
  let next = 0;
  async function worker() {
    for (;;) {
      const idx = next++;
      if (idx >= items.length) return;
      out[idx] = await fn(items[idx]);
    }
  }
  const workers = Math.min(limit, Math.max(items.length, 1));
  await Promise.all(Array.from({ length: workers }, () => worker()));
  return out;
}

export default function PeopleDirectoryTerminated() {
  const navigate = useNavigate();
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [rows, setRows] = useState<{ list: PeopleListItem; detail: PeopleDetail }[]>([]);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const list = await listPeopleForWorkspace({ limit: 200, offset: 0, include_disabled: true });
      const details = await mapPool(list, 6, async (p) => {
        try {
          return await getPersonWorkspaceDetail(p.id);
        } catch {
          return null;
        }
      });
      const ended: { list: PeopleListItem; detail: PeopleDetail }[] = [];
      list.forEach((p, idx) => {
        const d = details[idx];
        if (d?.termination_date) ended.push({ list: p, detail: d });
      });
      setRows(ended);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed to load employment-ended people.");
      setRows([]);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  return (
    <>
      <div>
        <div className="pd-eyebrow">Manage / Directory</div>
        <h1 className="pd-title">Employment ended</h1>
        <p className="pd-sub">
          People with a <strong>termination date</strong> on record. This is separate from lifecycle <em>Disabled</em> (hidden from default lists).
        </p>
      </div>
      <div className="pd-note">
        List API does not yet include termination date; this view loads detail per person (up to 200) to apply the correct filter without treating DISABLED as terminated.
      </div>
      {error ? <div className="pd-note" style={{ borderColor: "var(--pd-bad)" }}>{error}</div> : null}
      <div className="pd-tablewrap">
        <table className="pd-table">
          <thead>
            <tr>
              <th>Employee ID</th>
              <th>Name</th>
              <th>Termination date</th>
              <th>Lifecycle</th>
            </tr>
          </thead>
          <tbody>
            {loading ? (
              <tr>
                <td colSpan={4} className="pd-sub">
                  Loading employment-ended records…
                </td>
              </tr>
            ) : rows.length === 0 ? (
              <tr>
                <td colSpan={4} className="pd-sub">
                  No termination dates found in the loaded directory slice.
                </td>
              </tr>
            ) : (
              rows.map(({ list, detail }) => (
                <tr key={list.id} onClick={() => navigate(PEOPLE_DIR.person(list.id, "employment"))} tabIndex={0}>
                  <td style={{ fontFamily: "var(--pd-mono)" }}>{list.employee_number ?? "—"}</td>
                  <td>{personDisplayName(list)}</td>
                  <td>{detail.termination_date ?? "—"}</td>
                  <td>
                    <span className={`pd-pill ${lifecyclePillClass(list.status)}`}>{lifecycleLabel(list.status)}</span>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </>
  );
}
