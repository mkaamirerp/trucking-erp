import { useCallback, useEffect, useState } from "react";
import { listLoadPodEvidence, type LoadPodEvidence } from "@/api";
import { addPodReview, getPodReviews, type PodReview } from "@/payApi";

const button = "rounded border border-[var(--trk-border)] px-2 py-0.5 text-[10px] font-semibold text-[var(--trk-text)] disabled:opacity-45";

/** Clear or reject each POD file. Decisions are appended; the uploaded evidence is never changed. */
export default function PodReviewPanel({ loadId }: { loadId: number }) {
  const [files, setFiles] = useState<LoadPodEvidence[]>([]);
  const [reviews, setReviews] = useState<PodReview[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const refresh = useCallback(async () => {
    setError(null);
    try {
      const [evidence, decided] = await Promise.all([listLoadPodEvidence(loadId), getPodReviews(loadId)]);
      setFiles(evidence);
      setReviews(decided.items);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not load POD review");
    }
  }, [loadId]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const decide = async (podId: number, decision: "cleared" | "rejected") => {
    setBusy(true);
    try {
      await addPodReview(loadId, podId, decision);
      await refresh();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not save the review");
    } finally {
      setBusy(false);
    }
  };

  const latest = (podId: number) => [...reviews].reverse().find((r) => r.pod_evidence_id === podId);

  return (
    <div className="rounded border border-[var(--trk-border)]/80 bg-[var(--trk-surface)] px-2 py-1.5">
      <div className="mb-1 flex items-center gap-2">
        <span className="text-[9px] font-semibold uppercase text-[var(--trk-text-muted)]">POD review</span>
        <button type="button" className={button} onClick={() => void refresh()}>Refresh</button>
      </div>
      {error ? <div className="text-[9px] text-[var(--trk-danger)]">{error}</div> : null}
      {files.length === 0 ? <div className="text-[9px] text-[var(--trk-text-muted)]">No POD to review.</div> : null}
      {files.map((file) => {
        const review = latest(file.id);
        return (
          <div key={file.id} className="flex flex-wrap items-center gap-2 text-[9px] text-[var(--trk-text)]">
            <span>{file.original_filename ?? `POD #${file.id}`}</span>
            <span>{review ? `${review.decision} ${new Date(review.reviewed_at).toLocaleString()}` : "not reviewed"}</span>
            <button type="button" className={button} disabled={busy} onClick={() => void decide(file.id, "cleared")}>Clear POD</button>
            <button type="button" className={button} disabled={busy} onClick={() => void decide(file.id, "rejected")}>Reject POD</button>
          </div>
        );
      })}
    </div>
  );
}
