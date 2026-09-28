import { useSearchParams } from 'react-router'

import type { DashboardRange } from '../types'

export const RANGE_OPTIONS: { value: DashboardRange; days: number; label: string }[] = [
  { value: '7d', days: 7, label: 'Last 7 days' },
  { value: '30d', days: 30, label: 'Last 30 days' },
  { value: '90d', days: 90, label: 'Last 90 days' },
]

const DEFAULT_RANGE: DashboardRange = '30d'
const DAY_MS = 86_400_000

export function rangeDays(range: DashboardRange): number {
  return RANGE_OPTIONS.find((option) => option.value === range)?.days ?? 30
}

const dateFormat = new Intl.DateTimeFormat('en-US', {
  month: 'short',
  day: 'numeric',
  year: 'numeric',
})

/** "Aug 25, 2026 – Sep 24, 2026": the `days` ending at `end`. */
export function formatRangeDates(range: DashboardRange, end: Date = new Date()): string {
  const start = new Date(end.getTime() - rangeDays(range) * DAY_MS)
  return `${dateFormat.format(start)} – ${dateFormat.format(end)}`
}

/** The dashboard range, kept in the URL (`?range=30d`); unknown values fall back to 30 days. */
export function useDashboardRange(): [DashboardRange, (range: DashboardRange) => void] {
  const [params, setParams] = useSearchParams()
  const raw = params.get('range')
  const range = RANGE_OPTIONS.find((option) => option.value === raw)?.value ?? DEFAULT_RANGE
  const setRange = (next: DashboardRange) => {
    setParams(
      (current) => {
        current.set('range', next)
        return current
      },
      { replace: true },
    )
  }
  return [range, setRange]
}
