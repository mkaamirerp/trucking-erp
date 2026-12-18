/**
 * Fleet — trucks and trailers asset management.
 * List all assets, add new ones, view assignment history (loads each asset was assigned to).
 */
import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { clsx } from "clsx";
import {
  listTrucks,
  listTrailers,
  createTruck,
  createTrailer,
  type Truck,
  type Trailer,
  uploadRegistrationDocument,
  uploadFleetFile,
  type RegistrationReadResult,
  type ApplicationEquipment,
  listApplicationEquipment,
  attachDocumentFromApplication,
} from "@/api";
import FleetOwnerPicker from "../components/fleet/FleetOwnerPicker";
import FleetPanel from "../components/fleet/FleetPanel";
import AccordionSection from "../components/fleet/AccordionSection";
import RegistrationUpload from "../components/fleet/RegistrationUpload";
import RegistrationNotice from "../components/fleet/RegistrationNotice";
import FormField, { FORM_INPUT_CLS, FORM_LABEL_CLS } from "../components/fleet/FormField";
import LessorFields from "../components/fleet/LessorFields";
import AssetTypeInput from "../components/fleet/AssetTypeInput";
import YardsPanel from "../components/fleet/YardsPanel";
import FleetSearchBox from "../components/fleet/FleetSearchBox";
import { useScreenState, useScrollMemory } from "../lib/screenState";
import StatusButton from "../components/fleet/StatusButton";
import OptionalFile from "../components/fleet/OptionalFile";
import OdometerField, { OdometerUnitPicker, type OdometerUnit } from "../components/fleet/OdometerField";
import { useDuplicateCheck } from "../components/fleet/useDuplicateCheck";
import { AxleConfigSelect, TrailerSizeSelect } from "../components/fleet/TrailerSpecFields";
import { initialOpenSections, openFilledSections } from "../lib/fleetPanel";
import {
  OWNERSHIP_OPTIONS,
  ODOMETER_LAST_UPDATED_MSG,
  missingMandatory,
  parseApiFieldErrors,
  vinWarning,
  fillOnlyEmpty,
  joinWarnings,
  warningsByField,
  showsLessorSection,
  FLEET_STATUS_OPTIONS,
  FUEL_OPTIONS,
  TRANSMISSION_OPTIONS,
  TRAILER_TYPE_OPTIONS,
  DOOR_OPTIONS,
  LESSOR_SECTION_TITLE,
  emptyLessor,
  lessorFromRecord,
  lessorPayload,
  fieldsToCheck,
  FIELD_CHECK_LABELS,
  type LessorValues,
  type FieldErrors,
} from "../lib/fleetForm";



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

  const [showAddTruck, setShowAddTruck] = useState(false);
  const [showAddTrailer, setShowAddTrailer] = useState(false);

  const [addError, setAddError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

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
              onClick={() => {
                setShowAddTruck(true);
                setShowAddTrailer(false);
                setAddError(null);
              }}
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
            ) : trucks.length === 0 && !showAddTruck ? (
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
              onClick={() => {
                setShowAddTrailer(true);
                setShowAddTruck(false);
                setAddError(null);
              }}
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
            ) : trailers.length === 0 && !showAddTrailer ? (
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

      {showAddTruck && (
        <AddTruckForm
          onSuccess={() => {
            setShowAddTruck(false);
            setAddError(null);
            loadFleet();
          }}
          onCancel={() => {
            setShowAddTruck(false);
            setAddError(null);
          }}
          onError={setAddError}
          error={addError}
          saving={saving}
          setSaving={setSaving}
        />
      )}
      {showAddTrailer && (
        <AddTrailerForm
          onSuccess={() => {
            setShowAddTrailer(false);
            setAddError(null);
            loadFleet();
          }}
          onCancel={() => {
            setShowAddTrailer(false);
            setAddError(null);
          }}
          onError={setAddError}
          error={addError}
          saving={saving}
          setSaving={setSaving}
        />
      )}
    </div>
  );
}



const TRUCK_SECTION_IDS = ["required", "vehicle", "registration", "lessor", "odometer", "insurance", "status"];
const TRUCK_SECTION_OF: Record<string, string> = {
  vin: "required", year: "required", make: "required", plate_number: "required", plate_region: "required",
  model: "vehicle", color: "vehicle", engine_make: "vehicle", engine_model: "vehicle", horsepower: "vehicle", fuel_type: "vehicle", num_axles: "vehicle",
  registered_owner_name: "registration", plate_owner_name: "registration",
};

/** Add truck form — full asset creation per fleet inventory spec */
function AddTruckForm({
  onSuccess,
  onCancel,
  onError,
  error,
  saving,
  setSaving,
}: {
  onSuccess: () => void;
  onCancel: () => void;
  onError: (s: string | null) => void;
  error: string | null;
  saving: boolean;
  setSaving: (v: boolean) => void;
}) {
  const [unitNumber, setUnitNumber] = useState("");
  const [ownerPersonId, setOwnerPersonId] = useState("");
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({});
  const [vin, setVin] = useState("");
  const [year, setYear] = useState("");
  const [make, setMake] = useState("");
  const [model, setModel] = useState("");
  const [color, setColor] = useState("");

  const [plateNumber, setPlateNumber] = useState("");
  const [plateRegion, setPlateRegion] = useState("");
  const [ownershipType, setOwnershipType] = useState("");
  const [purchaseDate, setPurchaseDate] = useState("");
  const [purchasePrice, setPurchasePrice] = useState("");

  const [engineMake, setEngineMake] = useState("");
  const [engineModel, setEngineModel] = useState("");
  const [engineSerial, setEngineSerial] = useState("");
  const [horsepower, setHorsepower] = useState("");
  const [fuelType, setFuelType] = useState("");
  const [transmission, setTransmission] = useState("");
  const [numAxles, setNumAxles] = useState("");
  const [gvwrLbs, setGvwrLbs] = useState("");

  const [odometerAtPurchase, setOdometerAtPurchase] = useState("");
  const [odoUnit, setOdoUnit] = useState<OdometerUnit>("km");
  const [currentOdometer, setCurrentOdometer] = useState("");
  const [appEquip, setAppEquip] = useState<ApplicationEquipment[]>([]);
  const [prefillApp, setPrefillApp] = useState<{ id: number; slots: string[] } | null>(null);
  useEffect(() => {
    let off = false;
    listApplicationEquipment().then((r) => { if (!off) setAppEquip(r); }).catch(() => {});
    return () => { off = true; };
  }, []);
  const prefillFromApplication = (applicationId: string) => {
    const e = appEquip.find((x) => String(x.application_id) === applicationId);
    if (!e) return;
    // Fills only empty fields; the operator reviews and saves. Nothing is created here.
    if (!year) setYear(e.truck.year ?? "");
    if (!make) setMake(e.truck.make ?? "");
    if (!model) setModel(e.truck.model ?? "");
    if (!currentOdometer && e.truck.current_odometer_km != null) setCurrentOdometer(String(e.truck.current_odometer_km));
    if (!ownershipType) setOwnershipType("owner_operator");
    setPrefillApp({ id: e.application_id, slots: e.document_slots.filter((s) => s.startsWith("truck_")) });
    setOpenSecs((o) => ({ ...o, required: true, vehicle: true, odometer: true }));
    setDirty(true);
  };
  const [odometerLastUpdated, setOdometerLastUpdated] = useState("");

  const [insuranceCarrier, setInsuranceCarrier] = useState("");
  const [insurancePolicyNumber, setInsurancePolicyNumber] = useState("");
  const [insuranceExpiry, setInsuranceExpiry] = useState("");

  const [status, setStatus] = useState("active");
  const [notes, setNotes] = useState("");

  const [registeredOwner, setRegisteredOwner] = useState("");
  const [plateOwner, setPlateOwner] = useState("");
  const [lessor, setLessor] = useState<LessorValues>(emptyLessor());
  const [assetType, setAssetType] = useState("");
  const [checkFields, setCheckFields] = useState<string[]>([]);
  const [dirty, setDirty] = useState(false);
  const [regBox, setRegBox] = useState(false);
  const [regFile, setRegFile] = useState<File | null>(null);
  const [insFile, setInsFile] = useState<File | null>(null);
  const duplicates = useDuplicateCheck("trucks", onCancel);
  const [regInfo, setRegInfo] = useState<{ filled: string[]; unclear: string[]; check: string[] } | null>(null);
  const [regWarn, setRegWarn] = useState<Record<string, string>>({});
  const [vinFilled, setVinFilled] = useState(false);
  const [openSecs, setOpenSecs] = useState<Record<string, boolean>>(() => initialOpenSections(TRUCK_SECTION_IDS));
  const toggleSec = (id: string) => setOpenSecs((o) => ({ ...o, [id]: !o[id] }));
  const openSec = (id: string) => setOpenSecs((o) => ({ ...o, [id]: true }));

  const applyRegistration = (result: RegistrationReadResult, file: File) => {
    const current = { vin, year, make, model, color, engine_make: engineMake, engine_model: engineModel, horsepower, fuel_type: fuelType, num_axles: numAxles, plate_number: plateNumber, plate_region: plateRegion, registered_owner_name: registeredOwner, plate_owner_name: plateOwner };
    const { patch, filled } = fillOnlyEmpty(current, result.suggestions, Object.keys(result.suggestions));
    const setters: Record<string, (v: string) => void> = { vin: (v) => setVin(v.toUpperCase()), year: setYear, make: setMake, model: setModel, color: setColor, engine_make: setEngineMake, engine_model: setEngineModel, horsepower: setHorsepower, fuel_type: setFuelType, num_axles: setNumAxles, plate_number: setPlateNumber, plate_region: setPlateRegion, registered_owner_name: setRegisteredOwner, plate_owner_name: setPlateOwner };
    for (const [k, v] of Object.entries(patch)) setters[k]?.(v);
    setRegFile(file);
    const check = fieldsToCheck(result.check_fields, patch);
    setCheckFields(check);
    setRegInfo({ filled, unclear: result.not_read_clearly, check: FIELD_CHECK_LABELS(check) });
    setRegWarn(warningsByField(result.warnings));
    setVinFilled("vin" in patch);
    setOpenSecs((o) => openFilledSections(o, Object.keys(patch), TRUCK_SECTION_OF));
    setDirty(true);
    void duplicates.check({ vin: patch.vin ?? vin, plate: patch.plate_number ?? plateNumber, make: patch.make ?? make });
  };
  const attachRegistration = async (id: number) => {
    const failed: string[] = [];
    if (regFile) await uploadRegistrationDocument("trucks", id, regFile).catch(() => failed.push("registration"));
    if (insFile) await uploadFleetFile("trucks", id, "insurance", insFile).catch(() => failed.push("insurance"));
    if (failed.length) window.alert(`The truck was saved, but the ${failed.join(" and ")} file could not be attached. Open Edit to upload it.`);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    onError(null);
    const errs: FieldErrors = missingMandatory({ ownership_type: ownershipType, unit_number: unitNumber, vin: vin, plate_number: plateNumber, plate_region: plateRegion, year: year, make: make });
    if (ownershipType === "owner_operator" && !ownerPersonId) errs.owner_person_id = "Pick the owner for an owner-operator unit";
    if (odometerLastUpdated && !currentOdometer.trim()) errs.odometer_last_updated = ODOMETER_LAST_UPDATED_MSG;
    setFieldErrors(errs);
    if (Object.keys(errs).length) {
      onError("Please fix the highlighted fields");
      return;
    }
    if (!(await duplicates.check({ vin, plate: plateNumber, make }))) return;
    setSaving(true);
    try {
      const payload: Parameters<typeof createTruck>[0] = {
        unit_number: unitNumber.trim(),
        vin: vin.trim().toUpperCase(),
        year: year ? parseInt(year, 10) : undefined,
        make: make.trim() || undefined,
        model: model.trim() || undefined,
        color: color.trim() || undefined,
        plate_number: plateNumber.trim() || undefined,
        plate_region: plateRegion.trim() || undefined,
        ownership_type: ownershipType,
        owner_person_id: ownershipType === "owner_operator" ? Number(ownerPersonId) : undefined,
        registered_owner_name: registeredOwner.trim() || undefined,
        plate_owner_name: plateOwner.trim() || undefined,
        asset_type: assetType.trim() || undefined,
        ...lessorPayload(lessor, undefined),
        purchase_date: purchaseDate || undefined,
        purchase_price: purchasePrice ? parseFloat(purchasePrice) : undefined,
        engine_make: engineMake.trim() || undefined,
        engine_model: engineModel.trim() || undefined,
        engine_serial: engineSerial.trim() || undefined,
        horsepower: horsepower ? parseInt(horsepower, 10) : undefined,
        fuel_type: fuelType || undefined,
        transmission: transmission || undefined,
        num_axles: numAxles ? parseInt(numAxles, 10) : undefined,
        gvwr_lbs: gvwrLbs ? parseInt(gvwrLbs, 10) : undefined,
        odometer_at_purchase: odometerAtPurchase ? parseInt(odometerAtPurchase, 10) : undefined,
        current_odometer: currentOdometer ? parseInt(currentOdometer, 10) : undefined,
        odometer_last_updated: odometerLastUpdated
          ? (odometerLastUpdated.length === 16 ? `${odometerLastUpdated}:00` : odometerLastUpdated)
          : undefined,
        insurance_carrier: insuranceCarrier.trim() || undefined,
        insurance_policy_number: insurancePolicyNumber.trim() || undefined,
        insurance_expiry: insuranceExpiry || undefined,
        status,
        notes: notes.trim() || undefined,
      };
      const created = await createTruck(payload);
      await attachRegistration(created.id);
      // Files the applicant already uploaded travel with the truck: attach them, no re-upload.
      if (prefillApp) {
        for (const slot of prefillApp.slots) {
          if (slot === "truck_registration" && regFile) continue; // an uploaded registration was just attached
          try { await attachDocumentFromApplication("trucks", created.id, prefillApp.id, slot); } catch { /* optional; staff can retry from the API */ }
        }
      }
      onSuccess();
    } catch (err: unknown) {
      const parsed = parseApiFieldErrors(err, "Failed to add truck");
      setFieldErrors(parsed.fields);
      onError(parsed.general ?? (Object.keys(parsed.fields).length ? "Please fix the highlighted fields" : "Failed to add truck"));
    } finally {
      setSaving(false);
    }
  };

  const vinWarn = joinWarnings(vinWarning(vin), regWarn.vin);
  return (
    <>
      <FleetPanel title="Add Truck Asset" formId="add-truck-form" dirty={dirty} onDirty={() => setDirty(true)} onCancel={onCancel} onSubmit={handleSubmit} saving={saving} saveLabel="Add Truck" savingLabel="Adding…" error={error}>
        <div className="flex-1 px-6 py-5 space-y-4">
          <RegistrationNotice what="truck" onOpen={() => setRegBox(true)} info={regInfo} />
          {appEquip.length > 0 && (
            <div className="rounded border border-[var(--trk-border)] p-3 text-sm" data-testid="application-equipment-prefill">
              <label className="block text-xs text-[var(--trk-text-muted)] mb-1">Start from an approved owner-operator application (fills empty fields only; mileage converted to km)</label>
              <select className={FORM_INPUT_CLS} defaultValue="" onChange={(e) => prefillFromApplication(e.target.value)} aria-label="Prefill from owner-operator application">
                <option value="">Choose an application…</option>
                {appEquip.map((x) => (
                  <option key={x.application_id} value={x.application_id}>
                    {x.first_name} {x.last_name} · {[x.truck.year, x.truck.make, x.truck.model].filter(Boolean).join(" ")}
                  </option>
                ))}
              </select>
            </div>
          )}

          <AccordionSection id="required" title="Required details" open={openSecs.required} onToggle={() => toggleSec("required")} onEdit={() => openSec("required")}>
            <FormField label="Ownership type" required error={fieldErrors.ownership_type}>
              <select value={ownershipType} onChange={(e) => setOwnershipType(e.target.value)} className={FORM_INPUT_CLS}>
                <option value="">Select…</option>
                {OWNERSHIP_OPTIONS.map((o) => (
                  <option key={o.value} value={o.value}>{o.label}</option>
                ))}
              </select>
            </FormField>
            {ownershipType === "owner_operator" && (
              <FormField label="Owner" required error={fieldErrors.owner_person_id}>
                <FleetOwnerPicker value={ownerPersonId} onChange={setOwnerPersonId} className={FORM_INPUT_CLS} />
              </FormField>
            )}
            <FormField label="Unit #" required error={fieldErrors.unit_number}>
              <input value={unitNumber} onChange={(e) => setUnitNumber(e.target.value.toUpperCase())} className={FORM_INPUT_CLS} placeholder="101" />
            </FormField>
            <FormField label="VIN" required error={fieldErrors.vin} warning={vinWarn} highlight={vinFilled} callout={vinFilled ? "Please check this one carefully" : null}>
              <input value={vin} onChange={(e) => setVin(e.target.value.toUpperCase())} onBlur={() => void duplicates.check({ vin, plate: plateNumber, make })} className={FORM_INPUT_CLS} placeholder="1HGBH41JXMN109186" />
            </FormField>
            <FormField label="Year" required error={fieldErrors.year} check={checkFields.includes("year")} warning={regWarn.year}>
              <input type="number" min={1900} max={2100} value={year} onChange={(e) => setYear(e.target.value)} className={FORM_INPUT_CLS} placeholder="2024" />
            </FormField>
            <FormField label="Make" required error={fieldErrors.make} check={checkFields.includes("make")} warning={regWarn.make}>
              <input value={make} onChange={(e) => setMake(e.target.value)} className={FORM_INPUT_CLS} placeholder="Freightliner" />
            </FormField>
            <FormField label="Plate #" required error={fieldErrors.plate_number} check={checkFields.includes("plate_number")}>
              <input value={plateNumber} onChange={(e) => setPlateNumber(e.target.value.toUpperCase())} onBlur={() => void duplicates.check({ vin, plate: plateNumber, make })} className={FORM_INPUT_CLS} placeholder="ABC 1234" />
            </FormField>
            <FormField label="Plate Region" required error={fieldErrors.plate_region} check={checkFields.includes("plate_region")}>
              <input value={plateRegion} onChange={(e) => setPlateRegion(e.target.value.toUpperCase())} className={FORM_INPUT_CLS} placeholder="ON" />
            </FormField>
          </AccordionSection>

          <AccordionSection id="vehicle" title="Vehicle details" note="optional" open={openSecs.vehicle} onToggle={() => toggleSec("vehicle")} onEdit={() => openSec("vehicle")}>
            <FormField label="Asset type">
              <AssetTypeInput value={assetType} onChange={setAssetType} />
            </FormField>
            <FormField label="Model" check={checkFields.includes("model")}>
              <input value={model} onChange={(e) => setModel(e.target.value)} className={FORM_INPUT_CLS} placeholder="Cascadia" />
            </FormField>
            <FormField label="Color" check={checkFields.includes("color")}>
              <input value={color} onChange={(e) => setColor(e.target.value)} className={FORM_INPUT_CLS} placeholder="White" />
            </FormField>
            <FormField label="Engine Make">
              <input value={engineMake} onChange={(e) => setEngineMake(e.target.value)} className={FORM_INPUT_CLS} placeholder="Detroit" />
            </FormField>
            <FormField label="Engine Model">
              <input value={engineModel} onChange={(e) => setEngineModel(e.target.value)} className={FORM_INPUT_CLS} placeholder="DD15" />
            </FormField>
            <FormField label="Engine Serial">
              <input value={engineSerial} onChange={(e) => setEngineSerial(e.target.value)} className={FORM_INPUT_CLS} placeholder="ABC123" />
            </FormField>
            <FormField label="Horsepower">
              <input type="number" min={1} value={horsepower} onChange={(e) => setHorsepower(e.target.value)} className={FORM_INPUT_CLS} placeholder="450" />
            </FormField>
            <FormField label="Fuel Type" check={checkFields.includes("fuel_type")}>
              <select value={fuelType} onChange={(e) => setFuelType(e.target.value)} className={FORM_INPUT_CLS}>
                <option value="">—</option>
                {FUEL_OPTIONS.map((o) => (
                  <option key={o.value} value={o.value}>{o.label}</option>
                ))}
              </select>
            </FormField>
            <FormField label="Transmission">
              <select value={transmission} onChange={(e) => setTransmission(e.target.value)} className={FORM_INPUT_CLS}>
                <option value="">—</option>
                {TRANSMISSION_OPTIONS.map((o) => (
                  <option key={o.value} value={o.value}>{o.label}</option>
                ))}
              </select>
            </FormField>
            <FormField label="Num Axles" check={checkFields.includes("num_axles")}>
              <input type="number" min={1} value={numAxles} onChange={(e) => setNumAxles(e.target.value)} className={FORM_INPUT_CLS} placeholder="3" />
            </FormField>
            <FormField label="GVWR (lbs)">
              <input type="number" min={1} value={gvwrLbs} onChange={(e) => setGvwrLbs(e.target.value)} className={FORM_INPUT_CLS} placeholder="80000" />
            </FormField>
          </AccordionSection>

          <AccordionSection id="registration" title="Registration owners & purchase" note="optional" open={openSecs.registration} onToggle={() => toggleSec("registration")} onEdit={() => openSec("registration")}>
            <FormField label="Registered owner (vehicle portion)" check={checkFields.includes("registered_owner_name")}>
              <input value={registeredOwner} onChange={(e) => setRegisteredOwner(e.target.value)} className={FORM_INPUT_CLS} maxLength={255} />
            </FormField>
            <FormField label="Plate owner (plate portion)" check={checkFields.includes("plate_owner_name")}>
              <input value={plateOwner} onChange={(e) => setPlateOwner(e.target.value)} className={FORM_INPUT_CLS} maxLength={255} />
            </FormField>
            <FormField label="Purchase Date">
              <input type="date" value={purchaseDate} onChange={(e) => setPurchaseDate(e.target.value)} className={FORM_INPUT_CLS} />
            </FormField>
            <FormField label="Purchase Price ($)">
              <input type="number" min={0} step={0.01} value={purchasePrice} onChange={(e) => setPurchasePrice(e.target.value)} className={FORM_INPUT_CLS} placeholder="85000" />
            </FormField>
            {!(regFile && regInfo) && <OptionalFile label="Upload registration" file={regFile} onChange={(f) => { setRegFile(f); setDirty(true); }} />}
          </AccordionSection>

          {showsLessorSection(ownershipType) && (
            <AccordionSection id="lessor" title={LESSOR_SECTION_TITLE} note="optional" open={openSecs.lessor} onToggle={() => toggleSec("lessor")} onEdit={() => openSec("lessor")}>
              <LessorFields values={lessor} onChange={(k, v) => setLessor((l) => ({ ...l, [k]: v }))} />
            </AccordionSection>
          )}

          <AccordionSection id="odometer" title="Odometer" note="optional" open={openSecs.odometer} onToggle={() => toggleSec("odometer")} onEdit={() => openSec("odometer")}>
            <OdometerUnitPicker unit={odoUnit} onChange={setOdoUnit} />
            <OdometerField label="Odometer at Purchase" unit={odoUnit} km={odometerAtPurchase} onKm={setOdometerAtPurchase} placeholder="0" />
            <OdometerField label="Current Odometer" unit={odoUnit} km={currentOdometer} onKm={(v) => { setCurrentOdometer(v); if (!v.trim()) setOdometerLastUpdated(""); }} placeholder="125000" />
            <FormField label="Odometer Last Updated" error={fieldErrors.odometer_last_updated}>
              <input
                type="datetime-local"
                value={odometerLastUpdated}
                onChange={(e) => setOdometerLastUpdated(e.target.value)}
                disabled={!currentOdometer.trim()}
                title={!currentOdometer.trim() ? "Enter the current odometer first" : undefined}
                className={`${FORM_INPUT_CLS} disabled:opacity-50`}
              />
            </FormField>
          </AccordionSection>

          <AccordionSection id="insurance" title="Insurance" note="optional" open={openSecs.insurance} onToggle={() => toggleSec("insurance")} onEdit={() => openSec("insurance")}>
            <FormField label="Insurance Carrier">
              <input value={insuranceCarrier} onChange={(e) => setInsuranceCarrier(e.target.value)} className={FORM_INPUT_CLS} placeholder="Progressive" />
            </FormField>
            <FormField label="Policy #">
              <input value={insurancePolicyNumber} onChange={(e) => setInsurancePolicyNumber(e.target.value)} className={FORM_INPUT_CLS} placeholder="POL-12345" />
            </FormField>
            <FormField label="Expiry">
              <input type="date" value={insuranceExpiry} onChange={(e) => setInsuranceExpiry(e.target.value)} className={FORM_INPUT_CLS} />
            </FormField>
            <OptionalFile label="Upload insurance" file={insFile} onChange={(f) => { setInsFile(f); setDirty(true); }} />
          </AccordionSection>

          <AccordionSection id="status" title="Status & Notes" note="optional" open={openSecs.status} onToggle={() => toggleSec("status")} onEdit={() => openSec("status")}>
            <FormField label="Status">
              <select value={status} onChange={(e) => setStatus(e.target.value)} className={FORM_INPUT_CLS}>
                {FLEET_STATUS_OPTIONS.map((o) => (
                  <option key={o.value} value={o.value}>{o.label}</option>
                ))}
              </select>
            </FormField>
            <div className="col-span-2">
              <label className={FORM_LABEL_CLS}>Notes</label>
              <textarea value={notes} onChange={(e) => setNotes(e.target.value)} className={`${FORM_INPUT_CLS} min-h-[80px] resize-y`} placeholder="Additional notes…" rows={3} />
            </div>
          </AccordionSection>
        </div>
      </FleetPanel>
      {duplicates.dialog}
      <RegistrationUpload kind="trucks" open={regBox} onClose={() => setRegBox(false)} onResult={applyRegistration} />
    </>
  );
}

const TRAILER_SECTION_IDS = ["required", "specs", "registration", "lessor", "reefer", "insurance", "status"];
const TRAILER_SECTION_OF: Record<string, string> = {
  vin: "required", year: "required", make: "required", plate_number: "required", plate_region: "required",
  model: "specs", num_axles: "specs",
  registered_owner_name: "registration", plate_owner_name: "registration",
};

/** Add trailer form — full asset creation per fleet inventory spec */
function AddTrailerForm({
  onSuccess,
  onCancel,
  onError,
  error,
  saving,
  setSaving,
}: {
  onSuccess: () => void;
  onCancel: () => void;
  onError: (s: string | null) => void;
  error: string | null;
  saving: boolean;
  setSaving: (v: boolean) => void;
}) {
  const [unitNumber, setUnitNumber] = useState("");
  const [ownerPersonId, setOwnerPersonId] = useState("");
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({});
  const [vin, setVin] = useState("");
  const [year, setYear] = useState("");
  const [make, setMake] = useState("");
  const [model, setModel] = useState("");

  const [plateNumber, setPlateNumber] = useState("");
  const [plateRegion, setPlateRegion] = useState("");
  const [ownershipType, setOwnershipType] = useState("");
  const [purchaseDate, setPurchaseDate] = useState("");
  const [purchasePrice, setPurchasePrice] = useState("");

  const [trailerType, setTrailerType] = useState("dry_van");
  const [lengthFt, setLengthFt] = useState("");
  const [numAxles, setNumAxles] = useState("");
  const [gvwrLbs, setGvwrLbs] = useState("");
  const [doorType, setDoorType] = useState("");

  const [reeferMake, setReeferMake] = useState("");
  const [reeferModel, setReeferModel] = useState("");
  const [reeferSerial, setReeferSerial] = useState("");

  const [insuranceCarrier, setInsuranceCarrier] = useState("");
  const [insurancePolicyNumber, setInsurancePolicyNumber] = useState("");
  const [insuranceExpiry, setInsuranceExpiry] = useState("");

  const [status, setStatus] = useState("active");
  const [notes, setNotes] = useState("");

  const [registeredOwner, setRegisteredOwner] = useState("");
  const [plateOwner, setPlateOwner] = useState("");
  const [lessor, setLessor] = useState<LessorValues>(emptyLessor());
  const [checkFields, setCheckFields] = useState<string[]>([]);
  const [dirty, setDirty] = useState(false);
  const [regBox, setRegBox] = useState(false);
  const [regFile, setRegFile] = useState<File | null>(null);
  const [insFile, setInsFile] = useState<File | null>(null);
  const duplicates = useDuplicateCheck("trailers", onCancel);
  const [regInfo, setRegInfo] = useState<{ filled: string[]; unclear: string[]; check: string[] } | null>(null);
  const [regWarn, setRegWarn] = useState<Record<string, string>>({});
  const [vinFilled, setVinFilled] = useState(false);
  const [openSecs, setOpenSecs] = useState<Record<string, boolean>>(() => initialOpenSections(TRAILER_SECTION_IDS));
  const toggleSec = (id: string) => setOpenSecs((o) => ({ ...o, [id]: !o[id] }));
  const openSec = (id: string) => setOpenSecs((o) => ({ ...o, [id]: true }));

  const applyRegistration = (result: RegistrationReadResult, file: File) => {
    const current = { vin, year, make, model, num_axles: numAxles, plate_number: plateNumber, plate_region: plateRegion, registered_owner_name: registeredOwner, plate_owner_name: plateOwner };
    const { patch, filled } = fillOnlyEmpty(current, result.suggestions, Object.keys(result.suggestions));
    const setters: Record<string, (v: string) => void> = { vin: (v) => setVin(v.toUpperCase()), year: setYear, make: setMake, model: setModel, num_axles: setNumAxles, plate_number: setPlateNumber, plate_region: setPlateRegion, registered_owner_name: setRegisteredOwner, plate_owner_name: setPlateOwner };
    for (const [k, v] of Object.entries(patch)) setters[k]?.(v);
    setRegFile(file);
    const check = fieldsToCheck(result.check_fields, patch);
    setCheckFields(check);
    setRegInfo({ filled, unclear: result.not_read_clearly, check: FIELD_CHECK_LABELS(check) });
    setRegWarn(warningsByField(result.warnings));
    setVinFilled("vin" in patch);
    setOpenSecs((o) => openFilledSections(o, Object.keys(patch), TRAILER_SECTION_OF));
    setDirty(true);
    void duplicates.check({ vin: patch.vin ?? vin, plate: patch.plate_number ?? plateNumber, make: patch.make ?? make });
  };
  const attachRegistration = async (id: number) => {
    const failed: string[] = [];
    if (regFile) await uploadRegistrationDocument("trailers", id, regFile).catch(() => failed.push("registration"));
    if (insFile) await uploadFleetFile("trailers", id, "insurance", insFile).catch(() => failed.push("insurance"));
    if (failed.length) window.alert(`The trailer was saved, but the ${failed.join(" and ")} file could not be attached. Open Edit to upload it.`);
  };

  const isReefer = trailerType === "reefer";

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    onError(null);
    const errs: FieldErrors = missingMandatory({ ownership_type: ownershipType, unit_number: unitNumber, vin: vin, plate_number: plateNumber, plate_region: plateRegion, year: year, make: make });
    if (ownershipType === "owner_operator" && !ownerPersonId) errs.owner_person_id = "Pick the owner for an owner-operator unit";
    setFieldErrors(errs);
    if (Object.keys(errs).length) {
      onError("Please fix the highlighted fields");
      return;
    }
    if (!(await duplicates.check({ vin, plate: plateNumber, make }))) return;
    setSaving(true);
    try {
      const payload: Parameters<typeof createTrailer>[0] = {
        unit_number: unitNumber.trim(),
        vin: vin.trim() || undefined,
        year: year ? parseInt(year, 10) : undefined,
        make: make.trim() || undefined,
        model: model.trim() || undefined,
        plate_number: plateNumber.trim() || undefined,
        plate_region: plateRegion.trim() || undefined,
        ownership_type: ownershipType,
        owner_person_id: ownershipType === "owner_operator" ? Number(ownerPersonId) : undefined,
        registered_owner_name: registeredOwner.trim() || undefined,
        plate_owner_name: plateOwner.trim() || undefined,
        ...lessorPayload(lessor, undefined),
        purchase_date: purchaseDate || undefined,
        purchase_price: purchasePrice ? parseFloat(purchasePrice) : undefined,
        trailer_type: trailerType,
        length_ft: lengthFt ? parseInt(lengthFt, 10) : undefined,
        num_axles: numAxles ? parseInt(numAxles, 10) : undefined,
        gvwr_lbs: gvwrLbs ? parseInt(gvwrLbs, 10) : undefined,
        door_type: doorType || undefined,
        insurance_carrier: insuranceCarrier.trim() || undefined,
        insurance_policy_number: insurancePolicyNumber.trim() || undefined,
        insurance_expiry: insuranceExpiry || undefined,
        status,
        notes: notes.trim() || undefined,
      };
      if (isReefer) {
        payload.reefer_make = reeferMake.trim() || undefined;
        payload.reefer_model = reeferModel.trim() || undefined;
        payload.reefer_serial = reeferSerial.trim() || undefined;
      }
      const created = await createTrailer(payload);
      await attachRegistration(created.id);
      onSuccess();
    } catch (err: unknown) {
      const parsed = parseApiFieldErrors(err, "Failed to add trailer");
      setFieldErrors(parsed.fields);
      onError(parsed.general ?? (Object.keys(parsed.fields).length ? "Please fix the highlighted fields" : "Failed to add trailer"));
    } finally {
      setSaving(false);
    }
  };

  const vinWarn = joinWarnings(vinWarning(vin), regWarn.vin);
  return (
    <>
      <FleetPanel title="Add Trailer Asset" formId="add-trailer-form" dirty={dirty} onDirty={() => setDirty(true)} onCancel={onCancel} onSubmit={handleSubmit} saving={saving} saveLabel="Add Trailer" savingLabel="Adding…" error={error}>
        <div className="flex-1 px-6 py-5 space-y-4">
          <RegistrationNotice what="trailer" onOpen={() => setRegBox(true)} info={regInfo} />

          <AccordionSection id="required" title="Required details" open={openSecs.required} onToggle={() => toggleSec("required")} onEdit={() => openSec("required")}>
            <FormField label="Ownership type" required error={fieldErrors.ownership_type}>
              <select value={ownershipType} onChange={(e) => setOwnershipType(e.target.value)} className={FORM_INPUT_CLS}>
                <option value="">Select…</option>
                {OWNERSHIP_OPTIONS.map((o) => (
                  <option key={o.value} value={o.value}>{o.label}</option>
                ))}
              </select>
            </FormField>
            {ownershipType === "owner_operator" && (
              <FormField label="Owner" required error={fieldErrors.owner_person_id}>
                <FleetOwnerPicker value={ownerPersonId} onChange={setOwnerPersonId} className={FORM_INPUT_CLS} />
              </FormField>
            )}
            <FormField label="Unit #" required error={fieldErrors.unit_number}>
              <input value={unitNumber} onChange={(e) => setUnitNumber(e.target.value.toUpperCase())} className={FORM_INPUT_CLS} placeholder="T-101" />
            </FormField>
            <FormField label="VIN" required error={fieldErrors.vin} warning={vinWarn} highlight={vinFilled} callout={vinFilled ? "Please check this one carefully" : null}>
              <input value={vin} onChange={(e) => setVin(e.target.value.toUpperCase())} onBlur={() => void duplicates.check({ vin, plate: plateNumber, make })} className={FORM_INPUT_CLS} placeholder="1HGBH41JXMN109186" />
            </FormField>
            <FormField label="Year" required error={fieldErrors.year} check={checkFields.includes("year")} warning={regWarn.year}>
              <input type="number" min={1900} max={2100} value={year} onChange={(e) => setYear(e.target.value)} className={FORM_INPUT_CLS} placeholder="2024" />
            </FormField>
            <FormField label="Make" required error={fieldErrors.make} check={checkFields.includes("make")} warning={regWarn.make}>
              <input value={make} onChange={(e) => setMake(e.target.value)} className={FORM_INPUT_CLS} placeholder="Wabash" />
            </FormField>
            <FormField label="Plate #" required error={fieldErrors.plate_number} check={checkFields.includes("plate_number")}>
              <input value={plateNumber} onChange={(e) => setPlateNumber(e.target.value.toUpperCase())} onBlur={() => void duplicates.check({ vin, plate: plateNumber, make })} className={FORM_INPUT_CLS} placeholder="ABC 1234" />
            </FormField>
            <FormField label="Plate Region" required error={fieldErrors.plate_region} check={checkFields.includes("plate_region")}>
              <input value={plateRegion} onChange={(e) => setPlateRegion(e.target.value.toUpperCase())} className={FORM_INPUT_CLS} placeholder="ON" />
            </FormField>
          </AccordionSection>

          <AccordionSection id="specs" title="Trailer details" note="optional" open={openSecs.specs} onToggle={() => toggleSec("specs")} onEdit={() => openSec("specs")}>
            <FormField label="Model" check={checkFields.includes("model")}>
              <input value={model} onChange={(e) => setModel(e.target.value)} className={FORM_INPUT_CLS} placeholder="53 ft Reefer" />
            </FormField>
            <FormField label="Trailer Type">
              <select value={trailerType} onChange={(e) => setTrailerType(e.target.value)} className={FORM_INPUT_CLS}>
                {TRAILER_TYPE_OPTIONS.map((o) => (
                  <option key={o.value} value={o.value}>{o.label}</option>
                ))}
              </select>
            </FormField>
            <FormField label="Size">
              <TrailerSizeSelect value={lengthFt} onChange={setLengthFt} />
            </FormField>
            <FormField label="Axle configuration" check={checkFields.includes("num_axles")}>
              <AxleConfigSelect value={numAxles} onChange={setNumAxles} />
            </FormField>
            <FormField label="GVWR (lbs)">
              <input type="number" min={1} value={gvwrLbs} onChange={(e) => setGvwrLbs(e.target.value)} className={FORM_INPUT_CLS} placeholder="80000" />
            </FormField>
            <FormField label="Door Type">
              <select value={doorType} onChange={(e) => setDoorType(e.target.value)} className={FORM_INPUT_CLS}>
                <option value="">—</option>
                {DOOR_OPTIONS.map((o) => (
                  <option key={o.value} value={o.value}>{o.label}</option>
                ))}
              </select>
            </FormField>
          </AccordionSection>

          <AccordionSection id="registration" title="Registration owners & purchase" note="optional" open={openSecs.registration} onToggle={() => toggleSec("registration")} onEdit={() => openSec("registration")}>
            <FormField label="Registered owner (vehicle portion)" check={checkFields.includes("registered_owner_name")}>
              <input value={registeredOwner} onChange={(e) => setRegisteredOwner(e.target.value)} className={FORM_INPUT_CLS} maxLength={255} />
            </FormField>
            <FormField label="Plate owner (plate portion)" check={checkFields.includes("plate_owner_name")}>
              <input value={plateOwner} onChange={(e) => setPlateOwner(e.target.value)} className={FORM_INPUT_CLS} maxLength={255} />
            </FormField>
            <FormField label="Purchase Date">
              <input type="date" value={purchaseDate} onChange={(e) => setPurchaseDate(e.target.value)} className={FORM_INPUT_CLS} />
            </FormField>
            <FormField label="Purchase Price ($)">
              <input type="number" min={0} step={0.01} value={purchasePrice} onChange={(e) => setPurchasePrice(e.target.value)} className={FORM_INPUT_CLS} placeholder="45000" />
            </FormField>
            {!(regFile && regInfo) && <OptionalFile label="Upload registration" file={regFile} onChange={(f) => { setRegFile(f); setDirty(true); }} />}
          </AccordionSection>

          {showsLessorSection(ownershipType) && (
            <AccordionSection id="lessor" title={LESSOR_SECTION_TITLE} note="optional" open={openSecs.lessor} onToggle={() => toggleSec("lessor")} onEdit={() => openSec("lessor")}>
              <LessorFields values={lessor} onChange={(k, v) => setLessor((l) => ({ ...l, [k]: v }))} />
            </AccordionSection>
          )}

          {isReefer && (
            <AccordionSection id="reefer" title="Reefer Info" note="optional" open={openSecs.reefer} onToggle={() => toggleSec("reefer")} onEdit={() => openSec("reefer")}>
              <FormField label="Reefer Make">
                <input value={reeferMake} onChange={(e) => setReeferMake(e.target.value)} className={FORM_INPUT_CLS} placeholder="Carrier" />
              </FormField>
              <FormField label="Reefer Model">
                <input value={reeferModel} onChange={(e) => setReeferModel(e.target.value)} className={FORM_INPUT_CLS} placeholder="X4 7500" />
              </FormField>
              <FormField label="Reefer Serial">
                <input value={reeferSerial} onChange={(e) => setReeferSerial(e.target.value)} className={FORM_INPUT_CLS} placeholder="ABC123" />
              </FormField>
            </AccordionSection>
          )}

          <AccordionSection id="insurance" title="Insurance" note="optional" open={openSecs.insurance} onToggle={() => toggleSec("insurance")} onEdit={() => openSec("insurance")}>
            <FormField label="Insurance Carrier">
              <input value={insuranceCarrier} onChange={(e) => setInsuranceCarrier(e.target.value)} className={FORM_INPUT_CLS} placeholder="Progressive" />
            </FormField>
            <FormField label="Policy #">
              <input value={insurancePolicyNumber} onChange={(e) => setInsurancePolicyNumber(e.target.value)} className={FORM_INPUT_CLS} placeholder="POL-12345" />
            </FormField>
            <FormField label="Expiry">
              <input type="date" value={insuranceExpiry} onChange={(e) => setInsuranceExpiry(e.target.value)} className={FORM_INPUT_CLS} />
            </FormField>
            <OptionalFile label="Upload insurance" file={insFile} onChange={(f) => { setInsFile(f); setDirty(true); }} />
          </AccordionSection>

          <AccordionSection id="status" title="Status & Notes" note="optional" open={openSecs.status} onToggle={() => toggleSec("status")} onEdit={() => openSec("status")}>
            <FormField label="Status">
              <select value={status} onChange={(e) => setStatus(e.target.value)} className={FORM_INPUT_CLS}>
                {FLEET_STATUS_OPTIONS.map((o) => (
                  <option key={o.value} value={o.value}>{o.label}</option>
                ))}
              </select>
            </FormField>
            <div className="col-span-2">
              <label className={FORM_LABEL_CLS}>Notes</label>
              <textarea value={notes} onChange={(e) => setNotes(e.target.value)} className={`${FORM_INPUT_CLS} min-h-[80px] resize-y`} placeholder="Additional notes…" rows={3} />
            </div>
          </AccordionSection>
        </div>
      </FleetPanel>
      {duplicates.dialog}
      <RegistrationUpload kind="trailers" open={regBox} onClose={() => setRegBox(false)} onResult={applyRegistration} />
    </>
  );
}

