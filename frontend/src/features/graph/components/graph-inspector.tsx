import { Copy, ExternalLink, FolderOpen, MousePointerClick } from 'lucide-react'
import type { ReactNode } from 'react'
import { Link } from 'react-router'

import { WatchlistButton } from '@/features/watchlist'

import { toSeverity } from '@/shared/config/fraud'
import { copyToClipboard } from '@/shared/lib/copy'
import { entityPath } from '@/shared/lib/entity-path'
import { cn } from '@/shared/lib/utils'
import { Button } from '@/shared/ui/button'
import { HighlightedExcerpt } from '@/shared/ui/highlighted-excerpt'
import { MonoText } from '@/shared/ui/mono-text'
import { SeverityDot } from '@/shared/ui/severity-dot'
import { Skeleton } from '@/shared/ui/skeleton'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/shared/ui/tooltip'

import { useEntityProfile } from '../api'
import { endKey } from '../lib/graph-model'
import { typeLabel } from '../lib/palette'
import type { Pins } from '../lib/use-pins'
import type { Graph, GraphNode } from '../types'
import { PinButton } from './pin-button'

const STRUCTURAL = new Set(['Case', 'Evidence'])
const MAX_CASES = 5

interface InspectorProps {
  graph: Graph | undefined
  selected: string | null
  onSelect: (key: string) => void
  /** The canvas's pinned nodes: adds the Pin / Unpin action. */
  pins?: Pins
}

/**
 * Obsidian threat-intel inspector for the selected node (380 px, right of the canvas):
 * monochrome entity pill, risk severity signal, tabular-nums telemetry strip, cases,
 * connected indicators, supporting evidence excerpts with SHA-256, and actions.
 */
export function GraphInspector({ graph, selected, onSelect, pins }: InspectorProps) {
  const node = graph?.nodes.find((n) => n.key === selected)
  if (!graph || !node) {
    return (
      <aside className="void-card-elevated flex h-full flex-col items-center justify-center gap-3 rounded-xl border border-border bg-card p-6 text-center">
        <div className="flex size-9 items-center justify-center rounded-lg border border-border bg-background text-muted-foreground">
          <MousePointerClick className="size-4" aria-hidden />
        </div>
        <p className="max-w-60 text-[13px] text-muted-foreground">
          Select a node to see where it appears and the evidence behind it.
        </p>
      </aside>
    )
  }
  return (
    <aside
      aria-label="Node details"
      data-node-key={node.key}
      className="void-card-elevated flex h-full flex-col gap-5 overflow-y-auto rounded-xl border border-border bg-card p-5"
    >
      <NodeHeader node={node} pins={pins} />
      <NodeTelemetry node={node} />
      {STRUCTURAL.has(node.type) ? (
        <CaseLink node={node} graph={graph} />
      ) : (
        <EntityDetails node={node} />
      )}
      <Connected graph={graph} node={node} onSelect={onSelect} />
      {!STRUCTURAL.has(node.type) && (
        <div className="mt-auto grid gap-2 border-t border-border pt-4">
          <Button asChild>
            <Link to={entityPath(node.key)}>
              <ExternalLink aria-hidden />
              Open entity profile
            </Link>
          </Button>
          <WatchlistButton subject={node} />
        </div>
      )}
    </aside>
  )
}

function NodeHeader({ node, pins }: { node: GraphNode; pins?: Pins }) {
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2">
        <span className="inline-flex h-6 items-center gap-1.5 rounded-md border border-border bg-background px-2 font-mono text-[10px] font-medium tracking-wider text-muted-foreground uppercase tabular-nums">
          {typeLabel(node.type)}
        </span>
        {node.risk && <SeverityDot severity={toSeverity(node.risk)} />}
        {node.threat_intel.map((v) => (
          <span
            key={v.source}
            className={cn(
              'rounded border px-1.5 py-0.5 font-mono text-[10px] font-medium uppercase tabular-nums',
              v.verdict === 'malicious'
                ? 'border-severity-critical/50 bg-severity-critical/10 text-severity-critical'
                : v.verdict === 'suspicious'
                  ? 'border-severity-medium/50 bg-severity-medium/10 text-severity-medium'
                  : 'border-border bg-background text-muted-foreground',
            )}
            data-verdict={v.verdict}
          >
            {v.source} · {v.verdict}
          </span>
        ))}
        {pins && <PinButton nodeKey={node.key} pins={pins} />}
      </div>
      <div className="flex items-start gap-2">
        <MonoText className="min-w-0 text-base leading-snug break-all text-foreground">
          {node.label}
        </MonoText>
        {!STRUCTURAL.has(node.type) && (
          <Tooltip>
            <TooltipTrigger asChild>
              <Button
                variant="ghost"
                size="icon-sm"
                aria-label="Copy the full value"
                onClick={() => {
                  copyToClipboard(node.value)
                }}
              >
                <Copy aria-hidden />
              </Button>
            </TooltipTrigger>
            <TooltipContent>Copy the full value</TooltipContent>
          </Tooltip>
        )}
      </div>
      {!STRUCTURAL.has(node.type) && node.value !== node.label && (
        <MonoText className="block text-xs break-all text-muted-foreground">{node.value}</MonoText>
      )}
    </div>
  )
}

function NodeTelemetry({ node }: { node: GraphNode }) {
  const cells = [
    { label: 'Links', value: node.degree },
    { label: 'Cases', value: node.case_count },
    { label: 'Intel', value: node.threat_intel.length },
  ]
  return (
    <div className="grid grid-cols-3 gap-px overflow-hidden rounded-lg border border-border bg-border">
      {cells.map((cell) => (
        <div key={cell.label} className="bg-background px-2.5 py-2">
          <p className="font-mono text-[10px] tracking-wider text-tertiary uppercase">
            {cell.label}
          </p>
          <p className="mt-0.5 font-mono text-sm font-medium text-foreground tabular-nums">
            {cell.value}
          </p>
        </div>
      ))}
    </div>
  )
}

function EntityDetails({ node }: { node: GraphNode }) {
  const profile = useEntityProfile(node.key)
  if (profile.isPending) {
    return (
      <div className="space-y-2" aria-label="Loading details">
        <Skeleton className="h-4 w-40" />
        <Skeleton className="h-16 w-full" />
      </div>
    )
  }
  if (profile.isError) {
    return (
      <p role="alert" className="text-sm text-muted-foreground">
        Details could not be loaded.{' '}
        <button
          type="button"
          className="text-foreground underline-offset-4 hover:underline"
          onClick={() => void profile.refetch()}
        >
          Retry
        </button>
      </p>
    )
  }
  const { cases, evidence } = profile.data
  return (
    <>
      <Section title={`Appears in ${String(cases.length)} case${cases.length === 1 ? '' : 's'}`}>
        <ul className="space-y-1.5">
          {cases.slice(0, MAX_CASES).map((item) => (
            <li key={item.id} className="flex items-baseline justify-between gap-3 text-sm">
              <Link
                to={`/cases/${item.id}`}
                className="min-w-0 truncate text-foreground underline-offset-4 hover:underline"
              >
                {item.title}
              </Link>
              <MonoText className="shrink-0 text-xs text-muted-foreground">
                {item.reference}
              </MonoText>
            </li>
          ))}
        </ul>
        {cases.length > MAX_CASES && (
          <Link
            to={entityPath(node.key)}
            className="mt-2 inline-block font-mono text-xs text-muted-foreground underline-offset-4 hover:text-foreground hover:underline"
          >
            View all {cases.length} cases
          </Link>
        )}
      </Section>
      <Section title="Supporting evidence">
        {evidence.length === 0 ? (
          <p className="text-sm text-muted-foreground">No excerpt recorded.</p>
        ) : (
          <ul className="space-y-3">
            {evidence.slice(0, 2).map((item) => (
              <li key={item.artifact_id} className="space-y-1.5">
                <div className="rounded-lg border border-border bg-background px-3 py-2 dark:border-zinc-800/80">
                  {item.excerpt ? (
                    <HighlightedExcerpt excerpt={item.excerpt} />
                  ) : (
                    <p className="text-sm text-muted-foreground">{item.evidence_name}</p>
                  )}
                </div>
                <MonoText
                  className="block text-[11px] text-muted-foreground"
                  title={item.evidence_sha256}
                >
                  SHA-256 {item.evidence_sha256.slice(0, 8)}…{item.evidence_sha256.slice(-8)}
                </MonoText>
              </li>
            ))}
          </ul>
        )}
      </Section>
    </>
  )
}

function CaseLink({ node, graph }: { node: GraphNode; graph: Graph }) {
  const caseId =
    node.case_id ??
    graph.edges.find((e) => e.source === node.key || e.target === node.key)?.case_ids[0]
  if (!caseId) return null
  return (
    <Button asChild variant="outline" className="self-start border-border dark:border-zinc-800/80">
      <Link to={`/cases/${caseId}`}>
        <FolderOpen aria-hidden />
        Open case
      </Link>
    </Button>
  )
}

function Connected({
  graph,
  node,
  onSelect,
}: {
  graph: Graph
  node: GraphNode
  onSelect: (key: string) => void
}) {
  const neighbours = new Map<string, string>()
  for (const edge of graph.edges) {
    if (edge.source === node.key) neighbours.set(endKey(edge.target), edge.type)
    else if (edge.target === node.key) neighbours.set(endKey(edge.source), edge.type)
  }
  const nodes = graph.nodes.filter((n) => neighbours.has(n.key))
  return (
    <Section title={`Connected entities · ${String(nodes.length)}`}>
      <ul className="space-y-1">
        {nodes.slice(0, 12).map((n) => (
          <li key={n.key}>
            <button
              type="button"
              onClick={() => {
                onSelect(n.key)
              }}
              className="flex w-full items-center gap-2 rounded-md border border-transparent px-1.5 py-1 text-left text-sm transition-colors hover:border-border-strong hover:bg-primary/10 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
            >
              <span className="shrink-0 rounded border border-border bg-background px-1.5 py-0.5 font-mono text-[10px] tracking-wider text-muted-foreground uppercase">
                {typeLabel(n.type)}
              </span>
              <MonoText truncate className="min-w-0 text-xs text-foreground">
                {n.label}
              </MonoText>
              <span className="ml-auto shrink-0 font-mono text-[10px] text-tertiary tabular-nums">
                {neighbours.get(n.key)}
              </span>
            </button>
          </li>
        ))}
      </ul>
    </Section>
  )
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="space-y-2">
      <h3 className="font-mono text-[10px] font-medium tracking-[0.08em] text-tertiary uppercase">
        {title}
      </h3>
      {children}
    </section>
  )
}
