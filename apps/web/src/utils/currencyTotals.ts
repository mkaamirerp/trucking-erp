export type CurrencyAmount = { currency: string | null; amount: string };

/** "CAD 200.00 · USD 600.00". Never adds one currency to another. */
export function formatCurrencyTotals(totals: CurrencyAmount[]): string {
  return totals
    .map((t) => {
      const n = Number(t.amount);
      const amount = Number.isFinite(n)
        ? n.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })
        : t.amount;
      return `${t.currency ?? "currency not recorded"} ${amount}`;
    })
    .join(" · ");
}
