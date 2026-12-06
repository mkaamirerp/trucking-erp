import { openSourcePdf, type PayStatement } from "@/payApi";

const cell = "border-b border-[var(--trk-border)] px-2 py-1 text-left text-xs text-[var(--trk-text)]";
const link = "text-xs font-semibold text-[var(--trk-heading)] underline";

function Records({ title, head, rows }: { title: string; head: string[]; rows: React.ReactNode[][] }) {
  return (
    <div className="mt-3">
      <h4 className="text-xs font-semibold text-[var(--trk-text)]">{title}</h4>
      {rows.length === 0 ? <p className="text-xs text-[var(--trk-text-muted)]">None in this period.</p> : (
        <table className="w-full">
          <thead>
            <tr>{head.map((h) => <th key={h} className={cell}>{h}</th>)}</tr>
          </thead>
          <tbody>
            {rows.map((row, i) => (
              <tr key={i}>{row.map((v, j) => <td key={j} className={cell}>{v}</td>)}</tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}

/** Trip numbers, miles, hours, fuel and tolls behind one statement, with the source PDFs. */
export default function StatementRecords({ records, onError }: { records: PayStatement["records"]; onError: (m: string) => void }) {
  const pdf = (label: string, path: string) => (
    <button type="button" key={path} className={link} onClick={() => void openSourcePdf(path).catch((e: Error) => onError(e.message))}>
      {label}
    </button>
  );
  return (
    <>
      <Records
        title="Trips"
        head={["Trip number", "Loads", "Loaded miles", "Empty miles", "Hours", "POD PDF"]}
        rows={records.trips.map((t) => [
          t.trip_number, t.loads.join(", "), t.loaded_miles, t.empty_miles, t.hours,
          <span className="flex flex-wrap gap-2">{t.pods.map((p) => pdf(p.name ?? `POD ${p.pod_id}`, `/loads/${p.load_id}/pod/${p.pod_id}/file`))}</span>,
        ])}
      />
      <Records
        title="Fuel (all purchases for this Person's trucks; only the lines above are deducted)"
        head={["Date", "Unit", "Product", "Site", "Quantity", "Invoice amount", "Invoice PDF"]}
        rows={records.fuel.map((f) => [
          f.date, f.unit, f.product, f.site ?? "not recorded", f.quantity == null ? "" : `${f.quantity} ${f.quantity_unit ?? "unit not recorded"}`, `${f.currency ?? "no currency"} ${f.amount}`,
          f.bvd_import_id ? pdf("BVD invoice", `/fuel/bvd/imports/${f.bvd_import_id}/document`) : "manual entry",
        ])}
      />
      <Records
        title="Tolls"
        head={["Date", "Agency", "Plate", "Amount"]}
        rows={records.tolls.map((t) => [t.date, t.agency, t.plate, `${t.currency ?? "currency not recorded"} ${t.amount}`])}
      />
    </>
  );
}
