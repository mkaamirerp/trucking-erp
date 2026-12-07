import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import {
  createPeopleDocument,
  getDrivingAuthorization,
  getPeopleDocumentFileObjectUrl,
  listPeopleDocumentFiles,
  listPeopleDocuments,
  readPersonLicenceImages,
  recordTemporaryLicence,
  renewPersonLicence,
  uploadPeopleDocumentFile,
  type DrivingAuthorization,
  type LicenceReadResult,
  type PeopleDetail,
  type PeopleDocumentOut,
  type PersonCredentialOut,
} from "../../api";

const C = {
  card: "var(--trk-surface)",
  border: "var(--trk-border)",
  text: "var(--trk-text)",
  muted: "var(--trk-text-muted)",
  bg: "var(--trk-bg)",
};

const STATUS_LOOK: Record<DrivingAuthorization["status"], { label: string; color: string }> = {
  valid: { label: "Authorized to drive", color: "#15803d" },
  valid_temporary: { label: "Authorized on a temporary licence", color: "#b45309" },
  expired: { label: "Not authorized: licence expired", color: "#b91c1c" },
  missing: { label: "Not authorized: no licence on file", color: "#b91c1c" },
  incomplete: { label: "Not authorized: licence record incomplete", color: "#b91c1c" },
};

/** The API sends FastAPI errors as JSON text; show the sentence the server wrote. */
function errorText(e: unknown): string {
  const raw = e instanceof Error ? e.message : String(e);
  try {
    const d = JSON.parse(raw)?.detail;
    if (typeof d === "string") return d;
    if (d && typeof d.detail === "string") return d.detail;
    if (Array.isArray(d)) return d.map((x: { msg?: string }) => x.msg).filter(Boolean).join(" ");
  } catch {
    /* plain text */
  }
  return raw || "Something went wrong.";
}

const inputStyle = { borderColor: C.border, background: C.bg, color: C.text } as const;
const inputCls = "w-full rounded-lg border px-3 py-2 text-sm outline-none";
const btnCls = "rounded-lg border px-3 py-2 text-sm font-medium";

function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <label className="block text-sm" style={{ color: C.muted }}>
      <span className="mb-1 block">{label}</span>
      {children}
    </label>
  );
}

function Box({ title, children, note }: { title: string; children: ReactNode; note?: string }) {
  return (
    <div className="rounded-xl border p-4" style={{ borderColor: C.border }}>
      <h3 className="font-semibold" style={{ color: C.text }}>
        {title}
      </h3>
      {note ? (
        <p className="mb-3 mt-1 text-xs" style={{ color: C.muted }}>
          {note}
        </p>
      ) : null}
      {children}
    </div>
  );
}

function ImageSlot({ label, url }: { label: string; url: string | null }) {
  return (
    <div className="text-center">
      <div className="mb-1 text-xs" style={{ color: C.muted }}>
        {label}
      </div>
      {url ? (
        <a href={url} target="_blank" rel="noreferrer">
          <img src={url} alt={`Driving licence ${label.toLowerCase()}`} className="h-36 w-auto rounded-lg border object-contain" style={{ borderColor: C.border }} />
        </a>
      ) : (
        <div className="flex h-36 w-56 items-center justify-center rounded-lg border border-dashed text-xs" style={{ borderColor: C.border, color: C.muted }}>
          No image on file
        </div>
      )}
    </div>
  );
}

type LicenceForm = {
  driver_license_number: string;
  license_region: string;
  license_issuing_country: string;
  cdl_class: string;
  license_issue_date: string;
  license_expiry: string;
  endorsements: string;
  restrictions: string;
  conditions: string;
};
const EMPTY_FORM: LicenceForm = {
  driver_license_number: "",
  license_region: "",
  license_issuing_country: "",
  cdl_class: "",
  license_issue_date: "",
  license_expiry: "",
  endorsements: "",
  restrictions: "",
  conditions: "",
};

function d10(v?: string | null) {
  return v ? v.slice(0, 10) : "—";
}

export default function PersonLicencePanel({
  detail,
  onChanged,
}: {
  detail: PeopleDetail;
  /** Called with the refreshed person after a renewal or temporary licence so the page shows the new state. */
  onChanged: (person: PeopleDetail) => void;
}) {
  const personId = detail.id;
  const [auth, setAuth] = useState<DrivingAuthorization | null>(null);
  const [docs, setDocs] = useState<PeopleDocumentOut[]>([]);
  const [urls, setUrls] = useState<Record<number, string | null>>({});
  const [msg, setMsg] = useState<{ kind: "ok" | "err"; text: string } | null>(null);
  const [mode, setMode] = useState<"none" | "renew" | "temp">("none");
  const [busy, setBusy] = useState(false);
  const urlsRef = useRef<string[]>([]);

  // renewal wizard
  const [front, setFront] = useState<File | null>(null);
  const [back, setBack] = useState<File | null>(null);
  const [read, setRead] = useState<LicenceReadResult | null>(null);
  const [form, setForm] = useState<LicenceForm>(EMPTY_FORM);
  // temporary licence
  const [tempFile, setTempFile] = useState<File | null>(null);
  const [tmp, setTmp] = useState({ number: "", region: "", country: "", cls: "", issue: "", expiry: "", restrictions: "", conditions: "" });

  const creds: PersonCredentialOut[] = detail.credentials ?? [];
  const cdls = creds.filter((c) => c.credential_type === "CDL");
  const current = cdls.find((c) => c.is_current) ?? null;
  const temps = creds.filter((c) => c.credential_type === "CDL_TEMPORARY");
  const currentTemp = temps.find((c) => c.is_current) ?? null;

  const refresh = useCallback(async () => {
    try {
      const [a, ds] = await Promise.all([getDrivingAuthorization(personId), listPeopleDocuments(personId, true)]);
      setAuth(a);
      setDocs(ds.filter((d) => d.doc_type === "CDL_FRONT" || d.doc_type === "CDL_BACK" || d.doc_type === "CDL_TEMPORARY"));
    } catch (e) {
      setMsg({ kind: "err", text: errorText(e) });
    }
  }, [personId]);

  useEffect(() => {
    void refresh();
  }, [refresh, detail.credentials]);

  // authenticated image previews for every licence document (current and retired)
  useEffect(() => {
    let cancelled = false;
    (async () => {
      const next: Record<number, string | null> = {};
      for (const d of docs) {
        try {
          const files = await listPeopleDocumentFiles(d.id, true);
          const f = files.find((x) => (x as { is_active?: boolean }).is_active !== false) ?? files[0];
          next[d.id] = f ? await getPeopleDocumentFileObjectUrl(d.id, f.id, true) : null;
          if (next[d.id]) urlsRef.current.push(next[d.id] as string);
        } catch {
          next[d.id] = null;
        }
      }
      if (!cancelled) setUrls(next);
    })();
    return () => {
      cancelled = true;
    };
  }, [docs]);
  useEffect(
    () => () => {
      urlsRef.current.forEach((u) => URL.revokeObjectURL(u));
    },
    [],
  );

  const liveDoc = (t: string) => docs.find((d) => d.doc_type === t && d.is_current && d.is_active);
  const frontDoc = liveDoc("CDL_FRONT");
  const backDoc = liveDoc("CDL_BACK");
  const retiredDocs = docs.filter((d) => !(d.is_current && d.is_active));
  const tempDocs = docs.filter((d) => d.doc_type === "CDL_TEMPORARY");

  const startRenew = () => {
    setMode("renew");
    setMsg(null);
    setRead(null);
    setFront(null);
    setBack(null);
    setForm(EMPTY_FORM);
  };

  const doRead = async () => {
    if (!front && !back) {
      setMsg({ kind: "err", text: "Choose at least one image of the new licence first." });
      return;
    }
    setBusy(true);
    setMsg(null);
    try {
      const r = await readPersonLicenceImages(personId, { back, front });
      setRead(r);
      const f = r.fields;
      setForm({
        driver_license_number: f.driver_license_number ?? "",
        license_region: f.license_region ?? "",
        license_issuing_country: "",
        cdl_class: f.cdl_class ?? "",
        license_issue_date: (f.license_issue_date ?? "").slice(0, 10),
        license_expiry: (f.license_expiry ?? "").slice(0, 10),
        endorsements: f.endorsements ?? "",
        restrictions: f.restrictions ?? "",
        conditions: f.conditions ?? "",
      });
      setMsg(
        r.extract_status === "SUCCESS"
          ? { kind: "ok", text: "The licence was read. Check every value against the card, correct anything wrong, then confirm." }
          : { kind: "err", text: "The licence barcode could not be read (or no back image was given). Type the values from the card, then confirm." },
      );
    } catch (e) {
      setMsg({ kind: "err", text: errorText(e) });
    } finally {
      setBusy(false);
    }
  };

  const doRenew = async () => {
    if (!read) return;
    setBusy(true);
    setMsg(null);
    try {
      const res = await renewPersonLicence(personId, {
        ...form,
        license_issuing_country: form.license_issuing_country.trim() || null,
        endorsements: form.endorsements.trim() || null,
        restrictions: form.restrictions.trim() || null,
        conditions: form.conditions.trim() || null,
        staged_front_token: read.staged_front_token,
        staged_back_token: read.staged_back_token,
      });
      onChanged(res.person);
      setMode("none");
      setRead(null);
      setMsg({ kind: "ok", text: "Licence replaced. The previous licence and its images are kept in the history below." });
      await refresh();
    } catch (e) {
      setMsg({ kind: "err", text: errorText(e) });
    } finally {
      setBusy(false);
    }
  };

  const doTemp = async () => {
    if (!tempFile) {
      setMsg({ kind: "err", text: "Upload a photo or scan of the temporary licence first." });
      return;
    }
    setBusy(true);
    setMsg(null);
    try {
      const doc = await createPeopleDocument(personId, { doc_type: "CDL_TEMPORARY", title: "Temporary driving licence", is_current: true });
      await uploadPeopleDocumentFile(doc.id, tempFile);
      const res = await recordTemporaryLicence(personId, {
        licence_number: tmp.number,
        issuing_region: tmp.region,
        issuing_country: tmp.country.trim() || null,
        issue_date: tmp.issue,
        expiry_date: tmp.expiry,
        licence_class: tmp.cls.trim() || null,
        restrictions: tmp.restrictions.trim() || null,
        conditions: tmp.conditions.trim() || null,
        evidence_document_id: doc.id,
      });
      onChanged(res.person);
      setMode("none");
      setTempFile(null);
      setMsg({ kind: "ok", text: "Temporary licence verified and recorded under your name." });
      await refresh();
    } catch (e) {
      setMsg({ kind: "err", text: errorText(e) });
    } finally {
      setBusy(false);
    }
  };

  const look = auth ? STATUS_LOOK[auth.status] : null;
  const setF = (k: keyof LicenceForm) => (e: { target: { value: string } }) => setForm((f) => ({ ...f, [k]: e.target.value }));
  const setT = (k: keyof typeof tmp) => (e: { target: { value: string } }) => setTmp((f) => ({ ...f, [k]: e.target.value }));

  return (
    <section className="space-y-4 rounded-2xl border p-5" style={{ borderColor: C.border, background: C.card }} data-testid="person-licence-panel">
      <div className="flex flex-wrap items-center gap-3">
        <h2 className="font-semibold" style={{ color: C.text }}>
          Driving licence
        </h2>
        {look ? (
          <span className="rounded-full px-3 py-1 text-xs font-semibold text-white" style={{ background: look.color }} data-testid="licence-authorization">
            {look.label}
          </span>
        ) : null}
      </div>
      {auth && !auth.authorized && auth.reason ? (
        <p className="text-sm" style={{ color: "#b91c1c" }}>
          {auth.reason}
        </p>
      ) : null}
      {auth?.authorized ? (
        <p className="text-sm" style={{ color: C.muted }}>
          Valid until {d10(auth.valid_until)} ({auth.source === "temporary" ? "temporary licence" : "permanent licence"}). Worked out from the records below each time; it is not stored.
        </p>
      ) : null}
      <p className="text-xs" style={{ color: C.muted }}>
        Not yet checked by the system (Safety rules still to be defined by the owner): licence class against the truck, restrictions and conditions, and jurisdiction-specific rules.
      </p>

      {msg ? (
        <div
          className="rounded-lg border px-3 py-2 text-sm"
          style={{ borderColor: msg.kind === "ok" ? "#15803d" : "#b91c1c", color: msg.kind === "ok" ? "#15803d" : "#b91c1c" }}
          role="status"
        >
          {msg.text}
        </div>
      ) : null}

      <Box title="Current licence">
        {current ? (
          <dl className="grid gap-x-6 gap-y-1 text-sm sm:grid-cols-3" style={{ color: C.text }}>
            <div><dt style={{ color: C.muted }}>Number</dt><dd>{current.number ?? "—"}</dd></div>
            <div><dt style={{ color: C.muted }}>Issued by</dt><dd>{[current.region, current.country].filter(Boolean).join(", ") || "—"}</dd></div>
            <div><dt style={{ color: C.muted }}>Class</dt><dd>{current.class ?? "—"}</dd></div>
            <div><dt style={{ color: C.muted }}>Issued</dt><dd>{d10(current.issue_date)}</dd></div>
            <div><dt style={{ color: C.muted }}>Expires</dt><dd>{d10(current.expiry_date)}</dd></div>
            <div><dt style={{ color: C.muted }}>Endorsements / restrictions / conditions</dt><dd>{[current.endorsements, current.restrictions, current.conditions].filter(Boolean).join(" / ") || "—"}</dd></div>
          </dl>
        ) : (
          <p className="text-sm" style={{ color: C.muted }}>No driving licence on file.</p>
        )}
        <div className="mt-3 flex flex-wrap gap-6">
          <ImageSlot label="Front" url={frontDoc ? urls[frontDoc.id] ?? null : null} />
          <ImageSlot label="Back" url={backDoc ? urls[backDoc.id] ?? null : null} />
        </div>
      </Box>

      <div className="grid gap-4 md:grid-cols-2">
        <Box title="Correct this licence" note="Use when a value on file is wrong or missing (typo, wrong date, barcode read error). The same licence is edited in place; no history entry is created.">
          <p className="text-sm" style={{ color: C.text }}>
            Edit the fields under “License &amp; driving experience” further down this tab and press Save.
          </p>
        </Box>
        <Box title="Replace with a new licence" note="Use when the driver has been issued a NEW licence (for example after renewal). Needs new images; the old licence and images move to history.">
          <button type="button" className={btnCls} style={{ borderColor: C.border, color: C.text }} onClick={startRenew} disabled={busy}>
            Replace licence…
          </button>
        </Box>
      </div>

      {mode === "renew" ? (
        <Box title="Replace licence: step 1 — upload the new licence" note="Back image is read by the same licence reader used on applications. Add the front too if you have it. A side you do not upload will show as missing.">
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Back of licence (barcode side)">
              <input type="file" accept="image/jpeg,image/png,image/webp" onChange={(e) => { setBack(e.target.files?.[0] ?? null); setRead(null); }} />
            </Field>
            <Field label="Front of licence">
              <input type="file" accept="image/jpeg,image/png,image/webp" onChange={(e) => { setFront(e.target.files?.[0] ?? null); setRead(null); }} />
            </Field>
          </div>
          <div className="mt-3 flex gap-2">
            <button type="button" className={btnCls} style={{ borderColor: C.border, color: C.text }} onClick={doRead} disabled={busy}>
              {busy && !read ? "Reading…" : "Read licence"}
            </button>
            <button type="button" className={btnCls} style={{ borderColor: C.border, color: C.muted }} onClick={() => setMode("none")} disabled={busy}>
              Cancel
            </button>
          </div>
          {read ? (
            <div className="mt-5">
              <h4 className="mb-2 font-semibold" style={{ color: C.text }}>
                Step 2 — check and correct what was read
              </h4>
              <div className="grid gap-3 sm:grid-cols-3">
                <Field label="Licence number"><input className={inputCls} style={inputStyle} value={form.driver_license_number} onChange={setF("driver_license_number")} /></Field>
                <Field label="Province / state code (e.g. ON, TX)"><input className={inputCls} style={inputStyle} value={form.license_region} onChange={setF("license_region")} /></Field>
                <Field label="Country (CA or US; blank = from region)"><input className={inputCls} style={inputStyle} value={form.license_issuing_country} onChange={setF("license_issuing_country")} /></Field>
                <Field label="Class"><input className={inputCls} style={inputStyle} value={form.cdl_class} onChange={setF("cdl_class")} /></Field>
                <Field label="Issue date"><input type="date" className={inputCls} style={inputStyle} value={form.license_issue_date} onChange={setF("license_issue_date")} /></Field>
                <Field label="Expiry date"><input type="date" className={inputCls} style={inputStyle} value={form.license_expiry} onChange={setF("license_expiry")} /></Field>
                <Field label="Endorsements"><input className={inputCls} style={inputStyle} value={form.endorsements} onChange={setF("endorsements")} /></Field>
                <Field label="Restrictions"><input className={inputCls} style={inputStyle} value={form.restrictions} onChange={setF("restrictions")} /></Field>
                <Field label="Conditions"><input className={inputCls} style={inputStyle} value={form.conditions} onChange={setF("conditions")} /></Field>
              </div>
              <p className="mt-3 text-xs" style={{ color: C.muted }}>
                Saving replaces the current licence record and images in one step. Nothing is lost: the old licence stays in the history.
              </p>
              <button type="button" className={`${btnCls} mt-2`} style={{ borderColor: C.border, color: C.text }} onClick={doRenew} disabled={busy}>
                {busy ? "Saving…" : "Confirm and replace licence"}
              </button>
            </div>
          ) : null}
        </Box>
      ) : null}

      <Box
        title="Temporary licence"
        note="A paper licence issued while the permanent card is pending. It counts only after someone checks it against the uploaded document, and stops counting if that document is replaced or removed until it is checked again."
      >
        {currentTemp ? (
          <p className="mb-3 text-sm" style={{ color: C.text }}>
            Current: {currentTemp.number} · {[currentTemp.region, currentTemp.country].filter(Boolean).join(", ")} · {d10(currentTemp.issue_date)} to {d10(currentTemp.expiry_date)} · verified{" "}
            {currentTemp.verified_at ? new Date(currentTemp.verified_at).toLocaleString() : "no"}
          </p>
        ) : (
          <p className="mb-3 text-sm" style={{ color: C.muted }}>No temporary licence recorded.</p>
        )}
        {mode === "temp" ? (
          <>
            <div className="grid gap-3 sm:grid-cols-3">
              <Field label="Photo or scan of the temporary licence">
                <input type="file" accept="image/jpeg,image/png,image/webp,application/pdf" onChange={(e) => setTempFile(e.target.files?.[0] ?? null)} />
              </Field>
              <Field label="Licence number"><input className={inputCls} style={inputStyle} value={tmp.number} onChange={setT("number")} /></Field>
              <Field label="Province / state code"><input className={inputCls} style={inputStyle} value={tmp.region} onChange={setT("region")} /></Field>
              <Field label="Country (CA or US; blank = from region)"><input className={inputCls} style={inputStyle} value={tmp.country} onChange={setT("country")} /></Field>
              <Field label="Class"><input className={inputCls} style={inputStyle} value={tmp.cls} onChange={setT("cls")} /></Field>
              <Field label="Issue date"><input type="date" className={inputCls} style={inputStyle} value={tmp.issue} onChange={setT("issue")} /></Field>
              <Field label="Expiry date"><input type="date" className={inputCls} style={inputStyle} value={tmp.expiry} onChange={setT("expiry")} /></Field>
              <Field label="Restrictions"><input className={inputCls} style={inputStyle} value={tmp.restrictions} onChange={setT("restrictions")} /></Field>
              <Field label="Conditions"><input className={inputCls} style={inputStyle} value={tmp.conditions} onChange={setT("conditions")} /></Field>
            </div>
            <div className="mt-3 flex gap-2">
              <button type="button" className={btnCls} style={{ borderColor: C.border, color: C.text }} onClick={doTemp} disabled={busy}>
                {busy ? "Saving…" : "I have checked this document — verify and record"}
              </button>
              <button type="button" className={btnCls} style={{ borderColor: C.border, color: C.muted }} onClick={() => setMode("none")} disabled={busy}>
                Cancel
              </button>
            </div>
          </>
        ) : (
          <button type="button" className={btnCls} style={{ borderColor: C.border, color: C.text }} onClick={() => { setMode("temp"); setMsg(null); }} disabled={busy}>
            Record temporary licence…
          </button>
        )}
      </Box>

      <Box title="Licence history" note="Earlier licence records and images, kept for the record.">
        {cdls.filter((c) => !c.is_current).length === 0 && temps.filter((c) => !c.is_current).length === 0 && retiredDocs.length === 0 ? (
          <p className="text-sm" style={{ color: C.muted }}>No earlier licences.</p>
        ) : (
          <>
            <ul className="space-y-1 text-sm" style={{ color: C.text }}>
              {[...cdls, ...temps]
                .filter((c) => !c.is_current)
                .sort((a, b) => b.id - a.id)
                .map((c) => (
                  <li key={c.id}>
                    {c.credential_type === "CDL_TEMPORARY" ? "Temporary" : "Licence"} {c.number ?? "—"} · {[c.region, c.country].filter(Boolean).join(", ")} · {d10(c.issue_date)} to {d10(c.expiry_date)} · replaced
                  </li>
                ))}
            </ul>
            <div className="mt-3 flex flex-wrap gap-4">
              {retiredDocs
                .concat(tempDocs.filter((d) => d.is_current && d.is_active))
                .filter((d, i, a) => a.findIndex((x) => x.id === d.id) === i)
                .sort((a, b) => b.id - a.id)
                .map((d) => (
                  <ImageSlot key={d.id} label={`${d.doc_type.replace("CDL_", "").toLowerCase()} · ${d.created_at ? d.created_at.slice(0, 10) : ""}${d.is_active ? "" : " (retired)"}`} url={urls[d.id] ?? null} />
                ))}
            </div>
          </>
        )}
      </Box>
    </section>
  );
}
