import { StatCard } from '@/shared/ui/stat-card'

import type { DashboardSummary, Kpi } from '../types'
import { Sparkline } from './sparkline'

type KpiKey = 'open_cases' | 'high_risk_cases' | 'confirmed_claims' | 'cross_case_links'

/** Each card keeps one colour for its sparkline and delta (Stitch `investigator_dashboard`);
 * the sign in the text carries the direction, so colour is never the only signal. */
const KPIS: { key: KpiKey; label: string; color: string }[] = [
  { key: 'open_cases', label: 'Open cases', color: 'text-severity-confirmed' },
  { key: 'high_risk_cases', label: 'High-risk cases', color: 'text-severity-high' },
  { key: 'confirmed_claims', label: 'Confirmed claims', color: 'text-severity-confirmed' },
  { key: 'cross_case_links', label: 'Cross-case links', color: 'text-primary' },
]

function deltaText(delta: number): string {
  if (delta === 0) return 'No change vs prev period'
  return `${delta > 0 ? '+' : '−'}${String(Math.abs(delta))} vs prev period`
}

function trendLabel(kpi: Kpi, days: number): string {
  const first = kpi.series[0] ?? kpi.value
  return `Trend over the last ${String(days)} days: from ${String(first)} to ${String(kpi.value)}`
}

/** Four KPI cards; each delta compares with the value at the start of the period. */
export function KpiRow({ summary }: { summary: DashboardSummary | undefined }) {
  const hasCases = summary !== undefined && summary.total_cases > 0
  return (
    <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
      {KPIS.map(({ key, label, color }) => {
        const kpi = summary?.[key]
        return (
          <StatCard
            key={key}
            label={label}
            loading={!summary}
            value={kpi?.value ?? '—'}
            delta={hasCases && kpi ? { text: deltaText(kpi.delta), className: color } : undefined}
            hint={summary?.total_cases === 0 ? 'No cases yet' : undefined}
            sparkline={
              hasCases && kpi ? (
                <Sparkline
                  values={kpi.series}
                  label={trendLabel(kpi, summary.period_days)}
                  className={color}
                />
              ) : undefined
            }
          />
        )
      })}
    </div>
  )
}
