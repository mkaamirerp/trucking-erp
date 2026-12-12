/** Step 6 — Compensation, as in docs/application_onboarding/compensation_mockup.html. Calculates no pay. */
import { useEffect, useState, type ReactNode } from "react";
import { saveHiringTerms, sendOffer, resendOffer, withdrawOffer, offerPdfUrl, type HiringState, type HiringTerms, type DeductionLine } from "../../api";
import "./compensationStep.css";

const STAGES = ["Received", "Screening completed", "Application approved", "Offer prepared", "Offer sent", "Offer accepted", "Hired"];
const PICKS = { payroll: "Company driver", inc: "Driver Inc.", oo: "Owner-operator incorporated" } as const;
const METHODS = { mile: "Per mile", hour: "Hourly", salary: "Salary", comm: "Company Commission (%)" } as const;
const PERS = ["per month", "per quarter", "per year"] as const;
const DED: { key: DeductionLine["key"]; name: string; kind: "month" | "ins" | "actual" | "fuel"; text?: string }[] = [
  { key: "park", name: "Yard parking", kind: "month" },
  { key: "insurance", name: "Insurance", kind: "ins" },
  { key: "plates", name: "Plates", kind: "actual", text: "Actual yearly plate charge — deducted once, first pay after it is billed" },
  { key: "eld", name: "ELD", kind: "month" },
  { key: "ifta", name: "IFTA", kind: "actual", text: "Payer choice only at hire; Owner-Operator: Payroll handles actual filed quarterly IFTA; Company: no O/O deduction" },
  { key: "tolls", name: "Tolls", kind: "actual", text: "Payer choice only at hire; Owner-Operator: verified Tolls → Payroll on pay cycle; Company: no O/O deduction" },
  { key: "fuel", name: "Fuel", kind: "fuel" },
];
const FUEL = [["retail", "Pump / retail price — no discount passed"], ["full", "Full provider discount passed"],
  ["fixed", "Fixed discount per litre / gallon"], ["pct", "Percentage of provider discount"]];
const PARTS: Record<string, number> = { WEEKLY: 4, BIWEEKLY: 2, SEMI_MONTHLY: 2, MONTHLY: 1 };
const PER_YEAR: Record<string, number> = { WEEKLY: 52, BIWEEKLY: 26, SEMI_MONTHLY: 24, MONTHLY: 12 };
const EXTRA: Record<string, string> = { WEEKLY: "5th weekly pay in a month: $0", BIWEEKLY: "3rd biweekly pay in a month: $0 (twice a year)", SEMI_MONTHLY: "no extra pay", MONTHLY: "no extra pay" };

const money = (c: number) => "$" + (c / 100).toLocaleString("en-CA", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const cents = (v: unknown) => Math.round(parseFloat(String(v ?? "").replace(/,/g, "")) * 100) || 0;
const calc = (text: string, open = false) => <div className={open ? "calc open" : "calc"}>{text}</div>;

/** Payroll MASTER §3C: how a recurring bill is split. Display only. */
function schedule(amount: unknown, per: string | null | undefined, freq: string | null | undefined, due?: string | null, total?: unknown) {
  const c = cents(amount);
  if (!c || !per) return null;
  if (per !== "per month") return calc(`= ${money(c)} once, on the first pay on or after the due date${due ? ` (${due})` : " — enter the due date"}`);
  if (!freq) return calc("Pick the pay frequency above", true);
  const n = PARTS[freq], part = Math.floor(c / n), last = c - part * (n - 1);
  const stop = cents(total) ? ` · stops at ${money(cents(total))}` : "";
  const head = part === last ? `= ${money(part)} on ${n === 1 ? "the first pay" : `the first ${n} pays`} of the month` : `= ${money(part)} × ${n - 1} + ${money(last)} on the last part`;
  return calc(`${head} · ${EXTRA[freq]}${stop}`);
}

/** Payroll MASTER §3B row 4: insurance has its own timing. */
function insurance(line: DeductionLine, freq: string | null | undefined) {
  const c = cents(line.amount);
  if (!c || !line.per) return null;
  if (!freq) return calc("Pick the pay frequency above", true);
  if (line.per === "per year") {
    const n = PER_YEAR[freq], part = Math.floor(c / n), last = c - part * (n - 1);
    return calc(`= ${money(part)} every pay${last !== part ? `, ${money(last)} on the last pay of the year` : ""} · ${n} pays · year total ${money(c)}`);
  }
  if (line.mode === "split") return schedule(line.amount, line.per, freq);
  if (!line.due_day) return calc("Pick the due day", true);
  return calc(`= ${money(c)} once a month, on the last pay on or before day ${line.due_day} of the month · other pays $0 · year ${money(c * 12)}`);
}

/** Payroll MASTER §3D: payday weekday in the period's last week + hold weeks. Display only. */
function firstPayday(t: HiringTerms) {
  if (!t.start_date) return calc("Enter the start date above");
  if (!t.payday) return calc("Pick the payday", true);
  const start = new Date(`${t.start_date}T12:00:00`);
  start.setDate(start.getDate() - ((start.getDay() + 6) % 7));
  const end = new Date(start);
  end.setDate(end.getDate() + (t.frequency === "BIWEEKLY" ? 14 : 7) - 1);
  const pay = new Date(end);
  pay.setDate(pay.getDate() - 7 + t.payday + (t.hold_weeks ?? 1) * 7);
  if (pay.getDay() === 0) pay.setDate(pay.getDate() - 2);
  else if (pay.getDay() === 6) pay.setDate(pay.getDate() - 1);
  const f = (d: Date) => d.toLocaleDateString("en-CA", { weekday: "short", month: "short", day: "numeric", year: "numeric" });
  return calc(`${f(pay)} · pays ${f(start)} – ${f(end)}`);
}

const F = ({ label, children }: { label: ReactNode; children: ReactNode }) => (
  <div className="f"><label>{label}</label>{children}</div>
);

/** Terms saved before the province was stored as its code. */
const withProvinceCode = (terms: HiringTerms): HiringTerms =>
  terms.province === "Ontario" ? { ...terms, province: "ON" } : terms;

export default function CompensationStep({ applicationId, state, onSaved }: {
  applicationId: number; state: HiringState; onSaved: (next: HiringState) => void;
}) {
  const [t, setT] = useState<HiringTerms>(withProvinceCode(state.terms));
  const [open, setOpen] = useState(true);
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState<{ ok: boolean; text: string } | null>(null);
  useEffect(() => setT(withProvinceCode(state.terms)), [state]);

  const set = (patch: Partial<HiringTerms>) => { setT((old) => ({ ...old, ...patch })); setNote(null); };
  const driver = state.role === "DRIVER";
  const setup = !driver ? "emp" : t.pay_type === "payroll" ? "emp" : t.pay_type ?? null;
  const methods: (keyof typeof METHODS)[] = setup === "emp" ? (driver ? ["mile", "hour"] : ["hour", "salary"]) : setup === "inc" ? ["mile"] : setup === "oo" ? ["mile", "comm"] : [];
  const method = methods.length === 1 ? methods[0] : t.method && methods.includes(t.method) ? t.method : null;
  // Each part appears once the choice before it is made. Only long haul has teams.
  const detailsReady = !driver || !!(t.driving_kind && (t.driving_kind !== "long_haul" || t.team));
  const paid = !!(setup && method && detailsReady);
  const setDrivingKind = (kind: HiringTerms["driving_kind"]) => set({
    driving_kind: kind,
    team: !kind ? null : kind !== "long_haul" ? "no" : t.driving_kind === "long_haul" ? t.team : null,
  });
  const corp = setup === "inc" || setup === "oo";
  const editable = state.stage >= 3 && state.stage < 5;  // an offer that is out or signed locks the terms
  const offer = state.offer ?? null;
  const offerOut = offer && (offer.status === "sent" || offer.status === "accepted") && state.stage < 7;
  let n = 0;
  const head = (title: string, hint?: ReactNode) => (
    <div className="sh"><span className="num">{++n}</span><span className="st">{title}</span>{hint ? <span className="hint">{hint}</span> : null}</div>
  );
  const input = (key: keyof HiringTerms, placeholder: string, type = "text") => (
    <input type={type} placeholder={placeholder} aria-label={key} value={(t[key] as string | null) ?? ""} onChange={(e) => set({ [key]: e.target.value || null } as Partial<HiringTerms>)} />
  );
  const select = (key: keyof HiringTerms, options: [string, string][], placeholder: string | null = "Choose…") => (
    <select aria-label={key} value={String(t[key] ?? "")} onChange={(e) => set({ [key]: e.target.value || null } as Partial<HiringTerms>)}>
      {placeholder !== null ? <option value="">{placeholder}</option> : null}
      {options.map(([v, label]) => <option key={v} value={v}>{label}</option>)}
    </select>
  );
  const money$ = (key: keyof HiringTerms, placeholder: string) => <div className="pre"><span>$</span>{input(key, placeholder)}</div>;
  const dates: [string, string][] = [...Array.from({ length: 31 }, (_, i) => [String(i + 1), String(i + 1)] as [string, string]), ["Last day", "Last day"]];
  const weekly = t.frequency === "WEEKLY" || t.frequency === "BIWEEKLY";

  const line = (key: DeductionLine["key"]): DeductionLine => t.deductions.find((d) => d.key === key) ?? (key === "insurance" ? { key, per: "per month", mode: "once" } : { key });
  const setLine = (key: DeductionLine["key"], patch: Partial<DeductionLine>) =>
    set({ deductions: [...t.deductions.filter((d) => d.key !== key), { ...line(key), ...patch }] });
  const lineInput = (d: DeductionLine, field: "amount" | "due_date", placeholder: string, type = "text") => (
    <input type={type} aria-label={`${d.key} ${field}`} placeholder={placeholder} value={d[field] ?? ""} onChange={(e) => setLine(d.key, { [field]: e.target.value || null })} />
  );
  const lineSelect = (d: DeductionLine, field: "per" | "mode" | "due_day", options: [string, string][], placeholder: string | null, width: number) => (
    <select aria-label={`${d.key} ${field}`} style={{ width }} value={String(d[field] ?? "")} onChange={(e) => setLine(d.key, { [field]: e.target.value ? (field === "due_day" ? Number(e.target.value) : e.target.value) : null })}>
      {placeholder !== null ? <option value="">{placeholder}</option> : null}
      {options.map(([v, label]) => <option key={v} value={v}>{label}</option>)}
    </select>
  );

  const amountCell = (def: (typeof DED)[number], d: DeductionLine) => {
    if (d.payer !== "oo") return <span className="dim">Company cost</span>;
    if (def.kind === "actual") return <span className="dim">{def.text} · no amount at hiring</span>;
    if (def.kind === "fuel") return (
      <select aria-label="fuel option" style={{ maxWidth: 320 }} value={t.fuel_option ?? ""} onChange={(e) => set({ fuel_option: (e.target.value || null) as HiringTerms["fuel_option"] })}>
        <option value="">Choose fuel discount…</option>
        {FUEL.map(([v, label]) => <option key={v} value={v}>{label}</option>)}
      </select>
    );
    const pers = (def.kind === "ins" ? ["per month", "per year"] : PERS).map((p) => [p, p] as [string, string]);
    return (
      <>
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap", maxWidth: 560 }}>
          <div className="pre" style={{ width: 120 }}><span>$</span>{lineInput(d, "amount", "1,500")}</div>
          {lineSelect(d, "per", pers, "per…", 130)}
          {def.kind === "ins" && d.per === "per month"
            ? lineSelect(d, "due_day", dates.slice(0, 31).map(([v]) => [v, `Day ${v}`]), "Due day…", 120)
            : def.kind === "ins" || (d.per && d.per !== "per month") ? <div style={{ width: 150 }}>{lineInput(d, "due_date", "", "date")}</div> : null}
          {def.kind === "ins" && d.per === "per month" ? lineSelect(d, "mode", [["once", "Once a month, pay before due"], ["split", "Split across pays"]], null, 210) : null}
        </div>
        {def.kind === "ins" ? insurance(d, t.frequency) : schedule(d.amount, d.per, t.frequency, d.due_date)}
      </>
    );
  };

  async function save() {
    setBusy(true);
    setNote(null);
    try {
      const next = await saveHiringTerms(applicationId, { ...t, method });
      onSaved(next);
      setNote({ ok: true, text: next.missing.length ? `Saved. Still needed before final approval: ${next.missing.join(" ")}` : "Saved. Ready for final approval." });
    } catch (err) {
      setNote({ ok: false, text: err instanceof Error ? err.message : "Save failed." });
    } finally {
      setBusy(false);
    }
  }

  async function offerAction(run: () => Promise<HiringState>, done: (next: HiringState) => string) {
    setBusy(true);
    setNote(null);
    try {
      const next = await run();
      onSaved(next);
      setNote({ ok: next.offer?.email_status !== "failed", text: done(next) });
    } catch (err) {
      let text = err instanceof Error ? err.message : "That did not work.";
      try { const d = JSON.parse(text).detail; if (typeof d === "string") text = d; } catch { /* plain text */ }
      setNote({ ok: false, text });
    } finally {
      setBusy(false);
    }
  }

  const sentText = (next: HiringState) => next.offer?.email_status === "failed"
    ? "The offer is saved but the email could not be sent. Press RESEND."
    : `Offer emailed to ${next.offer?.sent_to}.`;

  async function viewAgreement() {
    const tab = window.open("", "_blank");
    try {
      const url = await offerPdfUrl(applicationId);
      if (tab) tab.location.href = url;
    } catch {
      tab?.close();
      setNote({ ok: false, text: "Could not open the agreement." });
    }
  }

  const header = (
    <button type="button" className="ph" aria-expanded={open} onClick={() => setOpen(!open)}>
      <span className="ic">💰</span><span className="t">Step 6 — Compensation</span><span className="ch">▼</span>
    </button>
  );

  return (
    <div className={open ? "hc open" : "hc"}>
      {header}
      {open ? (
        <div className="pb">
          <div className="stages">
            {STAGES.map((label, i) => (
              <span key={label} className={i + 1 < state.stage ? "done" : i + 1 === state.stage ? "now" : ""}>{i + 1} · {label}</span>
            ))}
          </div>
          {state.stage < 3 ? (
            <div className="todo">Compensation opens when HR approves the application (stage 3). The application is still a draft — no Person exists until the final approval.</div>
          ) : (
            <fieldset disabled={!editable || busy}>
              <div className="step">
                {head("Pay type", driver ? <>Applicant picked: <b>{state.applicant_pick ? PICKS[state.applicant_pick] : "—"}</b> · you can change it</> : undefined)}
                {driver ? (
                  <div className="chips">
                    {(Object.keys(PICKS) as (keyof typeof PICKS)[]).map((k) => (
                      <button type="button" key={k} className={t.pay_type === k ? "chip on" : "chip"} onClick={() => set({ pay_type: k, method: null })}>{PICKS[k]}</button>
                    ))}
                  </div>
                ) : (
                  <div><span className="chip on" style={{ cursor: "default" }}>Employee</span><span className="note" style={{ marginLeft: 10 }}>Every role other than Driver is paid as an employee.</span></div>
                )}
              </div>

              {setup && driver ? (
                <div className="step">
                  {head("Driver details", "Drivers only")}
                  <div className="grid">
                    <F label="Kind of driving">
                      <select aria-label="driving_kind" value={t.driving_kind ?? ""} onChange={(e) => setDrivingKind((e.target.value || null) as HiringTerms["driving_kind"])}>
                        <option value="">Choose…</option><option value="long_haul">Long haul</option><option value="city_local">City / local</option><option value="shunt_yard">Shunt / yard</option>
                      </select>
                    </F>
                    {t.driving_kind === "long_haul" ? <F label="Team">{select("team", [["no", "Single driver"], ["primary", "Team — primary"], ["co_driver", "Team — co-driver"]])}</F> : null}
                    {detailsReady ? (
                      <>
                        <F label="Licence class">{input("licence_class", "AZ")}</F>
                        <F label="Probation">
                          <select aria-label="probation_days" value={t.probation_days ?? ""} onChange={(e) => set({ probation_days: e.target.value ? (Number(e.target.value) as 30 | 60 | 90) : null })}>
                            <option value="">No probation</option><option value={30}>30 days</option><option value={60}>60 days</option><option value={90}>90 days</option>
                          </select>
                        </F>
                        {setup === "oo" ? <F label="Brings own trailer">{select("own_trailer", [["no", "No"], ["yes", "Yes"]])}</F> : null}
                      </>
                    ) : null}
                  </div>
                </div>
              ) : null}

              {setup && detailsReady ? (
                <div className="step">
                  {head("How is he paid")}
                  <div className="chips">
                    {methods.map((m) => <button type="button" key={m} className={method === m ? "chip on" : "chip"} onClick={() => set({ method: m })}>{METHODS[m]}</button>)}
                  </div>
                  {method === "mile" ? (
                    <div className="grid">
                      <F label="Pay currency">{select("currency", [["CAD", "CAD"], ["USD", "USD"]])}</F>
                      <F label="Rate per mile">{money$("rate_per_mile", "0.65")}</F>
                      <F label="Empty miles">{select("empty_miles", [["paid", "Paid"], ["no", "Not paid"]])}</F>
                      {t.empty_miles === "paid" ? <F label="Empty mile rate">{money$("empty_rate", "same or different")}</F> : null}
                      <F label="Miles counted by"><input value="Google miles" disabled /></F>
                    </div>
                  ) : null}
                  {method === "hour" ? <div className="grid"><F label="Pay currency">{select("currency", [["CAD", "CAD"], ["USD", "USD"]])}</F><F label="Rate per hour">{money$("hourly_rate", "25.00")}</F></div> : null}
                  {method === "salary" ? <div className="grid"><F label="Pay currency">{select("currency", [["CAD", "CAD"], ["USD", "USD"]])}</F><F label="Yearly salary">{money$("salary", "60,000")}</F></div> : null}
                  {method === "comm" ? (
                    <>
                      <div className="grid"><F label="Pay currency">{select("currency", [["CAD", "CAD"], ["USD", "USD"]])}</F><F label="Company Commission (%)"><div className="suf">{input("commission_pct", "10")}<span>% of customer rate</span></div></F></div>
                      <div className="note">Gross = <b>customer rate</b> on the load, not the RC (broker) rate.</div>
                    </>
                  ) : null}
                  {paid && driver && method === "mile" ? (
                    <>
                      <div className="grid">
                        <F label="Detention rate"><div className="suf">{input("detention_rate", "25.00")}<span>$ per hour</span></div></F>
                        <F label="Stop pay"><div className="suf">{input("stop_pay", "50.00")}<span>$ per extra stop</span></div></F>
                      </div>
                      <div className="note">Drivers only. Rates are agreed here; Payroll calculates them from the loads.</div>
                    </>
                  ) : null}
                </div>
              ) : null}

              {paid ? (
                <div className="step">
                  {head("Pay schedule", "Payroll MASTER §3D")}
                  <div className="grid">
                    <F label={<>Hire date <span style={{ color: "var(--heading)" }}>· required at final approval</span></>}>{input("hire_date", "", "date")}</F>
                    <F label={<>Start date <span style={{ color: "var(--heading)" }}>· required at final approval</span></>}>{input("start_date", "", "date")}</F>
                    <F label="Pay frequency">{select("frequency", [["WEEKLY", "Weekly"], ["BIWEEKLY", "Biweekly"], ["SEMI_MONTHLY", "Semi-monthly"], ["MONTHLY", "Monthly"]])}</F>
                  </div>
                  {t.frequency ? (
                    <div className="paybox">
                      {weekly ? (
                        <F label="Payday">
                          <div className="days">
                            {["M", "T", "W", "T", "F", "S", "S"].map((d, i) => (
                              <b key={i} className={t.payday === i + 1 ? "on" : ""} onClick={() => editable && set({ payday: i + 1 })}>{d}</b>
                            ))}
                          </div>
                        </F>
                      ) : null}
                      {t.frequency === "SEMI_MONTHLY" ? <><F label="First payday of month">{select("payday_first", dates, "Date…")}</F><F label="Second payday of month">{select("payday_second", dates, "Date…")}</F></> : null}
                      {t.frequency === "MONTHLY" ? <F label="Payday">{select("payday_first", dates, "Date…")}</F> : null}
                      <F label="Paid in arrears">
                        <select aria-label="hold_weeks" value={t.hold_weeks ?? 1} onChange={(e) => set({ hold_weeks: Number(e.target.value) })}>
                          <option value={0}>Not behind</option><option value={1}>One week</option><option value={2}>Two weeks</option>
                        </select>
                      </F>
                      {weekly ? <F label="First payday">{firstPayday(t)}</F> : null}
                    </div>
                  ) : null}
                </div>
              ) : null}

              {paid && setup === "emp" ? (
                <div className="step">
                  {head("Employee pay rules", "Employees only · Payroll MASTER §3E")}
                  <div className="grid">
                    <F label="Overtime">{select("overtime", [["none", "No overtime"], ["40", "After 40 h / week"], ["44", "After 44 h / week"], ["50", "After 50 h / week"], ["60", "After 60 h / week"]])}</F>
                    <F label="Overtime rate"><input value="1.5 ×" disabled /></F>
                    <F label="Province of employment">{select("province", [["ON", "Ontario"], ["Federal", "Federal (Canada Labour Code)"], ["Other", "Other province…"]])}</F>
                    <F label="Vacation pay"><div className="suf">{input("vacation_pct", "4")}<span>% of wages</span></div></F>
                    <F label="Vacation time"><div className="suf">{input("vacation_weeks", "2")}<span>weeks per year</span></div></F>
                    {t.vacation_pct ? <F label="Vacation pay method">{select("vacation_method", [["accrue", "Accrue — pay when taken"], ["every_pay", "Pay every pay"]])}</F> : null}
                    <F label="CPP">{select("cpp", [["deduct", "Deduct"], ["exempt", "Exempt"]], null)}</F>
                    <F label="EI">{select("ei", [["deduct", "Deduct"], ["exempt", "Exempt"]], null)}</F>
                  </div>
                  <div className="note">SIN and date of birth come from the application (Personal Information and driver's licence). TD1 claims (basic, dependants, extra tax) come from the person's own TD1 forms sent with the offer — not typed here; none returned = basic personal amount.</div>
                  <div className="note">Legal minimums: overtime Ontario 44 h · local cartage 50 h · highway transport 60 h (hours responsible for the truck). Vacation Ontario 4% and 2 weeks (6% and 3 weeks from 5 years) · federal 4% / 6% after 5 years / 8% after 10 years. Lower % or later overtime than the law is refused.</div>
                </div>
              ) : null}

              {paid ? (
                <div className="step">
                  {head("Pay to", corp ? "Paid to his corporation · T4A at year end" : "Paid to him · T4 at year end")}
                  {setup === "inc" ? (
                    <div className="grid">
                      {([["corporation_legal_name", "Corporation legal name"], ["business_number", "Business number (BN)"], ["hst_number", "HST number (if registered)"]] as const).map(([key, label]) => (
                        <F key={key} label={label}><input aria-label={key} value={t[key] ?? state.corporation[key] ?? ""} onChange={(e) => set({ [key]: e.target.value })} /></F>
                      ))}
                    </div>
                  ) : setup === "oo" ? (
                    <div className="grid">
                      <F label="Corporation legal name · from application"><input value={state.corporation.corporation_legal_name ?? ""} disabled /></F>
                      <F label="Business number (BN) · from application"><input value={state.corporation.business_number ?? ""} disabled /></F>
                      <F label="HST number · from application"><input value={state.corporation.hst_number ?? ""} disabled /></F>
                    </div>
                  ) : null}
                  <div className="note"><b>{corp ? "Corporation's bank" : "His bank"}</b>: filled in by the person on the offer page (optional — no bank = paid by cheque). Account holder: <span>{(corp ? state.corporation.corporation_legal_name ?? "—" : state.applicant_name) + " (from application)"}</span>.</div>
                  <div className="note">{corp ? "No CPP, EI or income tax deducted. If the corporation is HST-registered, HST is added on top of his pay, not taken from it. Fees reported on T4A box 048." : "CPP, EI and income tax are deducted (employee pay rules)."}</div>
                </div>
              ) : null}

              {paid && driver ? (
                <div className="step">
                  {head("Escrow", "Drivers only · Payroll MASTER §3B row 11")}
                  <div className="chips">
                    <button type="button" className={t.escrow === "no" ? "chip on" : "chip"} onClick={() => set({ escrow: "no" })}>No escrow</button>
                    <button type="button" className={t.escrow === "yes" ? "chip on" : "chip"} onClick={() => set({ escrow: "yes" })}>Escrow</button>
                  </div>
                  {t.escrow === "yes" ? (
                    <>
                      <div className="esc" style={{ display: "flex", gap: 8, maxWidth: 520, marginTop: 12 }}>
                        <div style={{ width: 150 }}>{money$("escrow_total", "total to hold")}</div>
                        <div style={{ flex: 1 }}>{money$("escrow_amount", "400")}</div>
                        <div style={{ width: 140 }} className="f">{select("escrow_per", PERS.map((p) => [p, p]), "per…")}</div>
                      </div>
                      {schedule(t.escrow_amount, t.escrow_per, t.frequency, null, t.escrow_total)}
                    </>
                  ) : null}
                </div>
              ) : null}

              {paid && setup === "oo" ? (
                <div className="step">
                  {head("Deductions", "Owner-operator only · who pays each one")}
                  <table>
                    <thead><tr><th style={{ width: "18%" }}>Item</th><th style={{ width: "28%", whiteSpace: "nowrap" }}>Who pays</th><th>Bill amount &nbsp;·&nbsp; per</th></tr></thead>
                    <tbody>
                      {DED.flatMap((def) => {
                        const d = line(def.key);
                        const row = (
                          <tr key={def.key}>
                            <td>{def.name}</td>
                            <td>
                              <span className="who">
                                <b className={d.payer === "company" ? "on" : ""} role="button" aria-label={`${def.key} company`} onClick={() => editable && setLine(def.key, { payer: "company" })}>Company</b>
                                <b className={d.payer === "oo" ? "on" : ""} role="button" aria-label={`${def.key} owner-operator`} onClick={() => editable && setLine(def.key, { payer: "oo" })}>Owner-operator</b>
                              </span>
                            </td>
                            <td>{d.payer ? amountCell(def, d) : <span className="dim">—</span>}</td>
                          </tr>
                        );
                        if (def.kind !== "fuel" || d.payer !== "oo" || (t.fuel_option !== "fixed" && t.fuel_option !== "pct")) return [row];
                        return [row, (
                          <tr key="fuel-sub" className="sub">
                            <td />
                            <td className="dim">{t.fuel_option === "fixed" ? "Discount per" : "Share of provider discount"}</td>
                            <td>{t.fuel_option === "fixed" ? (
                              <div style={{ display: "flex", gap: 8, maxWidth: 320 }}>
                                <div style={{ flex: 1 }}>{money$("fuel_value", "0.05")}</div>
                                <div style={{ width: 110 }}>{select("fuel_unit", [["litre", "litre"], ["gallon", "gallon"]], "…")}</div>
                              </div>
                            ) : <div className="suf" style={{ maxWidth: 220 }}>{input("fuel_value", "50")}<span>%</span></div>}</td>
                          </tr>
                        )];
                      })}
                    </tbody>
                  </table>
                </div>
              ) : null}

              {paid && !offerOut ? (
                <div className="save">
                  <button type="button" className="plain" onClick={() => void save()} disabled={!editable || busy}>SAVE</button>
                  <button type="button" disabled={!editable || busy} onClick={() => void offerAction(async () => { await saveHiringTerms(applicationId, { ...t, method }); return sendOffer(applicationId); }, sentText)}>SEND OFFER</button>
                </div>
              ) : null}
            </fieldset>
          )}
          {offer ? (
            <div className="step">
              <div>
                <b>Offer {offer.number} v{offer.version}</b>{" — "}
                {offer.status === "sent" ? `sent to ${offer.sent_to}, waiting for signature (valid until ${offer.expires_on})`
                  : offer.status === "accepted" ? `signed by ${offer.signer_name} on ${offer.signed_at ? new Date(offer.signed_at).toLocaleString("en-CA") : ""}`
                  : offer.status === "declined" ? `declined${offer.declined_reason ? `: ${offer.declined_reason}` : ""}`
                  : offer.status}
                {offer.status === "sent" && offer.email_status === "failed" ? " · email failed" : ""}
              </div>
              <div className="save">
                <button type="button" className="plain" onClick={() => void viewAgreement()}>VIEW AGREEMENT</button>
                {offer.status === "sent" ? <button type="button" className="plain" disabled={busy} onClick={() => void offerAction(() => resendOffer(applicationId), sentText)}>RESEND</button> : null}
                {offerOut ? <button type="button" className="plain" disabled={busy} onClick={() => window.confirm("Withdraw this offer? The link will stop working.") && void offerAction(() => withdrawOffer(applicationId), () => "Offer withdrawn. The pay terms can be edited again.")}>WITHDRAW</button> : null}
              </div>
            </div>
          ) : null}
          {note ? <div className="note" role="status" style={{ color: note.ok ? "var(--green)" : "var(--red)" }}>{note.text}</div> : null}
        </div>
      ) : null}
    </div>
  );
}
