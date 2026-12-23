/** Format a backend UTC ISO timestamp for display; falls back to the raw value. */
export function formatDate(value: string | null | undefined): string {
  if (!value) return "—";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString();
}

/** Format a nullable percentage metric (null when the denominator was zero). */
export function formatPct(value: number | null | undefined): string {
  return value === null || value === undefined ? "N/A" : `${value}%`;
}
