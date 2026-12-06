import { useRef } from "react";

const BASE = import.meta.env.VITE_API_BASE || "/api/v1";

/**
 * Shows a server-rendered pay page (pay run or statement) exactly as designed in docs/payroll/pay-statements-v1.html.
 * One source of truth for the markup and styles: app/services/pay_statement_view.py. Same origin, so the session applies.
 */
export default function PayPageFrame({ path, title }: { path: string; title: string }) {
  const ref = useRef<HTMLIFrameElement>(null);
  const fit = () => {
    const doc = ref.current?.contentDocument;
    if (ref.current && doc) ref.current.style.height = `${doc.documentElement.scrollHeight}px`;
  };
  return (
    <iframe
      ref={ref}
      title={title}
      src={`${BASE}${path}`}
      onLoad={fit}
      style={{ width: "100%", border: 0, minHeight: 600, background: "#0b1422", borderRadius: 12 }}
    />
  );
}
