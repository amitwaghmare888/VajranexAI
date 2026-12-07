import { Link } from 'react-router'

import { formatDate } from '@/features/cases'
import { toSeverity } from '@/shared/config/fraud'
import { MonoText } from '@/shared/ui/mono-text'
import { SeverityDot } from '@/shared/ui/severity-dot'
import { StagePill } from '@/shared/ui/stage-pill'

import type { Campaign } from '../types'

const HEAD = 'h-8 px-3 text-left text-xs font-medium text-muted-foreground'

/** The campaign's member cases (like the Cases table): each row opens its case. */
export function MemberCasesTable({ cases }: { cases: Campaign['cases'] }) {
  return (
    <div className="overflow-x-auto rounded-xl border bg-card">
      <table className="w-full min-w-[760px] border-collapse text-[13px]">
        {/* At the card top: the card scrolls sideways, so the header cannot stick to the page. */}
        <thead className="sticky top-0 z-10 bg-card">
          <tr className="border-b">
            <th className={HEAD}>Case</th>
            <th className={HEAD}>Risk</th>
            <th className={HEAD}>Current stage</th>
            <th className={HEAD}>Predicted next</th>
            <th className={`${HEAD} text-right`}>Updated</th>
          </tr>
        </thead>
        <tbody>
          {cases.map((item) => {
            const next = item.predicted_next[0]
            return (
              <tr
                key={item.id}
                className="relative h-10 border-b last:border-b-0 hover:bg-surface-2"
              >
                <td className="px-3 py-1.5">
                  <Link
                    to={`/cases/${item.id}`}
                    className="block max-w-[320px] truncate font-medium text-foreground outline-none after:absolute after:inset-0 focus-visible:underline"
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
                    <StagePill stage={item.current_stage} variant="short" />
                  ) : (
                    <span className="text-muted-foreground">No stage reached</span>
                  )}
                </td>
                <td className="px-3">
                  {next ? (
                    <StagePill stage={next.stage} variant="short" probability={next.probability} />
                  ) : (
                    <span className="text-muted-foreground">None</span>
                  )}
                </td>
                <td className="px-3 text-right text-muted-foreground">
                  {formatDate(item.updated_at)}
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}
