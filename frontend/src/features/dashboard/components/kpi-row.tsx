import { StatCard, type DeltaTone } from '@/shared/ui/stat-card'

import type { DashboardSummary, Kpi } from '../types'

/** Which direction is good news for each KPI (colour follows meaning, not sign). */
type KpiKey = 'open_cases' | 'high_risk_cases' | 'confirmed_claims' | 'cross_case_links'

const KPIS: { key: KpiKey; label: string; up: DeltaTone }[] = [
  { key: 'open_cases', label: 'Open cases', up: 'neutral' },
  { key: 'high_risk_cases', label: 'High-risk cases', up: 'bad' },
  { key: 'confirmed_claims', label: 'Confirmed claims', up: 'good' },
  { key: 'cross_case_links', label: 'Cross-case links', up: 'neutral' },
]

function deltaOf(kpi: Kpi, days: number, up: DeltaTone) {
  const change = kpi.value - kpi.previous
  if (change === 0) return { text: `No change in ${String(days)} days`, tone: 'neutral' as const }
  const down: DeltaTone = up === 'good' ? 'bad' : up === 'bad' ? 'good' : 'neutral'
  const text = `${change > 0 ? '+' : ''}${String(change)} vs ${String(days)} days ago`
  return { text, tone: change > 0 ? up : down }
}

/** Four KPI cards; each delta compares with the value at the start of the period. */
export function KpiRow({ summary }: { summary: DashboardSummary | undefined }) {
  return (
    <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
      {KPIS.map(({ key, label, up }) => {
        const kpi = summary?.[key]
        return (
          <StatCard
            key={key}
            label={label}
            loading={!summary}
            value={kpi?.value ?? '—'}
            delta={
              summary && kpi && summary.total_cases > 0
                ? deltaOf(kpi, summary.period_days, up)
                : undefined
            }
            hint={summary?.total_cases === 0 ? 'No cases yet' : undefined}
          />
        )
      })}
    </div>
  )
}
