/** A rate in [0, 1] as "0.83", or "n/a" when it has no defined value. */
export function rate(value: number | null | undefined): string {
  return value == null ? 'n/a' : value.toFixed(2)
}
