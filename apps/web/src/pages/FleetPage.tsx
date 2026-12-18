/**
 * Fleet — trucks and trailers asset management.
 * List all assets, add new ones, view assignment history (loads each asset was assigned to).
 */
import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { clsx } from "clsx";
import { listTrucks, listTrailers, type Truck, type Trailer } from "@/api";
import { FORM_INPUT_CLS } from "../components/fleet/FormField";
import YardsPanel from "../components/fleet/YardsPanel";
import FleetSearchBox from "../components/fleet/FleetSearchBox";
import { useScreenState, useScrollMemory } from "../lib/screenState";
import StatusButton from "../components/fleet/StatusButton";
import { FLEET_STATUS_OPTIONS } from "../lib/fleetForm";

type Tab = "trucks" | "trailers";




/** One list row. Edit, the unit # and the arrow all open the unit's own page (owner 2026-12-18). */
function AssetRow({ asset, isTruck, onChanged }: { asset: Truck | Trailer; isTruck: boolean; onChanged: () => void }) {
  const nav = useNavigate();
  const path = `/fleet/${isTruck ? "trucks" : "trailers"}/${asset.id}`;
  return (
    <tr className="border-t border-[var(--trk-border)] transition-colors">
      <td className="px-4 py-2">
        <button type="button" onClick={() => nav(path)} className="text-[var(--trk-text-muted)] hover:text-[var(--trk-text)] text-sm font-mono" aria-label={`Open ${asset.unit_number}`}>
          ▸
        </button>
      </td>
      <td className="px-4 py-2 text-sm font-semibold text-[var(--trk-text)]">
        <Link to={path} className="hover:underline">{asset.unit_number}</Link>
      </td>
      <td className="px-4 py-2 text-sm text-[var(--trk-text-muted)]">
        {"vin" in asset ? (asset.vin ?? "—") : "—"}
      </td>
      <td className="px-4 py-2 text-sm text-[var(--trk-text-muted)]">
        {asset.make && asset.model ? `${asset.make} ${asset.model}` : asset.make ?? asset.model ?? "—"}
      </td>
      <td className="px-4 py-2 text-sm text-[var(--trk-text-muted)]">
        {"trailer_type" in asset ? String(asset.trailer_type ?? "—").replace(/_/g, " ") : ((asset as Record<string, unknown>).asset_type as string) || "—"}
      </td>
      <td className="px-4 py-2 text-sm text-[var(--trk-text-muted)]">
        {asset.plate_number ?? "—"}
      </td>
      <td className="px-4 py-2 text-sm">
        <StatusButton kind={isTruck ? "trucks" : "trailers"} id={asset.id} unit={asset.unit_number} status={asset.status ?? "active"} onChanged={onChanged} />
      </td>
      <td className="px-4 py-2 text-sm">
        <Link to={path} className="text-[var(--trk-heading)] hover:underline text-xs font-medium">Edit</Link>
      </td>
    </tr>
  );
}

export default function FleetPage() {
  const [tab, setTab] = useScreenState<Tab>("fleet.tab", "trucks");
  const [trucks, setTrucks] = useState<Truck[]>([]);
  const [trailers, setTrailers] = useState<Trailer[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const navigate = useNavigate();

  const [search, setSearch] = useScreenState("fleet.search", "");
  const [statusFilter, setStatusFilter] = useScreenState("fleet.status", "");
  const latestRequest = useRef(0);
  const rootRef = useRef<HTMLDivElement>(null);
  useScrollMemory("fleet", rootRef, !loading);

  const loadFleet = useCallback(() => {
    const request = ++latestRequest.current;
    setLoading(true);
    setError(null);
    Promise.all([
      listTrucks({ page: 1, size: 200, q: search, status: statusFilter ? [statusFilter] : undefined }).then((r) => r.items ?? []),
      listTrailers({ page: 1, size: 200, q: search, status: statusFilter ? [statusFilter] : undefined }).then((r) => r.items ?? []),
    ])
      .then(([t, tr]) => {
        if (request !== latestRequest.current) return;
        setTrucks(t);
        setTrailers(tr);
      })
      .catch((e) => request === latestRequest.current && setError(e?.message ?? "Failed to load fleet"))
      .finally(() => request === latestRequest.current && setLoading(false));
  }, [search, statusFilter]);

  useEffect(() => {
    loadFleet();
  }, [loadFleet]);

  return (
    <div ref={rootRef} className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold text-[var(--trk-text)]">Fleet</h1>
          <p className="text-sm text-[var(--trk-text-muted)]">
            Trucks and trailers — add assets, view assignment history.
          </p>
        </div>
      </div>

      <YardsPanel />

      <div className="flex flex-wrap items-center gap-3">
        <FleetSearchBox onSearch={setSearch} initialText={search} />
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          aria-label="Filter by status"
          className={`${FORM_INPUT_CLS} w-auto`}
        >
          <option value="">All statuses</option>
          {FLEET_STATUS_OPTIONS.map((o) => (
            <option key={o.value} value={o.value}>{o.label}</option>
          ))}
        </select>
      </div>

      <div className="flex gap-2 border-b border-[var(--trk-border)]">
        <button
          type="button"
          onClick={() => setTab("trucks")}
          className={clsx(
            "px-4 py-2 text-sm font-medium rounded-t border-b-2 -mb-px transition-colors",
            tab === "trucks"
              ? "border-[var(--trk-heading)] text-[var(--trk-heading)]"
              : "border-transparent text-[var(--trk-text-muted)] hover:text-[var(--trk-text-muted)]"
          )}
        >
          Trucks ({trucks.length})
        </button>
        <button
          type="button"
          onClick={() => setTab("trailers")}
          className={clsx(
            "px-4 py-2 text-sm font-medium rounded-t border-b-2 -mb-px transition-colors",
            tab === "trailers"
              ? "border-[var(--trk-heading)] text-[var(--trk-heading)]"
              : "border-transparent text-[var(--trk-text-muted)] hover:text-[var(--trk-text-muted)]"
          )}
        >
          Trailers ({trailers.length})
        </button>
      </div>

      {error && (
        <div className="rounded-lg border border-red-500/30 bg-red-950/20 px-4 py-3 text-sm text-red-300">
          {error}
        </div>
      )}

      {tab === "trucks" && (
        <div className="rounded-lg border border-[var(--trk-border)] bg-[var(--trk-bg)] overflow-hidden">
          <div className="flex items-center justify-between px-4 py-3 border-b border-[var(--trk-border)]">
            <span className="text-sm font-semibold text-[var(--trk-text)]">Trucks</span>
            <button
              type="button"
              onClick={() => navigate("/fleet/trucks/new")}
              className="px-3 py-1.5 rounded bg-[var(--trk-heading)] text-[var(--trk-bg)] text-sm font-medium hover:bg-[var(--trk-heading)]"
            >
              + Add Truck
            </button>
          </div>

          <div className="overflow-x-auto">
            {loading && trucks.length === 0 ? (
              <div className="px-4 py-12 text-center text-[var(--trk-text-muted)] text-sm">
                Loading trucks…
              </div>
            ) : trucks.length === 0 ? (
              <div className="px-4 py-12 text-center text-[var(--trk-text-muted)] text-sm">
                {search || statusFilter ? `No matches${search ? ` for “${search}”` : ""}.` : <>No trucks yet. Click &quot;+ Add Truck&quot; to add one.</>}
              </div>
            ) : trucks.length === 0 ? (
              /* Form open, no trucks — show minimal placeholder so table area isn't empty during overlay */
              <div className="px-4 py-8 text-center text-[var(--trk-text-muted)] text-sm" aria-hidden="true">
                &nbsp;
              </div>
            ) : (
              <table className="min-w-full">
                <thead>
                  <tr className="border-b border-[var(--trk-border)]">
                    <th className="w-8 px-4 py-2" />
                    <th className="px-4 py-2 text-left text-xs font-medium text-[var(--trk-text-muted)]">Unit #</th>
                    <th className="px-4 py-2 text-left text-xs font-medium text-[var(--trk-text-muted)]">VIN</th>
                    <th className="px-4 py-2 text-left text-xs font-medium text-[var(--trk-text-muted)]">Make / Model</th>
                    <th className="px-4 py-2 text-left text-xs font-medium text-[var(--trk-text-muted)]">Type</th>
                    <th className="px-4 py-2 text-left text-xs font-medium text-[var(--trk-text-muted)]">Plate</th>
                    <th className="px-4 py-2 text-left text-xs font-medium text-[var(--trk-text-muted)]">Status</th>
                    <th className="px-4 py-2 text-left text-xs font-medium text-[var(--trk-text-muted)]">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {trucks.map((t) => (
                    <AssetRow
                      key={t.id}
                      asset={t}
                      isTruck
                      onChanged={loadFleet}
                    />
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </div>
      )}

      {tab === "trailers" && (
        <div className="rounded-lg border border-[var(--trk-border)] bg-[var(--trk-bg)] overflow-hidden">
          <div className="flex items-center justify-between px-4 py-3 border-b border-[var(--trk-border)]">
            <span className="text-sm font-semibold text-[var(--trk-text)]">Trailers</span>
            <button
              type="button"
              onClick={() => navigate("/fleet/trailers/new")}
              className="px-3 py-1.5 rounded bg-[var(--trk-heading)] text-[var(--trk-bg)] text-sm font-medium hover:bg-[var(--trk-heading)]"
            >
              + Add Trailer
            </button>
          </div>

          <div className="overflow-x-auto">
            {loading && trailers.length === 0 ? (
              <div className="px-4 py-12 text-center text-[var(--trk-text-muted)] text-sm">
                Loading trailers…
              </div>
            ) : trailers.length === 0 ? (
              <div className="px-4 py-12 text-center text-[var(--trk-text-muted)] text-sm">
                {search || statusFilter ? `No matches${search ? ` for “${search}”` : ""}.` : <>No trailers yet. Click &quot;+ Add Trailer&quot; to add one.</>}
              </div>
            ) : trailers.length === 0 ? (
              <div className="px-4 py-8 text-center text-[var(--trk-text-muted)] text-sm" aria-hidden="true">
                &nbsp;
              </div>
            ) : (
              <table className="min-w-full">
                <thead>
                  <tr className="border-b border-[var(--trk-border)]">
                    <th className="w-8 px-4 py-2" />
                    <th className="px-4 py-2 text-left text-xs font-medium text-[var(--trk-text-muted)]">Unit #</th>
                    <th className="px-4 py-2 text-left text-xs font-medium text-[var(--trk-text-muted)]">VIN</th>
                    <th className="px-4 py-2 text-left text-xs font-medium text-[var(--trk-text-muted)]">Make / Model</th>
                    <th className="px-4 py-2 text-left text-xs font-medium text-[var(--trk-text-muted)]">Type</th>
                    <th className="px-4 py-2 text-left text-xs font-medium text-[var(--trk-text-muted)]">Plate</th>
                    <th className="px-4 py-2 text-left text-xs font-medium text-[var(--trk-text-muted)]">Status</th>
                    <th className="px-4 py-2 text-left text-xs font-medium text-[var(--trk-text-muted)]">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {trailers.map((tr) => (
                    <AssetRow
                      key={tr.id}
                      asset={tr}
                      isTruck={false}
                      onChanged={loadFleet}
                    />
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </div>
      )}

    </div>
  );
}
