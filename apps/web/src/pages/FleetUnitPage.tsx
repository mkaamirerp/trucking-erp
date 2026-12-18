/**
 * Fleet — one truck or trailer on its own page (/fleet/trucks/:id, /fleet/trailers/:id). Owner 2026-12-18.
 * Details | Assignment history | Change history. Replaces the inline row editor of the Fleet list.
 * Status is changed ONLY through StatusButton (same control as the list).
 */
import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { getTrailer, getTruck, updateTrailer, updateTruck, type Trailer, type Truck } from "@/api";
import FormField, { FORM_INPUT_CLS, FORM_LABEL_CLS } from "../components/fleet/FormField";
import FleetOwnerPicker from "../components/fleet/FleetOwnerPicker";
import LessorFields from "../components/fleet/LessorFields";
import AssetTypeInput from "../components/fleet/AssetTypeInput";
import DocumentCard from "../components/fleet/DocumentCard";
import FleetHistoryPanel from "../components/fleet/FleetHistoryPanel";
import AssignmentHistory from "../components/fleet/AssignmentHistory";
import OdometerField, { OdometerUnitPicker, type OdometerUnit } from "../components/fleet/OdometerField";
import { AxleConfigSelect, TrailerSizeSelect } from "../components/fleet/TrailerSpecFields";
import { Cells, Sec, SummaryPanel, UnitHeader, VinCopy, type UnitTab } from "../components/fleet/UnitPageParts";
import { useUnsavedWarning } from "../lib/useUnsavedWarning";
import {
  DOOR_OPTIONS,
  FUEL_OPTIONS,
  LESSOR_SECTION_TITLE,
  ODOMETER_LAST_UPDATED_MSG,
  OWNERSHIP_OPTIONS,
  TRAILER_TYPE_OPTIONS,
  TRANSMISSION_OPTIONS,
  lessorFromRecord,
  lessorPayload,
  missingMandatoryOnEdit,
  parseApiFieldErrors,
  showsLessorSection,
  toDateInputValue,
  toDateTimeLocalValue,
  vinWarning,
  type FieldErrors,
  type LessorValues,
} from "../lib/fleetForm";

const STATUS_LINE = "Change the status from the status pill at the top left.";
const asText = (v: unknown) => (v == null ? "" : String(v));
const asCount = (v: unknown) => ((v ?? 0) ? String(v) : "");

/** Loads the unit; shows "Truck not found" for an id that does not exist. */
export default function FleetUnitPage({ kind }: { kind: "truck" | "trailer" }) {
  const { id } = useParams<{ id: string }>();
  const unitId = Number(id);
  const noun = kind === "truck" ? "Truck" : "Trailer";
  const [unit, setUnit] = useState<(Truck | Trailer) | null>(null);
  const [state, setState] = useState<"loading" | "ready" | "missing" | "failed">("loading");

  const load = useCallback(async () => {
    if (!Number.isInteger(unitId) || unitId < 1) { setState("missing"); return; }
    try {
      setUnit(await (kind === "truck" ? getTruck(unitId) : getTrailer(unitId)));
      setState("ready");
    } catch (e) {
      setState((e as { status?: number })?.status === 404 ? "missing" : "failed");
    }
  }, [kind, unitId]);
  useEffect(() => { void load(); }, [load]);

  if (state === "loading") return <p className="text-sm text-[var(--trk-text-muted)]">Loading…</p>;
  if (state !== "ready" || !unit) {
    return (
      <div className="space-y-3">
        <Link to="/fleet" className="text-sm text-[var(--trk-text-muted)] hover:text-[var(--trk-text)]">← Fleet</Link>
        <p role="alert" className="text-sm text-[var(--trk-text)]">{state === "missing" ? `${noun} not found` : `Could not load this ${noun.toLowerCase()}.`}</p>
      </div>
    );
  }
  return kind === "truck"
    ? <TruckPage key={unit.id} truck={unit as Truck} reload={load} />
    : <TrailerPage key={unit.id} trailer={unit as Trailer} reload={load} />;
}

function useUnitPage(dirty: boolean) {
  const nav = useNavigate();
  const { allowLeave } = useUnsavedWarning(dirty);
  const [tab, setTab] = useState<UnitTab>("details");
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const goList = () => nav("/fleet");           // the guard asks first when there are unsaved changes
  const leaveAfterSave = () => { allowLeave(); nav("/fleet"); };
  return { tab, setTab, error, setError, saving, setSaving, goList, leaveAfterSave };
}

function Body({ tab, kind, id, details }: { tab: UnitTab; kind: "truck" | "trailer"; id: number; details: React.ReactNode }) {
  return (
    <>
      <div className={tab === "details" ? "grid flex-1 gap-2 min-[950px]:grid-cols-2 min-[1350px]:grid-cols-3" : "hidden"} style={{ alignItems: "start" }}>{details}</div>
      {tab === "assignment" && <AssignmentHistory kind={kind} id={id} />}
      {tab === "change" && <div className="flex-1 rounded border border-[var(--trk-border)] bg-[var(--trk-bg)] p-4"><FleetHistoryPanel kind={kind} id={id} /></div>}
    </>
  );
}

const Col = ({ children }: { children: React.ReactNode }) => <div className="flex flex-col gap-2">{children}</div>;

function NotesAndStatus({ notes, setNotes }: { notes: string; setNotes: (v: string) => void }) {
  return (
    <Sec title="Status & Notes">
      <p className="text-[13px] text-[var(--trk-text-muted)]">{STATUS_LINE}</p>
      <div>
        <label className={FORM_LABEL_CLS} htmlFor="unit-notes">Notes</label>
        <textarea id="unit-notes" value={notes} onChange={(e) => setNotes(e.target.value)} className={`${FORM_INPUT_CLS} resize-y`} rows={3} />
      </div>
    </Sec>
  );
}

function OwnershipRows({ ownershipType, setOwnershipType, ownerPersonId, setOwnerPersonId, unitNumber, setUnitNumber, year, setYear, fieldErrors }: {
  ownershipType: string; setOwnershipType: (v: string) => void; ownerPersonId: string; setOwnerPersonId: (v: string) => void;
  unitNumber: string; setUnitNumber: (v: string) => void; year: string; setYear: (v: string) => void; fieldErrors: FieldErrors;
}) {
  return (
    <>
      <Cells cols="minmax(0,1fr) 76px 76px">
        <FormField plain label="Ownership type" required error={fieldErrors.ownership_type}>
          <select value={ownershipType} onChange={(e) => setOwnershipType(e.target.value)} className={FORM_INPUT_CLS}>
            <option value="">Select…</option>
            {OWNERSHIP_OPTIONS.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
          </select>
        </FormField>
        <FormField plain label="Unit #" required error={fieldErrors.unit_number}>
          <input value={unitNumber} onChange={(e) => setUnitNumber(e.target.value.toUpperCase())} className={FORM_INPUT_CLS} />
        </FormField>
        <FormField plain label="Year" required error={fieldErrors.year}>
          <input type="number" min={1900} max={2100} value={year} onChange={(e) => setYear(e.target.value)} className={FORM_INPUT_CLS} />
        </FormField>
      </Cells>
      {ownershipType === "owner_operator" && (
        <FormField plain label="Owner" required error={fieldErrors.owner_person_id}>
          <FleetOwnerPicker value={ownerPersonId} onChange={setOwnerPersonId} className={FORM_INPUT_CLS} />
        </FormField>
      )}
    </>
  );
}

function RegistrationSection({ kind, id, v, set, fieldErrors }: {
  kind: "trucks" | "trailers"; id: number; fieldErrors: FieldErrors;
  v: { plateNumber: string; plateRegion: string; registeredOwner: string; plateOwner: string; purchaseDate: string; purchasePrice: string };
  set: { plateNumber: (x: string) => void; plateRegion: (x: string) => void; registeredOwner: (x: string) => void; plateOwner: (x: string) => void; purchaseDate: (x: string) => void; purchasePrice: (x: string) => void };
}) {
  return (
    <Sec title="Registration & Ownership">
      <Cells cols="150px 90px">
        <FormField plain label="Plate #" required error={fieldErrors.plate_number}>
          <input value={v.plateNumber} onChange={(e) => set.plateNumber(e.target.value.toUpperCase())} className={FORM_INPUT_CLS} />
        </FormField>
        <FormField plain label="Plate Region" required error={fieldErrors.plate_region}>
          <input value={v.plateRegion} onChange={(e) => set.plateRegion(e.target.value.toUpperCase())} className={FORM_INPUT_CLS} />
        </FormField>
      </Cells>
      <FormField plain label="Registered owner (vehicle portion)">
        <input value={v.registeredOwner} onChange={(e) => set.registeredOwner(e.target.value)} className={FORM_INPUT_CLS} maxLength={255} />
      </FormField>
      <FormField plain label="Plate owner (plate portion)">
        <input value={v.plateOwner} onChange={(e) => set.plateOwner(e.target.value)} className={FORM_INPUT_CLS} maxLength={255} />
      </FormField>
      <Cells cols="190px 120px">
        <FormField plain label="Purchase Date"><input type="date" value={v.purchaseDate} onChange={(e) => set.purchaseDate(e.target.value)} className={FORM_INPUT_CLS} /></FormField>
        <FormField plain label="Purchase Price ($)"><input type="number" min={0} step={0.01} value={v.purchasePrice} onChange={(e) => set.purchasePrice(e.target.value)} className={FORM_INPUT_CLS} /></FormField>
      </Cells>
      <DocumentCard compact kind={kind} id={id} type="registration" />
    </Sec>
  );
}

function LessorSection({ ownershipType, lessor, setLessor }: { ownershipType: string; lessor: LessorValues; setLessor: (f: (l: LessorValues) => LessorValues) => void }) {
  if (!showsLessorSection(ownershipType)) return null;
  return (
    <Sec title={LESSOR_SECTION_TITLE}>
      <div className="grid grid-cols-2 gap-2"><LessorFields values={lessor} onChange={(k, val) => setLessor((l) => ({ ...l, [k]: val }))} /></div>
    </Sec>
  );
}

function InsuranceSection({ kind, id, v, set }: {
  kind: "trucks" | "trailers"; id: number;
  v: { carrier: string; policy: string; expiry: string }; set: { carrier: (x: string) => void; policy: (x: string) => void; expiry: (x: string) => void };
}) {
  return (
    <Sec title="Insurance">
      <FormField plain label="Insurance Carrier"><input value={v.carrier} onChange={(e) => set.carrier(e.target.value)} className={FORM_INPUT_CLS} /></FormField>
      <Cells cols="minmax(0,1fr) 170px">
        <FormField plain label="Policy #"><input value={v.policy} onChange={(e) => set.policy(e.target.value)} className={FORM_INPUT_CLS} /></FormField>
        <FormField plain label="Expiry"><input type="date" value={v.expiry} onChange={(e) => set.expiry(e.target.value)} className={FORM_INPUT_CLS} /></FormField>
      </Cells>
      <DocumentCard compact kind={kind} id={id} type="insurance" />
    </Sec>
  );
}

function PageFrame({ formId, onSubmit, header, error, summary, children }: {
  formId: string; onSubmit: (e: React.FormEvent) => void; header: React.ReactNode; error: string | null; summary: React.ReactNode; children: React.ReactNode;
}) {
  return (
    <form id={formId} onSubmit={onSubmit} className="flex flex-col gap-2" noValidate>
      {header}
      {error && <div role="alert" className="text-sm text-red-400">{error}</div>}
      <div className="flex flex-col items-stretch gap-2 md:flex-row md:items-start">
        {summary}
        <div className="flex min-w-0 flex-1 flex-col">{children}</div>
      </div>
    </form>
  );
}

// ───────────────────────────── Truck ─────────────────────────────

function TruckPage({ truck, reload }: { truck: Truck; reload: () => Promise<void> }) {
  const t = truck as Record<string, unknown>;
  const [unitNumber, setUnitNumber] = useState(asText(truck.unit_number));
  const [ownerPersonId, setOwnerPersonId] = useState(asText(t.owner_person_id));
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({});
  const [vin, setVin] = useState(asText(truck.vin));
  const [year, setYear] = useState(truck.year != null ? String(truck.year) : "");
  const [make, setMake] = useState(asText(truck.make));
  const [model, setModel] = useState(asText(truck.model));
  const [color, setColor] = useState(asText(t.color));
  const [plateNumber, setPlateNumber] = useState(asText(truck.plate_number));
  const [plateRegion, setPlateRegion] = useState(asText(t.plate_region));
  const [registeredOwner, setRegisteredOwner] = useState(asText(t.registered_owner_name));
  const [plateOwner, setPlateOwner] = useState(asText(t.plate_owner_name));
  const [lessor, setLessor] = useState<LessorValues>(lessorFromRecord(t));
  const [assetType, setAssetType] = useState(asText(t.asset_type));
  const [ownershipType, setOwnershipType] = useState(asText(truck.ownership_type ?? "company"));
  const [purchaseDate, setPurchaseDate] = useState(toDateInputValue(asText(t.purchase_date)));
  const [purchasePrice, setPurchasePrice] = useState(asCount(t.purchase_price));
  const [engineMake, setEngineMake] = useState(asText(t.engine_make));
  const [engineModel, setEngineModel] = useState(asText(t.engine_model));
  const [engineSerial, setEngineSerial] = useState(asText(t.engine_serial));
  const [horsepower, setHorsepower] = useState(asCount(t.horsepower));
  const [fuelType, setFuelType] = useState(asText(t.fuel_type));
  const [transmission, setTransmission] = useState(asText(t.transmission));
  const [numAxles, setNumAxles] = useState(asCount(t.num_axles));
  const [gvwrLbs, setGvwrLbs] = useState(asCount(t.gvwr_lbs));
  const [odometerAtPurchase, setOdometerAtPurchase] = useState(asCount(t.odometer_at_purchase));
  const [currentOdometer, setCurrentOdometer] = useState(t.current_odometer != null ? String(t.current_odometer) : "");
  const [odoUnit, setOdoUnit] = useState<OdometerUnit>("km");
  const [odometerLastUpdated, setOdometerLastUpdated] = useState(toDateTimeLocalValue(asText(t.odometer_last_updated)));
  const [insuranceCarrier, setInsuranceCarrier] = useState(asText(t.insurance_carrier));
  const [insurancePolicyNumber, setInsurancePolicyNumber] = useState(asText(t.insurance_policy_number));
  const [insuranceExpiry, setInsuranceExpiry] = useState(toDateInputValue(asText(t.insurance_expiry)));
  const [notes, setNotes] = useState(asText(t.notes));

  const form = { unitNumber, ownerPersonId, vin, year, make, model, color, plateNumber, plateRegion, registeredOwner, plateOwner, lessor, assetType, ownershipType, purchaseDate, purchasePrice, engineMake, engineModel, engineSerial, horsepower, fuelType, transmission, numAxles, gvwrLbs, odometerAtPurchase, currentOdometer, odometerLastUpdated, insuranceCarrier, insurancePolicyNumber, insuranceExpiry, notes };
  const first = useRef(JSON.stringify(form));
  const dirty = JSON.stringify(form) !== first.current;
  const page = useUnitPage(dirty);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    page.setError(null);
    const errs: FieldErrors = missingMandatoryOnEdit({ ownership_type: ownershipType, unit_number: unitNumber, vin, plate_number: plateNumber, plate_region: plateRegion, year, make }, truck as Record<string, unknown>);
    if (ownershipType === "owner_operator" && !ownerPersonId) errs.owner_person_id = "Pick the owner for an owner-operator unit";
    if (odometerLastUpdated && !currentOdometer.trim()) errs.odometer_last_updated = ODOMETER_LAST_UPDATED_MSG;
    setFieldErrors(errs);
    if (Object.keys(errs).length) { page.setError("Please fix the highlighted fields"); return; }
    page.setSaving(true);
    try {
      await updateTruck(truck.id, {
        unit_number: unitNumber.trim(),
        vin: vin.trim().toUpperCase(),
        year: year ? parseInt(year, 10) : undefined,
        make: make.trim() || undefined,
        model: model.trim() || undefined,
        color: color.trim() || undefined,
        plate_number: plateNumber.trim() || undefined,
        plate_region: plateRegion.trim() || undefined,
        registered_owner_name: registeredOwner.trim() || null,
        plate_owner_name: plateOwner.trim() || null,
        asset_type: assetType.trim() || null,
        ...lessorPayload(lessor, null),
        // Send ownership/owner only when changed, so unrelated edits to older units are never blocked.
        ...(ownershipType !== String(truck.ownership_type ?? "") || ownerPersonId !== asText(t.owner_person_id)
          ? { ownership_type: ownershipType, owner_person_id: ownershipType === "owner_operator" ? Number(ownerPersonId) : null }
          : {}),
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
        odometer_last_updated: odometerLastUpdated ? (odometerLastUpdated.length === 16 ? `${odometerLastUpdated}:00` : odometerLastUpdated) : undefined,
        insurance_carrier: insuranceCarrier.trim() || undefined,
        insurance_policy_number: insurancePolicyNumber.trim() || undefined,
        insurance_expiry: insuranceExpiry || undefined,
        notes: notes.trim() || undefined,
      });
      page.leaveAfterSave();
    } catch (err: unknown) {
      const parsed = parseApiFieldErrors(err, "Failed to update truck");
      setFieldErrors(parsed.fields);
      page.setError(parsed.general ?? (Object.keys(parsed.fields).length ? "Please fix the highlighted fields" : "Failed to update truck"));
    } finally {
      page.setSaving(false);
    }
  };

  return (
    <PageFrame
      formId="truck-page-form" onSubmit={submit} error={page.error}
      header={<UnitHeader title={`Edit Truck — ${truck.unit_number}`} tab={page.tab} onTab={page.setTab} onBack={page.goList} onCancel={page.goList} saving={page.saving} formId="truck-page-form" />}
      summary={<SummaryPanel kind="trucks" unit={truck} typeLabel="Asset type" typeValue={asText(t.asset_type)} onStatusChanged={() => void reload()} />}
    >
      <Body tab={page.tab} kind="truck" id={truck.id} details={<>
        <Col>
          <Sec title="Basic Info">
            <OwnershipRows {...{ ownershipType, setOwnershipType, ownerPersonId, setOwnerPersonId, unitNumber, setUnitNumber, year, setYear, fieldErrors }} />
            <Cells cols="minmax(0,1fr) 100px">
              <VinCopy value={vin}>
                <FormField plain label="VIN" required error={fieldErrors.vin} warning={vinWarning(vin)}>
                  <input value={vin} onChange={(e) => setVin(e.target.value.toUpperCase())} className={`${FORM_INPUT_CLS} pr-10`} />
                </FormField>
              </VinCopy>
              <FormField plain label="Color"><input value={color} onChange={(e) => setColor(e.target.value)} className={FORM_INPUT_CLS} /></FormField>
            </Cells>
            <Cells cols="repeat(3,minmax(0,1fr))">
              <FormField plain label="Make" required error={fieldErrors.make}><input value={make} onChange={(e) => setMake(e.target.value)} className={FORM_INPUT_CLS} /></FormField>
              <FormField plain label="Model"><input value={model} onChange={(e) => setModel(e.target.value)} className={FORM_INPUT_CLS} /></FormField>
              <FormField plain label="Asset type"><AssetTypeInput value={assetType} onChange={setAssetType} /></FormField>
            </Cells>
          </Sec>
          <Sec title="Powertrain & Specs">
            <Cells cols="repeat(2,minmax(0,1fr))">
              <FormField plain label="Engine Make"><input value={engineMake} onChange={(e) => setEngineMake(e.target.value)} className={FORM_INPUT_CLS} /></FormField>
              <FormField plain label="Engine Model"><input value={engineModel} onChange={(e) => setEngineModel(e.target.value)} className={FORM_INPUT_CLS} /></FormField>
            </Cells>
            <Cells cols="minmax(0,1fr) 90px 110px">
              <FormField plain label="Engine Serial"><input value={engineSerial} onChange={(e) => setEngineSerial(e.target.value)} className={FORM_INPUT_CLS} /></FormField>
              <FormField plain label="Horsepower"><input type="number" min={1} value={horsepower} onChange={(e) => setHorsepower(e.target.value)} className={FORM_INPUT_CLS} /></FormField>
              <FormField plain label="GVWR (lbs)"><input type="number" min={1} value={gvwrLbs} onChange={(e) => setGvwrLbs(e.target.value)} className={FORM_INPUT_CLS} /></FormField>
            </Cells>
            <Cells cols="minmax(0,1fr) minmax(0,1fr) 80px">
              <FormField plain label="Fuel Type">
                <select value={fuelType} onChange={(e) => setFuelType(e.target.value)} className={FORM_INPUT_CLS}>
                  <option value="">—</option>
                  {FUEL_OPTIONS.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
                </select>
              </FormField>
              <FormField plain label="Transmission">
                <select value={transmission} onChange={(e) => setTransmission(e.target.value)} className={FORM_INPUT_CLS}>
                  <option value="">—</option>
                  {TRANSMISSION_OPTIONS.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
                </select>
              </FormField>
              <FormField plain label="Num Axles"><input type="number" min={1} value={numAxles} onChange={(e) => setNumAxles(e.target.value)} className={FORM_INPUT_CLS} /></FormField>
            </Cells>
          </Sec>
        </Col>
        <Col>
          <RegistrationSection kind="trucks" id={truck.id} fieldErrors={fieldErrors}
            v={{ plateNumber, plateRegion, registeredOwner, plateOwner, purchaseDate, purchasePrice }}
            set={{ plateNumber: setPlateNumber, plateRegion: setPlateRegion, registeredOwner: setRegisteredOwner, plateOwner: setPlateOwner, purchaseDate: setPurchaseDate, purchasePrice: setPurchasePrice }} />
          {/* ELD (owner 2026-12-18, NOT built): later Current Odometer and Last Updated come from the ELD; Odometer at Purchase stays manual. */}
          <Sec title="Odometer" aside={<OdometerUnitPicker plain unit={odoUnit} onChange={setOdoUnit} />}>
            <Cells cols="repeat(2,minmax(0,1fr))">
              <OdometerField plain label="Odometer at Purchase" unit={odoUnit} km={odometerAtPurchase} onKm={setOdometerAtPurchase} />
              <OdometerField plain label="Current Odometer" unit={odoUnit} km={currentOdometer} onKm={(val) => { setCurrentOdometer(val); if (!val.trim()) setOdometerLastUpdated(""); }} />
            </Cells>
            <Cells cols="220px">
              <FormField plain label="Odometer Last Updated" error={fieldErrors.odometer_last_updated}>
                <input type="datetime-local" value={odometerLastUpdated} onChange={(e) => setOdometerLastUpdated(e.target.value)} className={FORM_INPUT_CLS} />
              </FormField>
            </Cells>
            <p className="text-xs text-[var(--trk-text-muted)]">Manual for now. Later, Current Odometer and Last Updated will come from the ELD.</p>
          </Sec>
        </Col>
        <Col>
          <LessorSection ownershipType={ownershipType} lessor={lessor} setLessor={setLessor} />
          <InsuranceSection kind="trucks" id={truck.id} v={{ carrier: insuranceCarrier, policy: insurancePolicyNumber, expiry: insuranceExpiry }}
            set={{ carrier: setInsuranceCarrier, policy: setInsurancePolicyNumber, expiry: setInsuranceExpiry }} />
          <NotesAndStatus notes={notes} setNotes={setNotes} />
        </Col>
      </>} />
    </PageFrame>
  );
}

// ───────────────────────────── Trailer ─────────────────────────────
// Same layout. Trailer choices (owner 2026-12-18 item 6): no Color / Asset type / Powertrain / Odometer (trailers have none);
// "Trailer Specs" sits under Basic Info in column 1; "Reefer Info" (reefer only) sits under Registration in column 2;
// the left panel shows Trailer type where the truck shows Asset type; VIN is optional on trailers.

function TrailerPage({ trailer, reload }: { trailer: Trailer; reload: () => Promise<void> }) {
  const t = trailer as Record<string, unknown>;
  const [unitNumber, setUnitNumber] = useState(asText(trailer.unit_number));
  const [ownerPersonId, setOwnerPersonId] = useState(asText(t.owner_person_id));
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({});
  const [vin, setVin] = useState(asText(trailer.vin));
  const [year, setYear] = useState(trailer.year != null ? String(trailer.year) : "");
  const [make, setMake] = useState(asText(trailer.make));
  const [model, setModel] = useState(asText(trailer.model));
  const [plateNumber, setPlateNumber] = useState(asText(trailer.plate_number));
  const [plateRegion, setPlateRegion] = useState(asText(t.plate_region));
  const [registeredOwner, setRegisteredOwner] = useState(asText(t.registered_owner_name));
  const [plateOwner, setPlateOwner] = useState(asText(t.plate_owner_name));
  const [lessor, setLessor] = useState<LessorValues>(lessorFromRecord(t));
  const [ownershipType, setOwnershipType] = useState(asText(trailer.ownership_type ?? "company"));
  const [purchaseDate, setPurchaseDate] = useState(toDateInputValue(asText(t.purchase_date)));
  const [purchasePrice, setPurchasePrice] = useState(asCount(t.purchase_price));
  const [trailerType, setTrailerType] = useState(asText(trailer.trailer_type ?? "dry_van"));
  const [lengthFt, setLengthFt] = useState(asCount(t.length_ft));
  const [numAxles, setNumAxles] = useState(asCount(t.num_axles));
  const [gvwrLbs, setGvwrLbs] = useState(asCount(t.gvwr_lbs));
  const [doorType, setDoorType] = useState(asText(t.door_type));
  const [reeferMake, setReeferMake] = useState(asText(t.reefer_make));
  const [reeferModel, setReeferModel] = useState(asText(t.reefer_model));
  const [reeferSerial, setReeferSerial] = useState(asText(t.reefer_serial));
  const [insuranceCarrier, setInsuranceCarrier] = useState(asText(t.insurance_carrier));
  const [insurancePolicyNumber, setInsurancePolicyNumber] = useState(asText(t.insurance_policy_number));
  const [insuranceExpiry, setInsuranceExpiry] = useState(toDateInputValue(asText(t.insurance_expiry)));
  const [notes, setNotes] = useState(asText(t.notes));
  const isReefer = trailerType === "reefer";

  const form = { unitNumber, ownerPersonId, vin, year, make, model, plateNumber, plateRegion, registeredOwner, plateOwner, lessor, ownershipType, purchaseDate, purchasePrice, trailerType, lengthFt, numAxles, gvwrLbs, doorType, reeferMake, reeferModel, reeferSerial, insuranceCarrier, insurancePolicyNumber, insuranceExpiry, notes };
  const first = useRef(JSON.stringify(form));
  const dirty = JSON.stringify(form) !== first.current;
  const page = useUnitPage(dirty);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    page.setError(null);
    const errs: FieldErrors = missingMandatoryOnEdit({ ownership_type: ownershipType, unit_number: unitNumber, vin, plate_number: plateNumber, plate_region: plateRegion, year, make }, trailer as Record<string, unknown>);
    if (ownershipType === "owner_operator" && !ownerPersonId) errs.owner_person_id = "Pick the owner for an owner-operator unit";
    setFieldErrors(errs);
    if (Object.keys(errs).length) { page.setError("Please fix the highlighted fields"); return; }
    page.setSaving(true);
    try {
      const payload: Parameters<typeof updateTrailer>[1] = {
        unit_number: unitNumber.trim(),
        vin: vin.trim() || undefined,
        year: year ? parseInt(year, 10) : undefined,
        make: make.trim() || undefined,
        model: model.trim() || undefined,
        plate_number: plateNumber.trim() || undefined,
        plate_region: plateRegion.trim() || undefined,
        registered_owner_name: registeredOwner.trim() || null,
        plate_owner_name: plateOwner.trim() || null,
        ...lessorPayload(lessor, null),
        ...(ownershipType !== String(trailer.ownership_type ?? "") || ownerPersonId !== asText(t.owner_person_id)
          ? { ownership_type: ownershipType, owner_person_id: ownershipType === "owner_operator" ? Number(ownerPersonId) : null }
          : {}),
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
        notes: notes.trim() || undefined,
      };
      if (isReefer) {
        payload.reefer_make = reeferMake.trim() || undefined;
        payload.reefer_model = reeferModel.trim() || undefined;
        payload.reefer_serial = reeferSerial.trim() || undefined;
      } else {
        payload.reefer_make = null;
        payload.reefer_model = null;
        payload.reefer_serial = null;
      }
      await updateTrailer(trailer.id, payload);
      page.leaveAfterSave();
    } catch (err: unknown) {
      const parsed = parseApiFieldErrors(err, "Failed to update trailer");
      setFieldErrors(parsed.fields);
      page.setError(parsed.general ?? (Object.keys(parsed.fields).length ? "Please fix the highlighted fields" : "Failed to update trailer"));
    } finally {
      page.setSaving(false);
    }
  };

  return (
    <PageFrame
      formId="trailer-page-form" onSubmit={submit} error={page.error}
      header={<UnitHeader title={`Edit Trailer — ${trailer.unit_number}`} tab={page.tab} onTab={page.setTab} onBack={page.goList} onCancel={page.goList} saving={page.saving} formId="trailer-page-form" />}
      summary={<SummaryPanel kind="trailers" unit={trailer} typeLabel="Trailer type" typeValue={asText(trailer.trailer_type)} onStatusChanged={() => void reload()} />}
    >
      <Body tab={page.tab} kind="trailer" id={trailer.id} details={<>
        <Col>
          <Sec title="Basic Info">
            <OwnershipRows {...{ ownershipType, setOwnershipType, ownerPersonId, setOwnerPersonId, unitNumber, setUnitNumber, year, setYear, fieldErrors }} />
            <FormField plain label="VIN" error={fieldErrors.vin} warning={vinWarning(vin)}>
              <VinCopy value={vin}><input value={vin} onChange={(e) => setVin(e.target.value.toUpperCase())} className={`${FORM_INPUT_CLS} pr-10`} /></VinCopy>
            </FormField>
            <Cells cols="repeat(2,minmax(0,1fr))">
              <FormField plain label="Make" required error={fieldErrors.make}><input value={make} onChange={(e) => setMake(e.target.value)} className={FORM_INPUT_CLS} /></FormField>
              <FormField plain label="Model"><input value={model} onChange={(e) => setModel(e.target.value)} className={FORM_INPUT_CLS} /></FormField>
            </Cells>
          </Sec>
          <Sec title="Trailer Specs">
            <Cells cols="repeat(2,minmax(0,1fr))">
              <FormField plain label="Trailer Type">
                <select value={trailerType} onChange={(e) => setTrailerType(e.target.value)} className={FORM_INPUT_CLS}>
                  {TRAILER_TYPE_OPTIONS.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
                </select>
              </FormField>
              <FormField plain label="Size"><TrailerSizeSelect value={lengthFt} onChange={setLengthFt} /></FormField>
            </Cells>
            <Cells cols="repeat(3,minmax(0,1fr))">
              <FormField plain label="Axle configuration"><AxleConfigSelect value={numAxles} onChange={setNumAxles} /></FormField>
              <FormField plain label="GVWR (lbs)"><input type="number" min={1} value={gvwrLbs} onChange={(e) => setGvwrLbs(e.target.value)} className={FORM_INPUT_CLS} /></FormField>
              <FormField plain label="Door Type">
                <select value={doorType} onChange={(e) => setDoorType(e.target.value)} className={FORM_INPUT_CLS}>
                  <option value="">—</option>
                  {DOOR_OPTIONS.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
                </select>
              </FormField>
            </Cells>
          </Sec>
        </Col>
        <Col>
          <RegistrationSection kind="trailers" id={trailer.id} fieldErrors={fieldErrors}
            v={{ plateNumber, plateRegion, registeredOwner, plateOwner, purchaseDate, purchasePrice }}
            set={{ plateNumber: setPlateNumber, plateRegion: setPlateRegion, registeredOwner: setRegisteredOwner, plateOwner: setPlateOwner, purchaseDate: setPurchaseDate, purchasePrice: setPurchasePrice }} />
          {isReefer && (
            <Sec title="Reefer Info">
              <Cells cols="repeat(3,minmax(0,1fr))">
                <FormField plain label="Reefer Make"><input value={reeferMake} onChange={(e) => setReeferMake(e.target.value)} className={FORM_INPUT_CLS} /></FormField>
                <FormField plain label="Reefer Model"><input value={reeferModel} onChange={(e) => setReeferModel(e.target.value)} className={FORM_INPUT_CLS} /></FormField>
                <FormField plain label="Reefer Serial"><input value={reeferSerial} onChange={(e) => setReeferSerial(e.target.value)} className={FORM_INPUT_CLS} /></FormField>
              </Cells>
            </Sec>
          )}
        </Col>
        <Col>
          <LessorSection ownershipType={ownershipType} lessor={lessor} setLessor={setLessor} />
          <InsuranceSection kind="trailers" id={trailer.id} v={{ carrier: insuranceCarrier, policy: insurancePolicyNumber, expiry: insuranceExpiry }}
            set={{ carrier: setInsuranceCarrier, policy: setInsurancePolicyNumber, expiry: setInsuranceExpiry }} />
          <NotesAndStatus notes={notes} setNotes={setNotes} />
        </Col>
      </>} />
    </PageFrame>
  );
}
