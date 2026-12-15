import type { ReactNode } from "react";
import { TONE, type Tone } from "../../lib/billingFormat";

export const inputCls = "rounded border border-slate-700 bg-slate-900 px-2 py-1.5 text-slate-100 placeholder:text-slate-500";
export const primaryBtn = "rounded bg-indigo-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-indigo-500 disabled:cursor-not-allowed disabled:opacity-50";
export const ghostBtn = "rounded border border-slate-600 bg-transparent px-3 py-1.5 text-sm text-slate-200 hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-40";

export function Badge({ tone, children }: { tone: Tone; children: ReactNode }) {
  return <span className={`inline-block rounded-full border px-2 py-0.5 text-xs ${TONE[tone]}`}>{children}</span>;
}
export function Card({ title, children, className = "" }: { title?: string; children: ReactNode; className?: string }) {
  return (
    <section className={`rounded-lg border border-slate-800 bg-slate-950/60 p-4 ${className}`}>
      {title ? <h3 className="mb-2 text-xs font-medium uppercase tracking-wider text-slate-400">{title}</h3> : null}
      {children}
    </section>
  );
}
export function Kpi({ label, value, sub, tone }: { label: string; value: string; sub: string; tone?: "amber" | "red" | "sky" | "slate" }) {
  const c = tone === "amber" ? "text-amber-300" : tone === "red" ? "text-rose-300" : tone === "sky" ? "text-sky-300" : "text-white";
  return (
    <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-4" data-testid="kpi">
      <p className="text-xs uppercase tracking-wider text-slate-400">{label}</p>
      <p className={`mt-1 text-3xl font-semibold ${c}`}>{value}</p>
      <p className="mt-1 text-sm text-slate-400">{sub}</p>
    </div>
  );
}
export function Row({ k, children }: { k: string; children: ReactNode }) {
  return <div className="flex justify-between gap-4 py-0.5 text-sm"><span className="text-slate-400">{k}</span><span className="text-right text-slate-100">{children}</span></div>;
}
export function SectionTitle({ children }: { children: ReactNode }) {
  return <h2 className="mb-2 mt-8 text-xs font-medium uppercase tracking-wider text-slate-400">{children}</h2>;
}
