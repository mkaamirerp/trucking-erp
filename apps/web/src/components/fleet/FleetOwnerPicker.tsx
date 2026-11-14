import { useEffect, useState } from "react";
import { listPeopleForWorkspace, type PeopleListItem } from "../../api";

/** Owner person select for owner-operator units. */
export default function FleetOwnerPicker({
  value,
  onChange,
  className,
}: {
  value: string;
  onChange: (v: string) => void;
  className: string;
}) {
  const [people, setPeople] = useState<PeopleListItem[] | null>(null);
  const [loadError, setLoadError] = useState(false);

  useEffect(() => {
    let alive = true;
    listPeopleForWorkspace({ limit: 500 })
      .then((rows) => alive && setPeople(rows))
      .catch(() => alive && setLoadError(true));
    return () => {
      alive = false;
    };
  }, []);

  return (
    <>
      <select value={value} onChange={(e) => onChange(e.target.value)} className={className}>
        <option value="">{people === null && !loadError ? "Loading…" : "Select owner…"}</option>
        {(people ?? []).map((p) => (
          <option key={p.id} value={String(p.id)}>
            {p.first_name} {p.last_name}
          </option>
        ))}
        {value && !(people ?? []).some((p) => String(p.id) === value) && <option value={value}>Person #{value}</option>}
      </select>
      {loadError && <p className="mt-1 text-xs text-red-600">Could not load people. You may not have access to the people list.</p>}
    </>
  );
}
