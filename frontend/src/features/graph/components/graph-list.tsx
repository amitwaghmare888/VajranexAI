import { toSeverity } from '@/shared/config/fraud'
import { cn } from '@/shared/lib/utils'
import { MonoText } from '@/shared/ui/mono-text'
import { SeverityDot } from '@/shared/ui/severity-dot'

import { endKey, type ForceData } from '../lib/graph-model'
import { typeLabel } from '../lib/palette'

/**
 * The List view: the same (filtered) nodes and edges as tables, for keyboard and screen-reader
 * users. Each node row is a button that selects the node.
 */
export function GraphList({
  data,
  selected,
  onSelect,
}: {
  data: ForceData
  selected: string | null
  onSelect: (key: string) => void
}) {
  const labels = new Map(data.nodes.map((node) => [node.id, node.label]))
  const nodes = [...data.nodes].sort(
    (a, b) => b.degree - a.degree || a.label.localeCompare(b.label),
  )
  return (
    // The scroller starts below the toolbar (pt-20 outside it), so the sticky headers pin to the
    // top of the visible list and no row ever scrolls into the band above them.
    <div className="h-full bg-card pt-20">
      <div className="grid h-full gap-4 overflow-auto p-4 pt-0 lg:grid-cols-2">
        <table className="w-full self-start text-sm">
          <caption className="pb-2 text-left font-mono text-[11px] font-medium tracking-wider text-muted-foreground uppercase tabular-nums">
            Nodes · {data.nodes.length}
          </caption>
          <thead className="sticky top-0 bg-card text-xs text-muted-foreground">
            <tr className="h-8 border-b border-border text-left">
              <th className="font-medium">Node</th>
              <th className="font-medium">Type</th>
              <th className="text-right font-medium">Links</th>
              <th className="text-right font-medium">Cases</th>
              <th className="pl-3 font-medium">Risk</th>
            </tr>
          </thead>
          <tbody>
            {nodes.map((node) => (
              <tr
                key={node.id}
                aria-selected={node.id === selected}
                className={cn(
                  'h-9 border-t border-border transition-colors hover:bg-primary/10',
                  node.id === selected && 'bg-primary/10',
                )}
              >
                <td className="max-w-0 pr-2">
                  <button
                    type="button"
                    onClick={() => {
                      onSelect(node.id)
                    }}
                    className="w-full truncate rounded text-left focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
                  >
                    <MonoText>{node.label}</MonoText>
                  </button>
                </td>
                <td>
                  <span className="inline-flex rounded border border-border bg-background px-1.5 py-0.5 font-mono text-[10px] tracking-wider text-muted-foreground uppercase">
                    {typeLabel(node.type)}
                  </span>
                </td>
                <td className="text-right font-mono tabular-nums">{node.degree}</td>
                <td className="text-right font-mono tabular-nums">{node.case_count}</td>
                <td className="pl-3">
                  {node.risk ? <SeverityDot severity={toSeverity(node.risk)} /> : 'Unrated'}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        <table className="w-full self-start text-sm">
          <caption className="pb-2 text-left font-mono text-[11px] font-medium tracking-wider text-muted-foreground uppercase tabular-nums">
            Edges · {data.links.length}
          </caption>
          <thead className="sticky top-0 bg-card text-xs text-muted-foreground">
            <tr className="h-8 border-b border-border text-left">
              <th className="font-medium">From</th>
              <th className="font-medium">Relation</th>
              <th className="font-medium">To</th>
            </tr>
          </thead>
          <tbody>
            {data.links.map((link) => (
              <tr key={link.id} className="h-9 border-t border-border">
                <td className="max-w-0 truncate pr-2">
                  <MonoText>{labels.get(endKey(link.source)) ?? endKey(link.source)}</MonoText>
                </td>
                <td className="font-mono text-xs text-muted-foreground">{link.type}</td>
                <td className="max-w-0 truncate">
                  <MonoText>{labels.get(endKey(link.target)) ?? endKey(link.target)}</MonoText>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
