/** Display form of a North American number: +1 647 241 9696. Anything else is shown as stored.
 *  Mirrors app/services/text_normalize.format_phone. */
export function formatPhone(value: string | null | undefined): string {
  const text = (value ?? "").trim();
  if (!/^\+?[\d\s().-]+$/.test(text)) return text;
  let digits = text.replace(/\D/g, "");
  if (digits.length === 11 && digits.startsWith("1")) digits = digits.slice(1);
  else if (digits.length !== 10 || text.startsWith("+")) return text;
  return `+1 ${digits.slice(0, 3)} ${digits.slice(3, 6)} ${digits.slice(6)}`;
}
