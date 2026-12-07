/**
 * Notes from the licence barcode parser (`license_extract_warnings` / `warnings`), shown for information only.
 * No checkbox, no blocking, no extra confirmation: the person reading the screen decides what to do.
 * Used by the Onboarding licence step and the People licence panel (one display, one parser).
 */

export type DlParserWarning = { code?: string; message?: string; field?: string };

export function dlParserWarningsFrom(value: unknown): DlParserWarning[] {
  if (!Array.isArray(value)) return [];
  return value.filter(
    (w): w is DlParserWarning => !!w && typeof w === "object" && typeof (w as DlParserWarning).message === "string",
  );
}

export default function DlParserWarnings({ warnings, className = "" }: { warnings: unknown; className?: string }) {
  const list = dlParserWarningsFrom(warnings);
  if (list.length === 0) return null;
  const messages = Array.from(new Set(list.map((w) => (w.message || "").trim()).filter(Boolean)));
  return (
    <div
      role="note"
      data-testid="dl-parser-warnings"
      className={`rounded-lg border px-4 py-3 text-sm ${className}`}
      style={{
        borderColor: "rgba(2, 132, 199, 0.45)",
        background: "rgba(2, 132, 199, 0.08)",
        color: "var(--trk-text, #e5e7eb)",
      }}
    >
      <div className="mb-1 font-semibold">Notes from the licence barcode (for information)</div>
      <ul className="list-disc space-y-0.5 pl-5">
        {messages.map((m) => (
          <li key={m}>{m}</li>
        ))}
      </ul>
    </div>
  );
}
