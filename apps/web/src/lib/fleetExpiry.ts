/**
 * The ONE expiry-warning rule (owner 2026-12-18), used by every Permits row, the Insurance expiry and the page header:
 *   expired = red · within 30 days = amber · no date = grey "not set" · otherwise OK.
 */
export type ExpiryLevel = "red" | "amber" | "grey" | "ok";
export type ExpiryStatus = { level: ExpiryLevel; chip: string; days: number | null };

const startOfDay = (d: Date) => new Date(d.getFullYear(), d.getMonth(), d.getDate());

export function expiryStatus(date: string | null | undefined, now: Date = new Date()): ExpiryStatus {
  const v = (date ?? "").slice(0, 10);
  if (!/^\d{4}-\d{2}-\d{2}$/.test(v)) return { level: "grey", chip: "Not set", days: null };
  const [y, m, d] = v.split("-").map(Number);
  const days = Math.round((new Date(y, m - 1, d).getTime() - startOfDay(now).getTime()) / 86_400_000);
  if (days < 0) return { level: "red", chip: "Expired", days };
  if (days <= 30) return { level: "amber", chip: days === 0 ? "Today" : `${days} day${days === 1 ? "" : "s"}`, days };
  return { level: "ok", chip: "OK", days };
}

export type ExpiryAlert = { level: Exclude<ExpiryLevel, "ok">; name: string; text: string };

/** Every non-OK item: red first, then amber, then grey (each group keeps its input order). */
export function expiryAlerts(items: { name: string; date: string | null | undefined }[], now: Date = new Date()): ExpiryAlert[] {
  const order = { red: 0, amber: 1, grey: 2 } as const;
  return items
    .map(({ name, date }) => ({ name, s: expiryStatus(date, now) }))
    .filter((x): x is { name: string; s: ExpiryStatus & { level: "red" | "amber" | "grey" } } => x.s.level !== "ok")
    .map(({ name, s }, i) => ({ i, level: s.level, name, text: s.level === "red" ? `${name} expired` : s.level === "amber" ? (s.days === 0 ? `${name} expires today` : `${name} expires in ${s.days} day${s.days === 1 ? "" : "s"}`) : `${name} not set` }))
    .sort((a, b) => order[a.level] - order[b.level] || a.i - b.i)
    .map(({ level, name, text }) => ({ level, name, text }));
}
