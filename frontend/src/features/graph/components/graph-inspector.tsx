import { Copy, ExternalLink, FolderOpen, MousePointerClick } from 'lucide-react'
import type { ReactNode } from 'react'
import { Link } from 'react-router'

import { WatchlistButton } from '@/features/watchlist'

import { toSeverity } from '@/shared/config/fraud'
import { copyToClipboard } from '@/shared/lib/copy'
import { Button } from '@/shared/ui/button'
import { HighlightedExcerpt } from '@/shared/ui/highlighted-excerpt'
import { MonoText } from '@/shared/ui/mono-text'
import { SeverityDot } from '@/shared/ui/severity-dot'
import { Skeleton } from '@/shared/ui/skeleton'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/shared/ui/tooltip'

import { useEntityProfile } from '../api'
import { entityPath } from '@/shared/lib/entity-path'
import { endKey } from '../lib/graph-model'
import { typeLabel, useGraphPalette } from '../lib/palette'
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
 * Inspector for the selected node (360 px, right of the canvas): type and risk, the full value
 * with copy, the cases it appears in, connected entities, supporting evidence excerpts with the
 * evidence SHA-256, and the actions Pin, Open entity profile and Add to watchlist.
 */
export function GraphInspector({ graph, selected, onSelect, pins }: InspectorProps) {
  const node = graph?.nodes.find((n) => n.key === selected)
  if (!graph || !node) {
    return (
      <aside className="flex h-full flex-col items-center justify-center gap-3 rounded-xl border bg-card p-6 text-center">
        <div className="flex size-9 items-center justify-center rounded-lg border bg-surface-2 text-muted-foreground">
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
      className="flex h-full flex-col gap-5 overflow-y-auto rounded-xl border bg-card p-5"
    >
      <NodeHeader node={node} pins={pins} />
      {STRUCTURAL.has(node.type) ? (
        <CaseLink node={node} graph={graph} />
      ) : (
        <EntityDetails node={node} />
      )}
      <Connected graph={graph} node={node} onSelect={onSelect} />
      {!STRUCTURAL.has(node.type) && (
        <div className="mt-auto grid gap-2 border-t pt-4">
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
  const palette = useGraphPalette()
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2">
        <span className="inline-flex h-[22px] items-center gap-1.5 rounded-md border px-2 text-xs">
          <span
            aria-hidden
            className="size-1.5 rounded-full"
            style={{ background: palette.entity[node.type] ?? palette.muted }}
          />
          {typeLabel(node.type)}
        </span>
        {node.risk && <SeverityDot severity={toSeverity(node.risk)} />}
        {node.threat_intel.map((v) => (
          <span
            key={v.source}
            className="rounded px-1.5 text-[11px] font-medium text-severity-critical ring-1 ring-severity-critical/40 data-[verdict=clean]:text-muted-foreground data-[verdict=clean]:ring-border"
            data-verdict={v.verdict}
          >
            {v.source} · {v.verdict}
          </span>
        ))}
        {pins && <PinButton nodeKey={node.key} pins={pins} />}
      </div>
      <div className="flex items-start gap-2">
        <MonoText className="min-w-0 text-lg leading-snug break-all text-foreground">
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
          className="text-primary hover:underline"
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
                className="min-w-0 truncate hover:text-primary hover:underline"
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
            className="mt-2 inline-block text-xs text-primary hover:underline"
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
                <div className="rounded-lg border bg-surface-2 px-3 py-2">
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
    <Button asChild variant="outline" className="self-start">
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
              className="flex w-full items-baseline gap-2 rounded px-1 py-0.5 text-left text-sm hover:bg-surface-2 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
            >
              <span className="shrink-0 text-xs text-muted-foreground">{typeLabel(n.type)}</span>
              <MonoText truncate className="min-w-0">
                {n.label}
              </MonoText>
              <span className="ml-auto shrink-0 font-mono text-[10px] text-muted-foreground">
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
      <h3 className="text-[11px] font-medium tracking-[0.04em] text-muted-foreground uppercase">
        {title}
      </h3>
      {children}
    </section>
  )
}
