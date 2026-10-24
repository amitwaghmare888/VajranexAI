import { rate } from '../format'

interface RateBarsProps {
  title: string
  rows: readonly { label: string; value: number | null }[]
}

/**
 * One-series horizontal bars for rates (0 to 1): label, bar, value as text. The value is always
 * printed, so the bar is never the only carrier of the number.
 */
export function RateBars({ title, rows }: RateBarsProps) {
  return (
    <figure className="rounded-xl border bg-card px-5 py-4">
      <figcaption className="mb-3 text-sm font-medium">{title}</figcaption>
      <ul className="space-y-2">
        {rows.map((row) => (
          <li
            key={row.label}
            className="grid grid-cols-[minmax(0,10rem)_1fr_2.5rem] items-center gap-3 text-xs"
          >
            <span className="truncate text-muted-foreground" title={row.label}>
              {row.label}
            </span>
            <span className="h-2 rounded-full bg-surface-2" aria-hidden>
              <span
                className="block h-2 rounded-full bg-primary"
                style={{ width: `${String(Math.round((row.value ?? 0) * 100))}%` }}
              />
            </span>
            <span className="text-right font-mono tabular-nums">{rate(row.value)}</span>
          </li>
        ))}
      </ul>
    </figure>
  )
}
