import { useSearchParams } from 'react-router'

import type { DashboardRange } from '../types'

export const RANGE_OPTIONS: { value: DashboardRange; days: number; label: string }[] = [
  { value: 'all', days: 0, label: 'All Time' },
  { value: '90d', days: 90, label: 'Last 90 Days' },
  { value: '30d', days: 30, label: 'Last 30 Days' },
  { value: '7d', days: 7, label: 'Last 7 Days' },
]

const DEFAULT_RANGE: DashboardRange = 'all'
const DAY_MS = 86_400_000

export function rangeDays(range: DashboardRange): number {
  return RANGE_OPTIONS.find((option) => option.value === range)?.days ?? 0
}

const dateFormat = new Intl.DateTimeFormat('en-US', {
  month: 'short',
  day: 'numeric',
  year: 'numeric',
})

/** "Nov 7, 2026 to Dec 7, 2026" for finite windows, or "All time" for workspace history. */
export function formatRangeDates(range: DashboardRange, end: Date = new Date()): string {
  if (range === 'all') return 'All time'
  const start = new Date(end.getTime() - rangeDays(range) * DAY_MS)
  return `${dateFormat.format(start)} to ${dateFormat.format(end)}`
}

/** The dashboard range, kept in the URL (`?range=all`); unknown values fall back to All Time. */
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
