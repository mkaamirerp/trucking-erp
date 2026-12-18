/**
 * Fleet — one truck or trailer on its own page (owner 2026-12-18):
 *   /fleet/trucks/:id   /fleet/trailers/:id   edit: header bar, Details | Assignment history | Change history
 *   /fleet/trucks/new   /fleet/trailers/new   add: the same form, empty, with "Upload registration"
 * One form for add and edit (the old side drawer and the inline row editor are gone).
 * Status is changed ONLY through StatusButton (same control as the list).
 */
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import {
  attachDocumentFromApplication,
  createTrailer,
  createTruck,
  getTrailer,
  getTruck,
  listApplicationEquipment,
  listFleetPermits,
  saveFleetPermits,
  updateTrailer,
  updateTruck,
  uploadFleetFile,
  uploadRegistrationDocument,
  type ApplicationEquipment,
  type FleetPermit,
  type RegistrationKind,
  type RegistrationReadResult,
  type Trailer,
  type Truck,
} from "@/api";
import FormField, { FORM_INPUT_CLS, FORM_LABEL_CLS } from "../components/fleet/FormField";
import FleetOwnerPicker from "../components/fleet/FleetOwnerPicker";
import LessorFields from "../components/fleet/LessorFields";
import AssetTypeInput from "../components/fleet/AssetTypeInput";
import DocumentCard from "../components/fleet/DocumentCard";
import FleetHistoryPanel from "../components/fleet/FleetHistoryPanel";
import AssignmentHistory from "../components/fleet/AssignmentHistory";
import OptionalFile from "../components/fleet/OptionalFile";
import PermitsCard, { newPermitKey, type PermitDraft } from "../components/fleet/PermitsCard";
import RegistrationNotice from "../components/fleet/RegistrationNotice";
import RegistrationUpload from "../components/fleet/RegistrationUpload";
import OdometerField, { OdometerUnitPicker, type OdometerUnit } from "../components/fleet/OdometerField";
import { AxleConfigSelect, TrailerSizeSelect } from "../components/fleet/TrailerSpecFields";
import { useDuplicateCheck } from "../components/fleet/useDuplicateCheck";
import { Cells, Sec, UnitHeader, UnitHeaderBar, VinCopy, type UnitTab } from "../components/fleet/UnitPageParts";
import { useUnsavedWarning } from "../lib/useUnsavedWarning";
import { expiryAlerts } from "../lib/fleetExpiry";
import {
  DOOR_OPTIONS,
  FIELD_CHECK_LABELS,
  FLEET_STATUS_OPTIONS,
  FUEL_OPTIONS,
  LESSOR_SECTION_TITLE,
  ODOMETER_LAST_UPDATED_MSG,
  OWNERSHIP_OPTIONS,
  STARTING_PERMIT_TYPES,
  TRAILER_TYPE_OPTIONS,
  TRANSMISSION_OPTIONS,
  emptyLessor,
  fieldsToCheck,
  fillOnlyEmpty,
  joinWarnings,
  lessorFromRecord,
  lessorPayload,
  missingMandatory,
  missingMandatoryOnEdit,
  parseApiFieldErrors,
  showsLessorSection,
  toDateInputValue,
  toDateTimeLocalValue,
  vinWarning,
  warningsByField,
  type FieldErrors,
  type LessorValues,
} from "../lib/fleetForm";

const STATUS_LINE = "Change the status from the status pill at the top left.";
const asText = (v: unknown) => (v == null ? "" : String(v));
const asCount = (v: unknown) => ((v ?? 0) ? String(v) : "");

type Kind = "truck" | "trailer";
const PLURAL: Record<Kind, RegistrationKind> = { truck: "trucks", trailer: "trailers" };

// ───────────────────────────── route ─────────────────────────────

export default function FleetUnitPage({ kind, isNew = false }: { kind: Kind; isNew?: boolean }) {
  const { id } = useParams<{ id: string }>();
  const unitId = Number(id);
  const noun = kind === "truck" ? "Truck" : "Trailer";
  const [unit, setUnit] = useState<(Truck | Trailer) | null>(null);
  const [permits, setPermits] = useState<FleetPermit[]>([]);
  const [state, setState] = useState<"loading" | "ready" | "missing" | "failed">(isNew ? "ready" : "loading");

  const load = useCallback(async () => {
    if (isNew) return;
    if (!Number.isInteger(unitId) || unitId < 1) { setState("missing"); return; }
    try {
      const u = await (kind === "truck" ? getTruck(unitId) : getTrailer(unitId));
      // Permits are a separate request; a failure there never hides the unit.
      const p = await listFleetPermits(PLURAL[kind], unitId).catch(() => null);
      setUnit(u);
      setPermits((prev) => (p ?? (unit && unit.id === u.id ? prev : [])));
      setState("ready");
    } catch (e) {
      setState((e as { status?: number })?.status === 404 ? "missing" : "failed");
    }
  }, [isNew, kind, unitId]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { void load(); }, [load]);

  if (state === "loading") return <p className="text-sm text-[var(--trk-text-muted)]">Loading…</p>;
  if (state !== "ready" || (!isNew && !unit)) {
    return (
      <div className="space-y-3">
        <Link to="/fleet" className="text-sm text-[var(--trk-text-muted)] hover:text-[var(--trk-text)]">← Fleet</Link>
        <p role="alert" className="text-sm text-[var(--trk-text)]">{state === "missing" ? `${noun} not found` : `Could not load this ${noun.toLowerCase()}.`}</p>
      </div>
    );
  }
  return kind === "truck"
    ? <TruckPage key={unit?.id ?? "new"} truck={unit as Truck | undefined} permits={permits} reload={load} />
    : <TrailerPage key={unit?.id ?? "new"} trailer={unit as Trailer | undefined} permits={permits} reload={load} />;
}

// ───────────────────────────── shared page logic ─────────────────────────────

function useUnitPage(dirty: boolean) {
  const nav = useNavigate();
  const { allowLeave } = useUnsavedWarning(dirty);
  const [tab, setTab] = useState<UnitTab>("details");
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const goList = () => nav("/fleet");           // the guard asks first when there are unsaved changes
  const leaveNow = () => { allowLeave(); nav("/fleet"); };
  return { tab, setTab, error, setError, saving, setSaving, goList, leaveAfterSave: leaveNow, leaveNow };
}

function initialPermitRows(kind: Kind, permits: FleetPermit[] | null): PermitDraft[] {
  if (permits && permits.length) {
    return permits.map((p) => ({ key: newPermitKey(), id: p.id, type: p.permit_type, expiry: p.expiry_date ?? "", hasFile: p.has_file, file: null, starting: p.starting }));
  }
  return STARTING_PERMIT_TYPES[PLURAL[kind]].map((t) => ({ key: newPermitKey(), type: t, expiry: "", hasFile: false, file: null, starting: true }));
}

const permitSnapshot = (rows: PermitDraft[]) => rows.map((r) => [r.type, r.expiry, r.file?.name ?? ""]);

/** Saves the permit dates (and any files picked for rows that had no id yet). Returns what could not be done. */
async function persistPermits(kind: Kind, unitId: number, rows: PermitDraft[], initial: PermitDraft[]): Promise<string[]> {
  const same = (r: PermitDraft) => initial.find((i) => i.type.toLowerCase() === r.type.toLowerCase());
  const changed = rows.some((r) => r.file) || rows.length !== initial.length || rows.some((r) => same(r)?.expiry !== r.expiry);
  if (!changed) return [];
  const failed: string[] = [];
  const saved = await saveFleetPermits(PLURAL[kind], unitId, rows.map((r) => ({ permit_type: r.type, expiry_date: r.expiry || null })));
  for (const r of rows) {
    if (!r.file) continue;
    const pid = saved.find((p) => p.permit_type.toLowerCase() === r.type.toLowerCase())?.id;
    if (!pid) { failed.push(r.type); continue; }
    await uploadFleetFile(PLURAL[kind], unitId, `permit_${pid}`, r.file).catch(() => failed.push(r.type));
  }
  return failed;
}

type RegState = { check: string[]; warn: Record<string, string>; vinFilled: boolean };
const noReg: RegState = { check: [], warn: {}, vinFilled: false };

function Body({ tab, kind, id, details }: { tab: UnitTab; kind: Kind; id?: number; details: React.ReactNode }) {
  return (
    <>
      <div className={tab === "details" ? "grid flex-1 gap-2 min-[950px]:grid-cols-2 min-[1350px]:grid-cols-3" : "hidden"} style={{ alignItems: "start" }}>{details}</div>
      {id && tab === "assignment" && <AssignmentHistory kind={kind} id={id} />}
      {id && tab === "change" && <div className="flex-1 rounded border border-[var(--trk-border)] bg-[var(--trk-bg)] p-4"><FleetHistoryPanel kind={kind} id={id} /></div>}
    </>
  );
}

const Col = ({ children }: { children: React.ReactNode }) => <div className="flex flex-col gap-2">{children}</div>;

function NotesAndStatus({ isNew, status, setStatus, notes, setNotes }: { isNew: boolean; status: string; setStatus: (v: string) => void; notes: string; setNotes: (v: string) => void }) {
  return (
    <Sec title="Status & Notes">
      {isNew ? (
        <FormField plain label="Status">
          <select value={status} onChange={(e) => setStatus(e.target.value)} className={FORM_INPUT_CLS}>
            {FLEET_STATUS_OPTIONS.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
          </select>
        </FormField>
      ) : (
        <p className="text-[13px] text-[var(--trk-text-muted)]">{STATUS_LINE}</p>
      )}
      <div>
        <label className={FORM_LABEL_CLS} htmlFor="unit-notes">Notes</label>
        <textarea id="unit-notes" value={notes} onChange={(e) => setNotes(e.target.value)} className={`${FORM_INPUT_CLS} resize-y`} rows={2} placeholder={isNew ? "Additional notes…" : undefined} />
      </div>
    </Sec>
  );
}

function OwnershipRows({ ownershipType, setOwnershipType, ownerPersonId, setOwnerPersonId, unitNumber, setUnitNumber, year, setYear, fieldErrors, reg, unitPh }: {
  ownershipType: string; setOwnershipType: (v: string) => void; ownerPersonId: string; setOwnerPersonId: (v: string) => void;
  unitNumber: string; setUnitNumber: (v: string) => void; year: string; setYear: (v: string) => void; fieldErrors: FieldErrors; reg: RegState; unitPh: string;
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
          <input value={unitNumber} onChange={(e) => setUnitNumber(e.target.value.toUpperCase())} className={FORM_INPUT_CLS} placeholder={unitPh} />
        </FormField>
        <FormField plain label="Year" required error={fieldErrors.year} check={reg.check.includes("year")} warning={reg.warn.year}>
          <input type="number" min={1900} max={2100} value={year} onChange={(e) => setYear(e.target.value)} className={FORM_INPUT_CLS} placeholder="2024" />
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

function RegistrationSection({ kind, id, v, set, fieldErrors, reg, fileSlot, platePh, onDup }: {
  kind: RegistrationKind; id?: number; fieldErrors: FieldErrors; reg: RegState; fileSlot: React.ReactNode; platePh: string; onDup: () => void;
  v: { plateNumber: string; plateRegion: string; registeredOwner: string; plateOwner: string; purchaseDate: string; purchasePrice: string };
  set: { plateNumber: (x: string) => void; plateRegion: (x: string) => void; registeredOwner: (x: string) => void; plateOwner: (x: string) => void; purchaseDate: (x: string) => void; purchasePrice: (x: string) => void };
}) {
  return (
    <Sec title="Registration & Ownership">
      <Cells cols="150px 90px">
        <FormField plain label="Plate #" required error={fieldErrors.plate_number} check={reg.check.includes("plate_number")}>
          <input value={v.plateNumber} onChange={(e) => set.plateNumber(e.target.value.toUpperCase())} onBlur={onDup} className={FORM_INPUT_CLS} placeholder="ABC 1234" />
        </FormField>
        <FormField plain label="Plate Region" required error={fieldErrors.plate_region} check={reg.check.includes("plate_region")}>
          <input value={v.plateRegion} onChange={(e) => set.plateRegion(e.target.value.toUpperCase())} className={FORM_INPUT_CLS} placeholder="ON" />
        </FormField>
      </Cells>
      <FormField plain label="Registered owner (vehicle portion)" check={reg.check.includes("registered_owner_name")}>
        <input value={v.registeredOwner} onChange={(e) => set.registeredOwner(e.target.value)} className={FORM_INPUT_CLS} maxLength={255} />
      </FormField>
      <FormField plain label="Plate owner (plate portion)" check={reg.check.includes("plate_owner_name")}>
        <input value={v.plateOwner} onChange={(e) => set.plateOwner(e.target.value)} className={FORM_INPUT_CLS} maxLength={255} />
      </FormField>
      <Cells cols="190px 120px">
        <FormField plain label="Purchase Date"><input type="date" value={v.purchaseDate} onChange={(e) => set.purchaseDate(e.target.value)} className={FORM_INPUT_CLS} /></FormField>
        <FormField plain label="Purchase Price ($)"><input type="number" min={0} step={0.01} value={v.purchasePrice} onChange={(e) => set.purchasePrice(e.target.value)} className={FORM_INPUT_CLS} placeholder={platePh} /></FormField>
      </Cells>
      {id ? <DocumentCard compact kind={kind} id={id} type="registration" /> : fileSlot}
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

function InsuranceSection({ kind, id, v, set, fileSlot }: {
  kind: RegistrationKind; id?: number; fileSlot: React.ReactNode;
  v: { carrier: string; policy: string; expiry: string }; set: { carrier: (x: string) => void; policy: (x: string) => void; expiry: (x: string) => void };
}) {
  return (
    <Sec title="Insurance">
      <FormField plain label="Insurance Carrier"><input value={v.carrier} onChange={(e) => set.carrier(e.target.value)} className={FORM_INPUT_CLS} placeholder="Progressive" /></FormField>
      <Cells cols="minmax(0,1fr) 170px">
        <FormField plain label="Policy #"><input value={v.policy} onChange={(e) => set.policy(e.target.value)} className={FORM_INPUT_CLS} placeholder="POL-12345" /></FormField>
        <FormField plain label="Expiry"><input type="date" value={v.expiry} onChange={(e) => set.expiry(e.target.value)} className={FORM_INPUT_CLS} /></FormField>
      </Cells>
      {id ? <DocumentCard compact kind={kind} id={id} type="insurance" /> : fileSlot}
    </Sec>
  );
}

function PageFrame({ formId, onSubmit, header, bar, error, children }: {
  formId: string; onSubmit: (e: React.FormEvent) => void; header: React.ReactNode; bar: React.ReactNode; error: string | null; children: React.ReactNode;
}) {
  return (
    <form id={formId} onSubmit={onSubmit} className="flex flex-col gap-2" noValidate>
      {header}
      {bar}
      {error && <div role="alert" className="text-sm text-red-400">{error}</div>}
      <div className="flex min-w-0 flex-1 flex-col">{children}</div>
    </form>
  );
}

function ApplicationPrefill({ options, onPick }: { options: ApplicationEquipment[]; onPick: (applicationId: string) => void }) {
  if (!options.length) return null;
  return (
    <div className="rounded border border-[var(--trk-border)] p-3 text-sm" data-testid="application-equipment-prefill">
      <label className="block text-xs text-[var(--trk-text-muted)] mb-1">Start from an approved owner-operator application (fills empty fields only; mileage converted to km)</label>
      <select className={FORM_INPUT_CLS} defaultValue="" onChange={(e) => onPick(e.target.value)} aria-label="Prefill from owner-operator application">
        <option value="">Choose an application…</option>
        {options.map((x) => (
          <option key={x.application_id} value={x.application_id}>
            {x.first_name} {x.last_name} · {[x.truck.year, x.truck.make, x.truck.model].filter(Boolean).join(" ")}
          </option>
        ))}
      </select>
    </div>
  );
}

// ───────────────────────────── Truck ─────────────────────────────

function TruckPage({ truck, permits, reload }: { truck?: Truck; permits: FleetPermit[]; reload: () => Promise<void> }) {
  const isNew = !truck;
  const t = (truck ?? {}) as Record<string, unknown>;
  const [unitNumber, setUnitNumber] = useState(asText(truck?.unit_number));
  const [ownerPersonId, setOwnerPersonId] = useState(asText(t.owner_person_id));
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({});
  const [vin, setVin] = useState(asText(truck?.vin));
  const [year, setYear] = useState(truck?.year != null ? String(truck.year) : "");
  const [make, setMake] = useState(asText(truck?.make));
  const [model, setModel] = useState(asText(truck?.model));
  const [color, setColor] = useState(asText(t.color));
  const [plateNumber, setPlateNumber] = useState(asText(truck?.plate_number));
  const [plateRegion, setPlateRegion] = useState(asText(t.plate_region));
  const [registeredOwner, setRegisteredOwner] = useState(asText(t.registered_owner_name));
  const [plateOwner, setPlateOwner] = useState(asText(t.plate_owner_name));
  const [lessor, setLessor] = useState<LessorValues>(isNew ? emptyLessor() : lessorFromRecord(t));
  const [assetType, setAssetType] = useState(asText(t.asset_type));
  const [ownershipType, setOwnershipType] = useState(isNew ? "" : asText(truck?.ownership_type ?? "company"));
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
  const [status, setStatus] = useState("active");
  const [notes, setNotes] = useState(asText(t.notes));
  const initialRows = useRef(initialPermitRows("truck", isNew ? null : permits));
  const [permitRows, setPermitRows] = useState<PermitDraft[]>(initialRows.current);

  // Add only: registration read, application prefill, files kept until the truck exists.
  const [reg, setReg] = useState<RegState>(noReg);
  const [regInfo, setRegInfo] = useState<{ filled: string[]; unclear: string[]; check: string[] } | null>(null);
  const [regBox, setRegBox] = useState(false);
  const [regFile, setRegFile] = useState<File | null>(null);
  const [insFile, setInsFile] = useState<File | null>(null);
  const [appEquip, setAppEquip] = useState<ApplicationEquipment[]>([]);
  const [prefillApp, setPrefillApp] = useState<{ id: number; slots: string[] } | null>(null);
  useEffect(() => {
    if (!isNew) return;
    let off = false;
    listApplicationEquipment().then((r) => { if (!off) setAppEquip(r); }).catch(() => {});
    return () => { off = true; };
  }, [isNew]);

  const form = { unitNumber, ownerPersonId, vin, year, make, model, color, plateNumber, plateRegion, registeredOwner, plateOwner, lessor, assetType, ownershipType, purchaseDate, purchasePrice, engineMake, engineModel, engineSerial, horsepower, fuelType, transmission, numAxles, gvwrLbs, odometerAtPurchase, currentOdometer, odometerLastUpdated, insuranceCarrier, insurancePolicyNumber, insuranceExpiry, status, notes, permits: permitSnapshot(permitRows), regFile: regFile?.name, insFile: insFile?.name, prefill: prefillApp?.id };
  const first = useRef(JSON.stringify(form));
  const dirty = JSON.stringify(form) !== first.current;
  const page = useUnitPage(dirty);
  const duplicates = useDuplicateCheck("trucks", page.leaveNow);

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
  };

  const applyRegistration = (result: RegistrationReadResult, file: File) => {
    const current = { vin, year, make, model, color, engine_make: engineMake, engine_model: engineModel, horsepower, fuel_type: fuelType, num_axles: numAxles, plate_number: plateNumber, plate_region: plateRegion, registered_owner_name: registeredOwner, plate_owner_name: plateOwner };
    const { patch, filled } = fillOnlyEmpty(current, result.suggestions, Object.keys(result.suggestions));
    const setters: Record<string, (v: string) => void> = { vin: (v) => setVin(v.toUpperCase()), year: setYear, make: setMake, model: setModel, color: setColor, engine_make: setEngineMake, engine_model: setEngineModel, horsepower: setHorsepower, fuel_type: setFuelType, num_axles: setNumAxles, plate_number: setPlateNumber, plate_region: setPlateRegion, registered_owner_name: setRegisteredOwner, plate_owner_name: setPlateOwner };
    for (const [k, v] of Object.entries(patch)) setters[k]?.(v);
    setRegFile(file);
    const check = fieldsToCheck(result.check_fields, patch);
    setReg({ check, warn: warningsByField(result.warnings), vinFilled: "vin" in patch });
    setRegInfo({ filled, unclear: result.not_read_clearly, check: FIELD_CHECK_LABELS(check) });
    void duplicates.check({ vin: patch.vin ?? vin, plate: patch.plate_number ?? plateNumber, make: patch.make ?? make });
  };
  const dupCheck = () => { if (isNew) void duplicates.check({ vin, plate: plateNumber, make }); };

  const body = () => ({
    unit_number: unitNumber.trim(),
    vin: vin.trim().toUpperCase(),
    year: year ? parseInt(year, 10) : undefined,
    make: make.trim() || undefined,
    model: model.trim() || undefined,
    color: color.trim() || undefined,
    plate_number: plateNumber.trim() || undefined,
    plate_region: plateRegion.trim() || undefined,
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
  });

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    page.setError(null);
    const base = { ownership_type: ownershipType, unit_number: unitNumber, vin, plate_number: plateNumber, plate_region: plateRegion, year, make };
    const errs: FieldErrors = isNew ? missingMandatory(base) : missingMandatoryOnEdit(base, truck as unknown as Record<string, unknown>);
    if (ownershipType === "owner_operator" && !ownerPersonId) errs.owner_person_id = "Pick the owner for an owner-operator unit";
    if (odometerLastUpdated && !currentOdometer.trim()) errs.odometer_last_updated = ODOMETER_LAST_UPDATED_MSG;
    setFieldErrors(errs);
    if (Object.keys(errs).length) { page.setError("Please fix the highlighted fields"); return; }
    if (isNew && !(await duplicates.check({ vin, plate: plateNumber, make }))) return;
    page.setSaving(true);
    try {
      if (isNew) {
        const created = await createTruck({
          ...body(),
          ownership_type: ownershipType,
          owner_person_id: ownershipType === "owner_operator" ? Number(ownerPersonId) : undefined,
          registered_owner_name: registeredOwner.trim() || undefined,
          plate_owner_name: plateOwner.trim() || undefined,
          asset_type: assetType.trim() || undefined,
          ...lessorPayload(lessor, undefined),
          status,
          notes: notes.trim() || undefined,
        } as Parameters<typeof createTruck>[0]);
        const failed: string[] = [];
        if (regFile) await uploadRegistrationDocument("trucks", created.id, regFile).catch(() => failed.push("registration"));
        if (insFile) await uploadFleetFile("trucks", created.id, "insurance", insFile).catch(() => failed.push("insurance"));
        if (failed.length) window.alert(`The truck was saved, but the ${failed.join(" and ")} file could not be attached. Open Edit to upload it.`);
        // Files the applicant already uploaded travel with the truck: attach them, no re-upload.
        if (prefillApp) {
          for (const slot of prefillApp.slots) {
            if (slot === "truck_registration" && regFile) continue; // an uploaded registration was just attached
            try { await attachDocumentFromApplication("trucks", created.id, prefillApp.id, slot); } catch { /* optional; staff can retry from the API */ }
          }
        }
        try {
          const bad = await persistPermits("truck", created.id, permitRows, initialRows.current);
          if (bad.length) window.alert(`The truck was saved, but the file for ${bad.join(", ")} could not be attached. Open Edit to upload it.`);
        } catch {
          window.alert("The truck was saved, but the Permits & Compliance dates could not be saved. Open Edit to enter them.");
        }
      } else {
        await updateTruck(truck!.id, {
          ...body(),
          registered_owner_name: registeredOwner.trim() || null,
          plate_owner_name: plateOwner.trim() || null,
          asset_type: assetType.trim() || null,
          ...lessorPayload(lessor, null),
          // Send ownership/owner only when changed, so unrelated edits to older units are never blocked.
          ...(ownershipType !== String(truck!.ownership_type ?? "") || ownerPersonId !== asText(t.owner_person_id)
            ? { ownership_type: ownershipType, owner_person_id: ownershipType === "owner_operator" ? Number(ownerPersonId) : null }
            : {}),
          notes: notes.trim() || undefined,
        });
        const bad = await persistPermits("truck", truck!.id, permitRows, initialRows.current);
        if (bad.length) { page.setError(`Saved, but the file for ${bad.join(", ")} could not be attached. Try again from its paperclip.`); return; }
      }
      page.leaveAfterSave();
    } catch (err: unknown) {
      const parsed = parseApiFieldErrors(err, isNew ? "Failed to add truck" : "Failed to update truck");
      setFieldErrors(parsed.fields);
      page.setError(parsed.general ?? (Object.keys(parsed.fields).length ? "Please fix the highlighted fields" : isNew ? "Failed to add truck" : "Failed to update truck"));
    } finally {
      page.setSaving(false);
    }
  };

  const alerts = useMemo(() => expiryAlerts([
    ...permits.map((p) => ({ name: p.permit_type, date: p.expiry_date })),
    { name: "Insurance", date: truck?.insurance_expiry as string | null | undefined },
  ]), [permits, truck]);

  const vinWarn = joinWarnings(vinWarning(vin), reg.warn.vin);
  const formId = isNew ? "add-truck-form" : "truck-page-form";
  return (
    <>
      <PageFrame
        formId={formId} onSubmit={submit} error={page.error}
        header={<UnitHeader title={isNew ? "Add Truck" : `Edit Truck — ${truck!.unit_number}`} tab={page.tab} onTab={page.setTab} onBack={page.goList} onCancel={page.goList}
          saving={page.saving} formId={formId} showTabs={!isNew} saveLabel={isNew ? "Add Truck" : "Save"} savingLabel={isNew ? "Adding…" : "Saving…"} />}
        bar={isNew ? (
          <div className="space-y-2">
            <RegistrationNotice title="New truck" what="truck" onOpen={() => setRegBox(true)} info={regInfo} />
            <ApplicationPrefill options={appEquip} onPick={prefillFromApplication} />
          </div>
        ) : <UnitHeaderBar kind="trucks" unit={truck!} alerts={alerts} onStatusChanged={() => void reload()} />}
      >
        <Body tab={page.tab} kind="truck" id={truck?.id} details={<>
          <Col>
            <Sec title="Basic Info">
              <OwnershipRows {...{ ownershipType, setOwnershipType, ownerPersonId, setOwnerPersonId, unitNumber, setUnitNumber, year, setYear, fieldErrors, reg }} unitPh="101" />
              <Cells cols="minmax(0,1fr) 100px">
                <VinCopy value={vin}>
                  <FormField plain label="VIN" required error={fieldErrors.vin} warning={vinWarn} highlight={reg.vinFilled} callout={reg.vinFilled ? "Please check this one carefully" : null}>
                    <input value={vin} onChange={(e) => setVin(e.target.value.toUpperCase())} onBlur={dupCheck} className={`${FORM_INPUT_CLS} pr-10`} placeholder="1HGBH41JXMN109186" />
                  </FormField>
                </VinCopy>
                <FormField plain label="Color" check={reg.check.includes("color")}><input value={color} onChange={(e) => setColor(e.target.value)} className={FORM_INPUT_CLS} placeholder="White" /></FormField>
              </Cells>
              <Cells cols="repeat(3,minmax(0,1fr))">
                <FormField plain label="Make" required error={fieldErrors.make} check={reg.check.includes("make")} warning={reg.warn.make}><input value={make} onChange={(e) => setMake(e.target.value)} className={FORM_INPUT_CLS} placeholder="Freightliner" /></FormField>
                <FormField plain label="Model" check={reg.check.includes("model")}><input value={model} onChange={(e) => setModel(e.target.value)} className={FORM_INPUT_CLS} placeholder="Cascadia" /></FormField>
                <FormField plain label="Asset type"><AssetTypeInput value={assetType} onChange={setAssetType} /></FormField>
              </Cells>
            </Sec>
            <Sec title="Powertrain & Specs">
              <Cells cols="repeat(2,minmax(0,1fr))">
                <FormField plain label="Engine Make"><input value={engineMake} onChange={(e) => setEngineMake(e.target.value)} className={FORM_INPUT_CLS} placeholder="Detroit" /></FormField>
                <FormField plain label="Engine Model"><input value={engineModel} onChange={(e) => setEngineModel(e.target.value)} className={FORM_INPUT_CLS} placeholder="DD15" /></FormField>
              </Cells>
              <Cells cols="minmax(0,1fr) 90px 110px">
                <FormField plain label="Engine Serial"><input value={engineSerial} onChange={(e) => setEngineSerial(e.target.value)} className={FORM_INPUT_CLS} placeholder="ABC123" /></FormField>
                <FormField plain label="Horsepower"><input type="number" min={1} value={horsepower} onChange={(e) => setHorsepower(e.target.value)} className={FORM_INPUT_CLS} placeholder="450" /></FormField>
                <FormField plain label="GVWR (lbs)"><input type="number" min={1} value={gvwrLbs} onChange={(e) => setGvwrLbs(e.target.value)} className={FORM_INPUT_CLS} placeholder="80000" /></FormField>
              </Cells>
              <Cells cols="minmax(0,1fr) minmax(0,1fr) 80px">
                <FormField plain label="Fuel Type" check={reg.check.includes("fuel_type")}>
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
                <FormField plain label="Num Axles" check={reg.check.includes("num_axles")}><input type="number" min={1} value={numAxles} onChange={(e) => setNumAxles(e.target.value)} className={FORM_INPUT_CLS} placeholder="3" /></FormField>
              </Cells>
            </Sec>
            <NotesAndStatus isNew={isNew} status={status} setStatus={setStatus} notes={notes} setNotes={setNotes} />
          </Col>
          <Col>
            <RegistrationSection kind="trucks" id={truck?.id} fieldErrors={fieldErrors} reg={reg} platePh="85000" onDup={dupCheck}
              v={{ plateNumber, plateRegion, registeredOwner, plateOwner, purchaseDate, purchasePrice }}
              set={{ plateNumber: setPlateNumber, plateRegion: setPlateRegion, registeredOwner: setRegisteredOwner, plateOwner: setPlateOwner, purchaseDate: setPurchaseDate, purchasePrice: setPurchasePrice }}
              fileSlot={!(regFile && regInfo) && <OptionalFile label="Upload registration" file={regFile} onChange={setRegFile} />} />
            {/* ELD (owner 2026-12-18, NOT built): later Current Odometer and Last Updated come from the ELD; Odometer at Purchase stays manual. */}
            <Sec title="Odometer" aside={<OdometerUnitPicker plain unit={odoUnit} onChange={setOdoUnit} />}>
              <Cells cols="repeat(2,minmax(0,1fr))">
                <OdometerField plain label="Odometer at Purchase" unit={odoUnit} km={odometerAtPurchase} onKm={setOdometerAtPurchase} placeholder={isNew ? "0" : undefined} />
                <OdometerField plain label="Current Odometer" unit={odoUnit} km={currentOdometer} onKm={(val) => { setCurrentOdometer(val); if (!val.trim()) setOdometerLastUpdated(""); }} placeholder={isNew ? "125000" : undefined} />
              </Cells>
              <Cells cols="220px">
                <FormField plain label="Odometer Last Updated" error={fieldErrors.odometer_last_updated}>
                  <input type="datetime-local" value={odometerLastUpdated} onChange={(e) => setOdometerLastUpdated(e.target.value)}
                    disabled={isNew && !currentOdometer.trim()} title={isNew && !currentOdometer.trim() ? "Enter the current odometer first" : undefined} className={`${FORM_INPUT_CLS} disabled:opacity-50`} />
                </FormField>
              </Cells>
              <p className="text-xs text-[var(--trk-text-muted)]">Manual for now. Later, Current Odometer and Last Updated will come from the ELD.</p>
            </Sec>
          </Col>
          <Col>
            <PermitsCard kind="trucks" unitId={truck?.id} rows={permitRows} onRows={setPermitRows} />
            <LessorSection ownershipType={ownershipType} lessor={lessor} setLessor={setLessor} />
            <InsuranceSection kind="trucks" id={truck?.id} v={{ carrier: insuranceCarrier, policy: insurancePolicyNumber, expiry: insuranceExpiry }}
              set={{ carrier: setInsuranceCarrier, policy: setInsurancePolicyNumber, expiry: setInsuranceExpiry }}
              fileSlot={<OptionalFile label="Upload insurance" file={insFile} onChange={setInsFile} />} />
          </Col>
        </>} />
      </PageFrame>
      {duplicates.dialog}
      {isNew && <RegistrationUpload kind="trucks" open={regBox} onClose={() => setRegBox(false)} onResult={applyRegistration} />}
    </>
  );
}

// ───────────────────────────── Trailer ─────────────────────────────
// Same layout. Trailer choices (owner 2026-12-18 item 6): no Color / Asset type / Powertrain / Odometer (trailers have none);
// "Trailer Specs" sits under Basic Info and Status & Notes under it in column 1; "Reefer Info" (reefer only) sits under
// Registration in column 2; Permits, Lessor, Insurance in column 3. Permits: Plate sticker and Annual safety (CVIP) only.

function TrailerPage({ trailer, permits, reload }: { trailer?: Trailer; permits: FleetPermit[]; reload: () => Promise<void> }) {
  const isNew = !trailer;
  const t = (trailer ?? {}) as Record<string, unknown>;
  const [unitNumber, setUnitNumber] = useState(asText(trailer?.unit_number));
  const [ownerPersonId, setOwnerPersonId] = useState(asText(t.owner_person_id));
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({});
  const [vin, setVin] = useState(asText(trailer?.vin));
  const [year, setYear] = useState(trailer?.year != null ? String(trailer.year) : "");
  const [make, setMake] = useState(asText(trailer?.make));
  const [model, setModel] = useState(asText(trailer?.model));
  const [plateNumber, setPlateNumber] = useState(asText(trailer?.plate_number));
  const [plateRegion, setPlateRegion] = useState(asText(t.plate_region));
  const [registeredOwner, setRegisteredOwner] = useState(asText(t.registered_owner_name));
  const [plateOwner, setPlateOwner] = useState(asText(t.plate_owner_name));
  const [lessor, setLessor] = useState<LessorValues>(isNew ? emptyLessor() : lessorFromRecord(t));
  const [ownershipType, setOwnershipType] = useState(isNew ? "" : asText(trailer?.ownership_type ?? "company"));
  const [purchaseDate, setPurchaseDate] = useState(toDateInputValue(asText(t.purchase_date)));
  const [purchasePrice, setPurchasePrice] = useState(asCount(t.purchase_price));
  const [trailerType, setTrailerType] = useState(isNew ? "dry_van" : asText(trailer?.trailer_type ?? "dry_van"));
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
  const [status, setStatus] = useState("active");
  const [notes, setNotes] = useState(asText(t.notes));
  const isReefer = trailerType === "reefer";
  const initialRows = useRef(initialPermitRows("trailer", isNew ? null : permits));
  const [permitRows, setPermitRows] = useState<PermitDraft[]>(initialRows.current);

  const [reg, setReg] = useState<RegState>(noReg);
  const [regInfo, setRegInfo] = useState<{ filled: string[]; unclear: string[]; check: string[] } | null>(null);
  const [regBox, setRegBox] = useState(false);
  const [regFile, setRegFile] = useState<File | null>(null);
  const [insFile, setInsFile] = useState<File | null>(null);

  const form = { unitNumber, ownerPersonId, vin, year, make, model, plateNumber, plateRegion, registeredOwner, plateOwner, lessor, ownershipType, purchaseDate, purchasePrice, trailerType, lengthFt, numAxles, gvwrLbs, doorType, reeferMake, reeferModel, reeferSerial, insuranceCarrier, insurancePolicyNumber, insuranceExpiry, status, notes, permits: permitSnapshot(permitRows), regFile: regFile?.name, insFile: insFile?.name };
  const first = useRef(JSON.stringify(form));
  const dirty = JSON.stringify(form) !== first.current;
  const page = useUnitPage(dirty);
  const duplicates = useDuplicateCheck("trailers", page.leaveNow);

  const applyRegistration = (result: RegistrationReadResult, file: File) => {
    const current = { vin, year, make, model, num_axles: numAxles, plate_number: plateNumber, plate_region: plateRegion, registered_owner_name: registeredOwner, plate_owner_name: plateOwner };
    const { patch, filled } = fillOnlyEmpty(current, result.suggestions, Object.keys(result.suggestions));
    const setters: Record<string, (v: string) => void> = { vin: (v) => setVin(v.toUpperCase()), year: setYear, make: setMake, model: setModel, num_axles: setNumAxles, plate_number: setPlateNumber, plate_region: setPlateRegion, registered_owner_name: setRegisteredOwner, plate_owner_name: setPlateOwner };
    for (const [k, v] of Object.entries(patch)) setters[k]?.(v);
    setRegFile(file);
    const check = fieldsToCheck(result.check_fields, patch);
    setReg({ check, warn: warningsByField(result.warnings), vinFilled: "vin" in patch });
    setRegInfo({ filled, unclear: result.not_read_clearly, check: FIELD_CHECK_LABELS(check) });
    void duplicates.check({ vin: patch.vin ?? vin, plate: patch.plate_number ?? plateNumber, make: patch.make ?? make });
  };
  const dupCheck = () => { if (isNew) void duplicates.check({ vin, plate: plateNumber, make }); };

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    page.setError(null);
    const base = { ownership_type: ownershipType, unit_number: unitNumber, vin, plate_number: plateNumber, plate_region: plateRegion, year, make };
    const errs: FieldErrors = isNew ? missingMandatory(base) : missingMandatoryOnEdit(base, trailer as unknown as Record<string, unknown>);
    if (ownershipType === "owner_operator" && !ownerPersonId) errs.owner_person_id = "Pick the owner for an owner-operator unit";
    setFieldErrors(errs);
    if (Object.keys(errs).length) { page.setError("Please fix the highlighted fields"); return; }
    if (isNew && !(await duplicates.check({ vin, plate: plateNumber, make }))) return;
    page.setSaving(true);
    try {
      const common = {
        unit_number: unitNumber.trim(),
        vin: vin.trim() || undefined,
        year: year ? parseInt(year, 10) : undefined,
        make: make.trim() || undefined,
        model: model.trim() || undefined,
        plate_number: plateNumber.trim() || undefined,
        plate_region: plateRegion.trim() || undefined,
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
      if (isNew) {
        const payload: Parameters<typeof createTrailer>[0] = {
          ...common,
          ownership_type: ownershipType,
          owner_person_id: ownershipType === "owner_operator" ? Number(ownerPersonId) : undefined,
          registered_owner_name: registeredOwner.trim() || undefined,
          plate_owner_name: plateOwner.trim() || undefined,
          ...lessorPayload(lessor, undefined),
          status,
        };
        if (isReefer) {
          payload.reefer_make = reeferMake.trim() || undefined;
          payload.reefer_model = reeferModel.trim() || undefined;
          payload.reefer_serial = reeferSerial.trim() || undefined;
        }
        const created = await createTrailer(payload);
        const failed: string[] = [];
        if (regFile) await uploadRegistrationDocument("trailers", created.id, regFile).catch(() => failed.push("registration"));
        if (insFile) await uploadFleetFile("trailers", created.id, "insurance", insFile).catch(() => failed.push("insurance"));
        if (failed.length) window.alert(`The trailer was saved, but the ${failed.join(" and ")} file could not be attached. Open Edit to upload it.`);
        try {
          const bad = await persistPermits("trailer", created.id, permitRows, initialRows.current);
          if (bad.length) window.alert(`The trailer was saved, but the file for ${bad.join(", ")} could not be attached. Open Edit to upload it.`);
        } catch {
          window.alert("The trailer was saved, but the Permits & Compliance dates could not be saved. Open Edit to enter them.");
        }
      } else {
        const payload: Parameters<typeof updateTrailer>[1] = {
          ...common,
          registered_owner_name: registeredOwner.trim() || null,
          plate_owner_name: plateOwner.trim() || null,
          ...lessorPayload(lessor, null),
          ...(ownershipType !== String(trailer!.ownership_type ?? "") || ownerPersonId !== asText(t.owner_person_id)
            ? { ownership_type: ownershipType, owner_person_id: ownershipType === "owner_operator" ? Number(ownerPersonId) : null }
            : {}),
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
        await updateTrailer(trailer!.id, payload);
        const bad = await persistPermits("trailer", trailer!.id, permitRows, initialRows.current);
        if (bad.length) { page.setError(`Saved, but the file for ${bad.join(", ")} could not be attached. Try again from its paperclip.`); return; }
      }
      page.leaveAfterSave();
    } catch (err: unknown) {
      const parsed = parseApiFieldErrors(err, isNew ? "Failed to add trailer" : "Failed to update trailer");
      setFieldErrors(parsed.fields);
      page.setError(parsed.general ?? (Object.keys(parsed.fields).length ? "Please fix the highlighted fields" : isNew ? "Failed to add trailer" : "Failed to update trailer"));
    } finally {
      page.setSaving(false);
    }
  };

  const alerts = useMemo(() => expiryAlerts([
    ...permits.map((p) => ({ name: p.permit_type, date: p.expiry_date })),
    { name: "Insurance", date: trailer?.insurance_expiry as string | null | undefined },
  ]), [permits, trailer]);

  const vinWarn = joinWarnings(vinWarning(vin), reg.warn.vin);
  const formId = isNew ? "add-trailer-form" : "trailer-page-form";
  return (
    <>
      <PageFrame
        formId={formId} onSubmit={submit} error={page.error}
        header={<UnitHeader title={isNew ? "Add Trailer" : `Edit Trailer — ${trailer!.unit_number}`} tab={page.tab} onTab={page.setTab} onBack={page.goList} onCancel={page.goList}
          saving={page.saving} formId={formId} showTabs={!isNew} saveLabel={isNew ? "Add Trailer" : "Save"} savingLabel={isNew ? "Adding…" : "Saving…"} />}
        bar={isNew
          ? <RegistrationNotice title="New trailer" what="trailer" onOpen={() => setRegBox(true)} info={regInfo} />
          : <UnitHeaderBar kind="trailers" unit={trailer!} alerts={alerts} onStatusChanged={() => void reload()} />}
      >
        <Body tab={page.tab} kind="trailer" id={trailer?.id} details={<>
          <Col>
            <Sec title="Basic Info">
              <OwnershipRows {...{ ownershipType, setOwnershipType, ownerPersonId, setOwnerPersonId, unitNumber, setUnitNumber, year, setYear, fieldErrors, reg }} unitPh="T-101" />
              <FormField plain label="VIN" required error={fieldErrors.vin} warning={vinWarn} highlight={reg.vinFilled} callout={reg.vinFilled ? "Please check this one carefully" : null}>
                <VinCopy value={vin}><input value={vin} onChange={(e) => setVin(e.target.value.toUpperCase())} onBlur={dupCheck} className={`${FORM_INPUT_CLS} pr-10`} placeholder="1HGBH41JXMN109186" /></VinCopy>
              </FormField>
              <Cells cols="repeat(2,minmax(0,1fr))">
                <FormField plain label="Make" required error={fieldErrors.make} check={reg.check.includes("make")} warning={reg.warn.make}><input value={make} onChange={(e) => setMake(e.target.value)} className={FORM_INPUT_CLS} placeholder="Wabash" /></FormField>
                <FormField plain label="Model" check={reg.check.includes("model")}><input value={model} onChange={(e) => setModel(e.target.value)} className={FORM_INPUT_CLS} placeholder="53 ft Reefer" /></FormField>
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
                <FormField plain label="Axle configuration" check={reg.check.includes("num_axles")}><AxleConfigSelect value={numAxles} onChange={setNumAxles} /></FormField>
                <FormField plain label="GVWR (lbs)"><input type="number" min={1} value={gvwrLbs} onChange={(e) => setGvwrLbs(e.target.value)} className={FORM_INPUT_CLS} placeholder="80000" /></FormField>
                <FormField plain label="Door Type">
                  <select value={doorType} onChange={(e) => setDoorType(e.target.value)} className={FORM_INPUT_CLS}>
                    <option value="">—</option>
                    {DOOR_OPTIONS.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
                  </select>
                </FormField>
              </Cells>
            </Sec>
            <NotesAndStatus isNew={isNew} status={status} setStatus={setStatus} notes={notes} setNotes={setNotes} />
          </Col>
          <Col>
            <RegistrationSection kind="trailers" id={trailer?.id} fieldErrors={fieldErrors} reg={reg} platePh="45000" onDup={dupCheck}
              v={{ plateNumber, plateRegion, registeredOwner, plateOwner, purchaseDate, purchasePrice }}
              set={{ plateNumber: setPlateNumber, plateRegion: setPlateRegion, registeredOwner: setRegisteredOwner, plateOwner: setPlateOwner, purchaseDate: setPurchaseDate, purchasePrice: setPurchasePrice }}
              fileSlot={!(regFile && regInfo) && <OptionalFile label="Upload registration" file={regFile} onChange={setRegFile} />} />
            {isReefer && (
              <Sec title="Reefer Info">
                <Cells cols="repeat(3,minmax(0,1fr))">
                  <FormField plain label="Reefer Make"><input value={reeferMake} onChange={(e) => setReeferMake(e.target.value)} className={FORM_INPUT_CLS} placeholder="Carrier" /></FormField>
                  <FormField plain label="Reefer Model"><input value={reeferModel} onChange={(e) => setReeferModel(e.target.value)} className={FORM_INPUT_CLS} placeholder="X4 7500" /></FormField>
                  <FormField plain label="Reefer Serial"><input value={reeferSerial} onChange={(e) => setReeferSerial(e.target.value)} className={FORM_INPUT_CLS} placeholder="ABC123" /></FormField>
                </Cells>
              </Sec>
            )}
          </Col>
          <Col>
            <PermitsCard kind="trailers" unitId={trailer?.id} rows={permitRows} onRows={setPermitRows} />
            <LessorSection ownershipType={ownershipType} lessor={lessor} setLessor={setLessor} />
            <InsuranceSection kind="trailers" id={trailer?.id} v={{ carrier: insuranceCarrier, policy: insurancePolicyNumber, expiry: insuranceExpiry }}
              set={{ carrier: setInsuranceCarrier, policy: setInsurancePolicyNumber, expiry: setInsuranceExpiry }}
              fileSlot={<OptionalFile label="Upload insurance" file={insFile} onChange={setInsFile} />} />
          </Col>
        </>} />
      </PageFrame>
      {duplicates.dialog}
      {isNew && <RegistrationUpload kind="trailers" open={regBox} onClose={() => setRegBox(false)} onResult={applyRegistration} />}
    </>
  );
}
