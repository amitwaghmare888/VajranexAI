import { Link } from 'react-router'

import { MonoText } from '@/shared/ui/mono-text'
import { SeverityDot } from '@/shared/ui/severity-dot'
import { StagePill } from '@/shared/ui/stage-pill'

import { formatDate, toSeverity } from '../lib/display'
import type { CaseSummary } from '../types'

const HEAD = 'h-8 px-3 text-left text-xs font-medium text-muted-foreground'

/** Cases table (Stitch `cases`): 40px rows, header pinned to the card top, numbers right-aligned
 * in mono. The card scrolls sideways in a narrow window, which makes it the header's sticky
 * container: a page offset (top-12, under the top bar) pushed the header 48px down inside the
 * card, below the first row. A header cannot stick to the page while its card scrolls sideways,
 * so it stays at the top of the card. */
export function CasesTable({ cases }: { cases: CaseSummary[] }) {
  return (
    <div className="overflow-x-auto rounded-xl border bg-card">
      <table className="w-full min-w-[880px] border-collapse text-[13px]">
        <thead className="sticky top-0 z-10 bg-card">
          <tr className="border-b">
            <th className={HEAD}>Case</th>
            <th className={HEAD}>Risk</th>
            <th className={HEAD}>Current stage</th>
            <th className={HEAD}>Predicted next</th>
            <th className={`${HEAD} text-right`}>Evidence</th>
            <th className={`${HEAD} text-right`}>Linked</th>
            <th className={`${HEAD} text-right`}>Updated</th>
          </tr>
        </thead>
        <tbody>
          {cases.map((item) => (
            <CaseRow key={item.id} item={item} />
          ))}
        </tbody>
      </table>
    </div>
  )
}

function CaseRow({ item }: { item: CaseSummary }) {
  const next = item.predicted_next[0]
  return (
    <tr className="group relative h-10 border-b last:border-b-0 hover:bg-surface-2">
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
          <span className="text-muted-foreground">
            {item.risk_level ? 'No stage reached' : 'Not investigated'}
          </span>
        )}
      </td>
      <td className="px-3">
        {next ? (
          <StagePill stage={next.stage} variant="short" probability={next.probability} />
        ) : (
          <span className="text-muted-foreground">Pending</span>
        )}
      </td>
      <td className="px-3 text-right font-mono tabular-nums">{item.evidence_count}</td>
      <td className="px-3 text-right font-mono tabular-nums">{item.linked_case_count}</td>
      <td className="px-3 text-right text-muted-foreground">{formatDate(item.updated_at)}</td>
    </tr>
  )
}
