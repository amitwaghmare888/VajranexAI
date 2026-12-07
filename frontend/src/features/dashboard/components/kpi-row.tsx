import { StatCard } from '@/shared/ui/stat-card'

import type { DashboardSummary } from '../types'

interface KpiDescriptor {
  key: 'open_cases' | 'high_risk_cases' | 'confirmed_claims' | 'cross_case_links'
  label: string
  dotClassName: string
  metaClassName: string
  formatMeta: (summary: DashboardSummary) => string
}

const KPIS: readonly KpiDescriptor[] = [
  {
    key: 'open_cases',
    label: 'Open Cases',
    dotClassName: 'bg-emerald-400',
    metaClassName: 'text-zinc-500',
    formatMeta: (summary) => {
      const stages = Object.values(summary.cases_per_stage).filter((count) => count > 0).length
      return `Across ${String(stages)} active kill chain stages`
    },
  },
  {
    key: 'high_risk_cases',
    label: 'High Risk Cases',
    dotClassName: 'bg-amber-400',
    metaClassName: 'text-amber-400/90',
    formatMeta: (summary) => {
      const open = summary.open_cases.value || summary.total_cases
      const pct = open > 0 ? Math.round((summary.high_risk_cases.value / open) * 100) : 0
      return `${String(pct)}% of open investigation queue`
    },
  },
  {
    key: 'confirmed_claims',
    label: 'Confirmed Claims',
    dotClassName: 'bg-emerald-400',
    metaClassName: 'text-emerald-400/85',
    formatMeta: (summary) => {
      const avg =
        summary.total_cases > 0
          ? (summary.confirmed_claims.value / summary.total_cases).toFixed(1)
          : '0.0'
      return `${avg} verified claims per case`
    },
  },
  {
    key: 'cross_case_links',
    label: 'Linked Cases',
    dotClassName: 'bg-sky-400',
    metaClassName: 'text-zinc-500',
    formatMeta: (summary) =>
      `Sharing ${String(summary.reused_identifiers.length)} repeat identifiers`,
  },
]

/** Four synchronized KPI cards with contextual tabular-nums micro-metrics. */
export function KpiRow({ summary }: { summary: DashboardSummary | undefined }) {
  const hasCases = summary !== undefined && summary.total_cases > 0
  return (
    <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
      {KPIS.map(({ key, label, dotClassName, metaClassName, formatMeta }) => {
        const kpi = summary?.[key]
        return (
          <StatCard
            key={key}
            label={label}
            dotClassName={dotClassName}
            loading={!summary}
            value={kpi?.value ?? 0}
            delta={hasCases ? { text: formatMeta(summary), className: metaClassName } : undefined}
            hint={summary?.total_cases === 0 ? 'No cases yet' : undefined}
          />
        )
      })}
    </div>
  )
}
