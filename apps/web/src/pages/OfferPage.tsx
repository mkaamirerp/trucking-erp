/** The applicant reads the agreement and signs or declines it, through the emailed link. Wording is the owner's
 * (docs/owner_instructions/2026-12-11-company-driver-agreement-wording.md). */
import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { answerApplicantOffer, applicantOfferPdfUrl, getApplicantOffer, type ApplicantOffer } from "../api";

function message(err: unknown) {
  const text = err instanceof Error ? err.message : "Something went wrong.";
  try {
    const detail = JSON.parse(text).detail;
    return typeof detail === "string" ? detail : text;
  } catch {
    return text;
  }
}

export default function OfferPage() {
  const token = useSearchParams()[0].get("token") ?? "";
  const [offer, setOffer] = useState<ApplicantOffer | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [agreed, setAgreed] = useState(false);
  const [name, setName] = useState("");
  const [busy, setBusy] = useState(false);
  const [declining, setDeclining] = useState(false);
  const [reason, setReason] = useState("");

  useEffect(() => {
    getApplicantOffer(token).then(setOffer).catch((e) => setError(message(e)));
  }, [token]);

  async function answer(action: "sign" | "decline") {
    setBusy(true);
    setError(null);
    try {
      await answerApplicantOffer(token, action, action === "sign" ? { signer_name: name, consent: agreed } : { reason });
      setOffer(await getApplicantOffer(token));
    } catch (e) {
      setError(message(e));
    } finally {
      setBusy(false);
    }
  }

  const pdf = applicantOfferPdfUrl(token);

  return (
    <div className="min-h-screen bg-slate-100 px-4 py-8 text-slate-900">
      <div className="mx-auto max-w-3xl space-y-4">
        {!offer ? (
          <p className="rounded-lg bg-white p-6">{error ?? "Loading…"}</p>
        ) : (
          <>
            <h1 className="text-xl font-bold">Your offer from {offer.company}</h1>
            <a href={pdf} target="_blank" rel="noreferrer" className="inline-block rounded-lg border border-slate-400 bg-white px-4 py-2 font-semibold">
              Open the agreement (PDF)
            </a>
            <iframe key={offer.status} title="Agreement" src={pdf} className="hidden h-[70vh] w-full rounded-lg border border-slate-300 bg-white sm:block" />
            {offer.status === "accepted" ? (
              <p className="rounded-lg bg-green-100 p-6 font-semibold text-green-900">You signed this agreement. Open the PDF above to keep a copy.</p>
            ) : offer.status === "declined" ? (
              <p className="rounded-lg bg-white p-6 font-semibold">You declined this offer.</p>
            ) : declining ? (
              <div className="space-y-3 rounded-lg bg-white p-6">
                <h2 className="text-lg font-bold">Decline this offer</h2>
                <label className="block">
                  <span className="text-sm font-semibold">Why are you declining?</span>
                  <textarea value={reason} onChange={(e) => setReason(e.target.value)} rows={4} maxLength={1000} placeholder="For example: the pay rate is not what we agreed." className="mt-1 w-full rounded-lg border border-slate-400 bg-white px-3 py-2 text-slate-900" />
                </label>
                {error ? <p className="text-red-700">{error}</p> : null}
                <div className="flex gap-3">
                  <button type="button" disabled={busy || !reason.trim()} onClick={() => void answer("decline")} className="rounded-lg bg-slate-900 px-5 py-2 font-semibold text-white disabled:opacity-40">
                    Decline offer
                  </button>
                  <button type="button" disabled={busy} onClick={() => setDeclining(false)} className="rounded-lg border border-slate-400 px-5 py-2 font-semibold">
                    Back
                  </button>
                </div>
              </div>
            ) : (
              <div className="space-y-3 rounded-lg bg-white p-6">
                <h2 className="text-lg font-bold">Sign this agreement</h2>
                <p>Read the agreement above before you sign. Your typed name is your legal signature.</p>
                <label className="flex items-start gap-3">
                  <input type="checkbox" className="mt-1 h-5 w-5" checked={agreed} onChange={(e) => setAgreed(e.target.checked)} />
                  <span>{offer.consent_text}</span>
                </label>
                <label className="block">
                  <span className="text-sm font-semibold">Type your full legal name</span>
                  <input value={name} onChange={(e) => setName(e.target.value)} placeholder={offer.name} autoComplete="name" className="mt-1 w-full rounded-lg border border-slate-400 bg-white px-3 py-2 text-slate-900" />
                </label>
                {error ? <p className="text-red-700">{error}</p> : null}
                <div className="flex gap-3">
                  <button type="button" disabled={busy || !agreed || !name.trim()} onClick={() => void answer("sign")} className="rounded-lg bg-slate-900 px-5 py-2 font-semibold text-white disabled:opacity-40">
                    Sign agreement
                  </button>
                  <button type="button" disabled={busy} onClick={() => setDeclining(true)} className="rounded-lg border border-slate-400 px-5 py-2 font-semibold">
                    Decline
                  </button>
                </div>
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
}
