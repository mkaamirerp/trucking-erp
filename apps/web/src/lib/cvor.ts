/** CVOR is stored as nine digits and shown as 197-668-807 (owner 2026-12-16). Anything else is returned unchanged. */
export function formatCvor(value: string | null | undefined): string {
  const s = (value ?? "").trim();
  return /^\d{9}$/.test(s) ? `${s.slice(0, 3)}-${s.slice(3, 6)}-${s.slice(6)}` : s;
}

export const isValidCvor = (value: string) => /^(\d{9}|\d{3}-\d{3}-\d{3})$/.test(value);
