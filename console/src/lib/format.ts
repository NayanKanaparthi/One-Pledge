// How contract values are written on screen (SPEC_DECISIONS 85). Formatting changes no value and
// computes nothing from another value.

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

/** True for a UUID, the only kind of id the console puts in a URL (SPEC 7; SPEC_DECISIONS 78). */
export function isUuid(value: string | null | undefined): value is string {
  return typeof value === "string" && UUID.test(value);
}

/** Integer cents as US dollars, by string arithmetic so nothing is rounded: 7500000000 is $75,000,000.00. */
export function formatCents(cents: number): string {
  const digits = String(Math.abs(cents)).padStart(3, "0");
  const dollars = digits.slice(0, -2).replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  return `${cents < 0 ? "-" : ""}$${dollars}.${digits.slice(-2)}`;
}

/** Basis points as a percent with two decimals: 8500 is 85.00%. */
export function formatBps(bps: number): string {
  const digits = String(bps).padStart(3, "0");
  return `${digits.slice(0, -2)}.${digits.slice(-2)}%`;
}
