/** Top of the application's right column while the newest offer is declined; a new offer replaces it. */
import type { OfferSummary } from "../../api";

export default function DeclinedOfferNotice({ offer }: { offer: OfferSummary | null | undefined }) {
  if (offer?.status !== "declined") return null;
  return (
    <div role="alert" style={{ border: "2px solid #dc2626", background: "rgba(220,38,38,0.12)", borderRadius: 12, padding: "16px 18px", marginBottom: 12 }}>
      <div style={{ fontWeight: 700, color: "#ef4444", textTransform: "uppercase", letterSpacing: 1, fontSize: 13 }}>Offer declined</div>
      <div style={{ marginTop: 8, fontSize: 13 }}>
        By <b>{offer.declined_by ?? "the applicant"}</b>
        {offer.declined_at ? ` on ${new Date(offer.declined_at).toLocaleString("en-CA")}` : ""}
      </div>
      <div style={{ marginTop: 8, fontSize: 14, whiteSpace: "pre-wrap", overflowWrap: "anywhere" }}>
        <b>Reason:</b> {offer.declined_reason || "No reason given."}
      </div>
      <div style={{ marginTop: 10, fontSize: 12, opacity: 0.75 }}>Fix the pay terms in Step 6 and press Send offer.</div>
    </div>
  );
}
