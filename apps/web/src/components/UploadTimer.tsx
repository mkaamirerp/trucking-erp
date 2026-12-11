import { useEffect, useState } from "react";

/** TEMPORARY (owner 2026-12-11): shows how long a licence photo takes, from picking it to the result. */
export type UploadTiming = { startedAt: number; endedAt?: number };

export default function UploadTimer({ timing }: { timing: UploadTiming | null }) {
  const [now, setNow] = useState(() => performance.now());
  const running = Boolean(timing) && timing?.endedAt === undefined;

  useEffect(() => {
    if (!running) return;
    const id = window.setInterval(() => setNow(performance.now()), 100);
    return () => window.clearInterval(id);
  }, [running]);

  if (!timing) return null;
  const seconds = Math.max(0, ((timing.endedAt ?? now) - timing.startedAt) / 1000).toFixed(1);
  return (
    <p style={{ textAlign: "center", fontWeight: 700, fontVariantNumeric: "tabular-nums", margin: "0 0 8px" }}>
      {running ? `⏱ ${seconds} s` : `⏱ Took ${seconds} s`}
    </p>
  );
}
