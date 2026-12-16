import { useEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { CompanyEmailSettingsPanel } from "./CompanyEmailSettingsPage";
import { setupTenant, getSetupPrefill, getOwnerAddress, type SetupPrefillResponse } from "../api";
import { getTenantSlugFromHost } from "../tenant";
import { COUNTRIES } from "../data/countries";
import { detectCountryByIp, postalRule, readSaved, writeSaved } from "../utils/addressCountry";
import { formatCvor, isValidCvor } from "../lib/cvor";

export default function CompanySetupPage() {
  const slug = getTenantSlugFromHost();

  // Setup requires a tenant subdomain (e.g. demo.truckerp.me). Main domain has no tenant.
  if (!slug) {
    return (
      <div className="min-h-screen bg-slate-950 text-slate-100 flex items-center justify-center p-6">
        <div className="max-w-md rounded-xl border border-slate-700 bg-slate-900/60 p-6 text-center">
          <h1 className="text-lg font-semibold text-slate-200">No workspace in URL</h1>
          <p className="mt-2 text-sm text-slate-400">
            Open this page from your workspace subdomain, e.g.{" "}
            <strong className="text-slate-300">https://your-slug.truckerp.me/account-setup</strong>
          </p>
          <Link
            to="/"
            className="mt-4 inline-block rounded-lg bg-slate-700 px-4 py-2 text-sm text-slate-200 hover:bg-slate-600"
          >
            Back to home
          </Link>
        </div>
      </div>
    );
  }

  const countryKey = `truckerp.setup.country.${slug}`;
  const [form, setForm] = useState({
    street: "",
    city: "",
    region: "",
    postal: "",
    dot_number: "",
    mc_number: "",
    cvor_number: "",
    hst_number: "",
    operator_license: "",
    company_phone: "",
  });
  // A country the user picked (or one saved earlier) always wins over any default.
  const [country, setCountryState] = useState<string>(() => readSaved(countryKey));
  const countryChosen = useRef(Boolean(readSaved(countryKey)));
  const [prefill, setPrefill] = useState<SetupPrefillResponse["prefill"] | null>(null);
  const [geoCountry, setGeoCountry] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  // Company setup has two steps: the company profile, then Company email (the same page as Settings, skippable).
  const [step, setStep] = useState<"profile" | "email">("profile");
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});

  const pickCountry = (code: string) => {
    countryChosen.current = true;
    setCountryState(code);
    writeSaved(countryKey, code);
  };
  // Set once a saved company country or the owner's country is applied; the IP guess never overrides it.
  const countryLocked = useRef(false);
  const applyDefaultCountry = (code: string | null | undefined, fromData = false) => {
    if (!code || countryChosen.current) return;
    if (!fromData && countryLocked.current) return;
    if (fromData) countryLocked.current = true;
    setCountryState(code);
  };

  useEffect(() => {
    let cancelled = false;
    getSetupPrefill()
      .then((res) => {
        if (cancelled) return;
        const pre = res?.prefill;
        if (!pre) return;
        setPrefill(pre);
        const addr = pre.address;
        const saved = Boolean(addr && (addr.street || addr.city || addr.region || addr.postal || addr.country));
        setForm((f) => ({
          ...f,
          dot_number: f.dot_number || pre.usdot_number || "",
          mc_number: f.mc_number || pre.mc_number || "",
          cvor_number: f.cvor_number || formatCvor(pre.cvor_number),
          hst_number: f.hst_number || pre.hst_number || "",
          operator_license: f.operator_license || pre.operator_license || "",
          company_phone: f.company_phone || pre.company_phone || "",
          ...(saved
            ? {
                street: addr?.street || "",
                city: addr?.city || "",
                region: addr?.region || "",
                postal: addr?.postal || "",
              }
            : {}),
        }));
        if (saved) {
          // A saved company address (even partial) is shown as-is and never overwritten by the owner's.
          applyDefaultCountry(addr?.country || null, true);
          return;
        }
        // First open: start from the owner's address (authenticated); every field stays editable.
        getOwnerAddress()
          .then((o) => {
            if (cancelled) return;
            setForm((f) => ({
              ...f,
              street: f.street || o.street,
              city: f.city || o.city,
              region: f.region || o.region,
              postal: f.postal || o.postal,
            }));
            applyDefaultCountry(o.country || null, true);
          })
          .catch(() => {});
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    let cancelled = false;
    detectCountryByIp().then((code) => {
      if (cancelled || !code) return;
      setGeoCountry(code);
      applyDefaultCountry(code);
    });
    return () => {
      cancelled = true;
    };
  }, []);

  const geoCountryName = useMemo(() => {
    if (!geoCountry) return "";
    return COUNTRIES.find((entry) => entry.code === geoCountry)?.name || geoCountry;
  }, [geoCountry]);

  const rule = postalRule(country);

  const save = async (saveForLater: boolean) => {
    setError(null);
    setFieldErrors({});
    const trim = (value: string) => value.trim();
    const errors: Record<string, string> = {};
    const dot = trim(form.dot_number);
    const mc = trim(form.mc_number);
    const cvor = trim(form.cvor_number);
    const postal = trim(form.postal);

    // Everything is optional; only fields that were filled in are checked.
    if (dot && !/^\d{1,8}$/.test(dot)) errors.dot_number = "USDOT must be 1–8 digits.";
    if (mc && !/^\d{6,8}$/.test(mc)) errors.mc_number = "MC must be 6–8 digits.";
    if (cvor && !isValidCvor(cvor)) errors.cvor_number = "CVOR must be 9 digits, like 197-668-807.";
    if (postal && country && !rule.valid(postal)) errors.postal = rule.error;
    if (Object.keys(errors).length > 0) {
      setFieldErrors(errors);
      return;
    }

    setBusy(true);
    try {
      await setupTenant({
        address: {
          street: trim(form.street),
          city: trim(form.city),
          region: trim(form.region),
          postal,
          country: country === "US" || country === "CA" ? country : "",
        },
        dot_number: dot,
        mc_number: mc,
        cvor_number: cvor,
        hst_number: trim(form.hst_number),
        operator_license: trim(form.operator_license),
        company_phone: trim(form.company_phone),
        save_for_later: saveForLater,
      });
      if (saveForLater) window.location.assign("/dashboard");
      else setStep("email");
    } catch (err: any) {
      setError(err?.message?.slice(0, 300) || "Save failed");
    } finally {
      setBusy(false);
    }
  };

  const textField = (id: keyof typeof form, label: string, placeholder = "", full = false) => (
    <div className={`trk-field${full ? " trk-full" : ""}`}>
      <label className="trk-label" htmlFor={id}>{label}</label>
      <input
        id={id}
        className="trk-input"
        value={form[id]}
        onChange={(e) => {
          setForm({ ...form, [id]: e.target.value });
          if (fieldErrors[id]) setFieldErrors((prev) => ({ ...prev, [id]: "" }));
        }}
        placeholder={placeholder}
        aria-invalid={Boolean(fieldErrors[id])}
      />
      {fieldErrors[id] ? <p className="mt-1 text-xs text-rose-200" role="alert">{fieldErrors[id]}</p> : null}
    </div>
  );

  const setupHeader = (subtitle: string) => (
    <div className="trk-setup-top">
      <div className="trk-brand">
        <div className="trk-badge">TE</div>
        <div>
          <h1>TruckERP</h1>
          <p>{subtitle}</p>
        </div>
      </div>
      <button type="button" className="trk-back" onClick={() => window.location.assign("/")}>
        Back to home
      </button>
    </div>
  );

  if (step === "email") {
    return (
      <div className="trk-setup">
        <div className="trk-setup-wrap">
          {setupHeader("Company email")}
          <CompanyEmailSettingsPanel onSkip={() => window.location.assign("/dashboard")} />
        </div>
      </div>
    );
  }

  return (
    <div className="trk-setup">
      <div className="trk-setup-wrap">
        {setupHeader("Company profile")}

        <div className="trk-setup-card">
          <div className="trk-step">OPTIONAL</div>
          <h2 className="trk-title">Tell us about your company</h2>
          <p className="trk-sub">
            Everything here is optional. You can skip it now and add or change it any time in company settings.
          </p>

          {error ? <div className="trk-warning">{error}</div> : null}

          {prefill?.company_name || prefill?.owner_name || prefill?.owner_email ? (
            <div className="trk-grid trk-full mb-4 p-3 rounded-lg bg-slate-800/50 border border-slate-700 text-sm text-slate-300">
              <div className="trk-label text-slate-400">From signup (read-only)</div>
              {prefill.company_name ? <div className="font-medium text-slate-200">{prefill.company_name}</div> : null}
              {prefill.owner_name ? <div className="text-slate-300">Owner: {prefill.owner_name}</div> : null}
              {prefill.owner_email ? <div className="text-slate-300">Email: {prefill.owner_email}</div> : null}
            </div>
          ) : null}

          <div className="trk-grid">
            <div className="trk-field trk-full">
              <div className="trk-label">Company address (this company's own address)</div>
            </div>

            <div className="trk-field">
              <label className="trk-label" htmlFor="country_select">Country</label>
              <select
                id="country_select"
                className="trk-select"
                value={country}
                onChange={(e) => pickCountry(e.target.value)}
              >
                <option value="">Select a country</option>
                <option value="CA">Canada</option>
                <option value="US">United States</option>
                {COUNTRIES.filter((c) => c.code !== "US" && c.code !== "CA").map((c) => (
                  <option key={c.code} value={c.code}>
                    {c.name}
                  </option>
                ))}
              </select>
              {geoCountryName ? <div className="mt-1 text-xs text-slate-400">Detected from IP: {geoCountryName}</div> : null}
            </div>
            {textField("street", "Street address", "123 Main St", true)}
            {textField("city", "City")}
            {textField("region", rule.regionLabel, country === "CA" ? "ON" : country === "US" ? "NY" : "")}
            {textField("postal", rule.label, rule.placeholder)}

            {textField("company_phone", "Company phone (the company's own, not yours)", "+1 416 555 0142", true)}
            {textField("dot_number", "USDOT number")}
            {textField("mc_number", "MC number")}
            {textField("cvor_number", "CVOR number", "197-668-807")}
            {textField("hst_number", "Tax / HST number")}
            {textField("operator_license", "Operator license", "", true)}
          </div>

          <div className="trk-setup-actions">
            <button className="trk-primary" disabled={busy} onClick={() => save(false)}>
              {busy ? "Saving..." : "Save and continue"}
            </button>
            <button className="trk-secondary" disabled={busy} onClick={() => save(true)}>
              Save and finish later
            </button>
            <button className="trk-secondary" disabled={busy} onClick={() => setStep("email")}>
              Skip for now
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
