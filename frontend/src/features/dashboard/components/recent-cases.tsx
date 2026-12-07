import { Link } from 'react-router'

import { toSeverity } from '@/features/cases'
import { formatRelative } from '@/shared/lib/format-relative'
import { MonoText } from '@/shared/ui/mono-text'
import { SeverityDot } from '@/shared/ui/severity-dot'
import { StagePill } from '@/shared/ui/stage-pill'

import type { RecentCase } from '../types'

const HEAD = 'h-8 px-3 text-left text-xs font-medium text-muted-foreground'

/** The most recently active cases (Stitch "Recent cases"). */
export function RecentCases({ cases, total }: { cases: RecentCase[]; total: number }) {
  return (
    <section aria-labelledby="recent-title" className="dash-card overflow-hidden">
      <div className="flex items-center justify-between px-5 py-4">
        <div className="flex items-baseline gap-2.5">
          <h2 id="recent-title" className="text-sm font-semibold text-white">
            Recent cases
          </h2>
          <span className="font-mono text-xs text-zinc-500 tabular-nums">{total} total</span>
        </div>
        <Link to="/cases" className="text-xs font-medium text-emerald-400 hover:text-emerald-300">
          View all cases
        </Link>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[720px] border-collapse text-[13px]">
          <thead>
            <tr className="border-y">
              <th className={HEAD}>Case</th>
              <th className={HEAD}>Risk</th>
              <th className={HEAD}>Current stage</th>
              <th className={`${HEAD} text-right`}>Evidence</th>
              <th className={`${HEAD} text-right`}>Last activity</th>
            </tr>
          </thead>
          <tbody>
            {cases.map((item) => (
              <tr
                key={item.id}
                className="relative h-10 border-b last:border-b-0 hover:bg-surface-2"
              >
                <td className="px-3 py-1.5">
                  <Link
                    to={`/cases/${item.id}`}
                    className="block max-w-[360px] truncate font-medium outline-none after:absolute after:inset-0 focus-visible:underline"
                  >
                    {item.title}
                  </Link>
                  <MonoText className="text-xs text-muted-foreground">{item.reference}</MonoText>
                </td>
                <td className="px-3">
                  {item.risk_level ? (
                    <SeverityDot severity={toSeverity(item.risk_level)} />
                  ) : (
                    <span className="text-muted-foreground">Not assessed</span>
                  )}
                </td>
                <td className="px-3">
                  {item.current_stage ? (
                    <StagePill stage={item.current_stage} />
                  ) : (
                    <span className="text-muted-foreground">Not staged</span>
                  )}
                </td>
                <td className="px-3 text-right font-mono tabular-nums">
                  {item.evidence_count} {item.evidence_count === 1 ? 'item' : 'items'}
                </td>
                <td className="px-3 text-right font-mono text-muted-foreground">
                  <time dateTime={item.last_activity}>{formatRelative(item.last_activity)}</time>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  )
}
