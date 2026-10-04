/** "1 case", "3 cases": a count with its noun (`many` defaults to `one` plus "s"). */
export function plural(count: number, one: string, many = `${one}s`): string {
  return `${String(count)} ${count === 1 ? one : many}`
}
