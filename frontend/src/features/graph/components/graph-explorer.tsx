import { Network, RotateCw } from 'lucide-react'
import { lazy, type ReactNode, Suspense, useCallback, useMemo, useRef, useState } from 'react'

import { cn } from '@/shared/lib/utils'
import { useReducedMotion } from '@/shared/lib/use-reduced-motion'
import { Button } from '@/shared/ui/button'
import { EmptyState } from '@/shared/ui/empty-state'
import { Skeleton } from '@/shared/ui/skeleton'

import { filterGraph, toForceData, typesIn } from '../lib/graph-model'
import { useGraphPalette } from '../lib/palette'
import { useLastDefined, useStableData } from '../hooks/use-stable-data'
import { useElementSize } from '../lib/use-element-size'
import { type Pins, usePins } from '../lib/use-pins'
import type { Graph } from '../types'
import type { GraphHandle } from './force-graph-view'
import { GraphControls, GraphLegend } from './graph-controls'
import { GraphList } from './graph-list'
import {
  type GraphScope,
  GraphToolbar,
  type GraphToolbarProps,
  type ToolbarState,
} from './graph-toolbar'

// The canvas library loads only when a graph is shown.
const ForceGraphView = lazy(() => import('./force-graph-view'))

const JUMP_ZOOM = 3
// Below this canvas size the mini-map is left out so the legend and controls do not collide.
const COMPACT_HEIGHT = 480
const COMPACT_WIDTH = 640

export interface GraphExplorerProps {
  graph: Graph | undefined
  isPending: boolean
  isError: boolean
  onRetry: () => void
  selected: string | null
  onSelect: (key: string | null) => void
  /** Case graphs: the case whose own links stay when cross-case links are off. */
  focusCaseId?: string
  scope?: { value: GraphScope; onChange: (scope: GraphScope) => void }
  depth?: GraphToolbarProps['depth']
  /** What to show when the graph has no nodes (message and action). */
  empty: { title: string; description: string; action?: ReactNode }
  /** The pinned nodes, when the caller shares them with an inspector; otherwise kept here. */
  pins?: Pins
  className?: string
}

/**
 * Graph explorer: the live canvas (or its List view) with the toolbar, zoom controls, mini-map
 * and legend, plus loading, empty and error states. Selection is controlled by the caller (the
 * inspector panel reads it).
 */
export function GraphExplorer(props: GraphExplorerProps) {
  const { selected, onSelect, focusCaseId } = props
  // A graph already on screen stays (and keeps its layout) while another one loads.
  const graph = useLastDefined(props.graph)
  const [tools, setTools] = useState<ToolbarState>({
    hiddenTypes: new Set(),
    crossCase: true,
    labels: true,
    physics: true,
    mode: 'graph',
  })
  const [version, setVersion] = useState(0)
  const graphRef = useRef<GraphHandle | undefined>(undefined)
  const [container, setContainer] = useState<HTMLDivElement | null>(null)
  const size = useElementSize(container)
  const palette = useGraphPalette()
  const reducedMotion = useReducedMotion()
  const ownPins = usePins()
  const pins = props.pins ?? ownPins
  const data = useStableData(
    useMemo(() => (graph ? toForceData(graph) : { nodes: [], links: [] }), [graph]),
  )
  const shown = useStableData(
    useMemo(
      () =>
        filterGraph(data, {
          hiddenTypes: tools.hiddenTypes,
          crossCase: tools.crossCase || props.scope?.value === 'global',
          focusCaseId,
        }),
      [data, tools.hiddenTypes, tools.crossCase, focusCaseId, props.scope?.value],
    ),
  )
  const types = useMemo(() => typesIn(data.nodes), [data])
  const compact = size.height < COMPACT_HEIGHT || size.width < COMPACT_WIDTH
  // From the API graph: a watchlist change redraws the ring without touching the layout.
  const watchlisted = useMemo(
    () => new Set(graph?.nodes.filter((node) => node.watchlist).map((node) => node.key)),
    [graph],
  )
  const bump = useCallback(() => {
    setVersion((v) => v + 1)
  }, [])

  const jump = (key: string) => {
    onSelect(key)
    const node = data.nodes.find((n) => n.id === key)
    const handle = graphRef.current
    if (!node || !handle || tools.mode !== 'graph') return
    const duration = reducedMotion ? 0 : 400
    handle.centerAt(node.x ?? 0, node.y ?? 0, duration)
    handle.zoom(JUMP_ZOOM, duration)
  }

  if (props.isPending && !graph) {
    return (
      <Skeleton
        className={cn('h-[600px] w-full rounded-xl border border-border', props.className)}
        aria-label="Loading graph"
      />
    )
  }
  if (props.isError && !graph) {
    return (
      <div
        role="alert"
        className="void-card-elevated rounded-xl border border-border bg-card px-5 py-4 text-sm"
      >
        <p className="font-medium">The graph could not be loaded.</p>
        <Button className="mt-3" variant="outline" onClick={props.onRetry}>
          <RotateCw aria-hidden />
          Retry
        </Button>
      </div>
    )
  }
  if (!graph || graph.nodes.length === 0) {
    return (
      <EmptyState
        icon={Network}
        title={props.empty.title}
        description={props.empty.description}
        actions={props.empty.action}
      />
    )
  }

  return (
    <div
      ref={setContainer}
      className={cn(
        'relative h-[600px] overflow-hidden rounded-xl border border-border bg-background',
        tools.mode === 'graph' &&
          'bg-[radial-gradient(rgb(74_222_128_/_0.14)_1px,transparent_1px)] [background-size:24px_24px]',
        props.className,
      )}
    >
      {tools.mode === 'graph' ? (
        <div
          role="img"
          aria-label={`Knowledge graph: ${String(shown.nodes.length)} nodes and ${String(shown.links.length)} links. Use the List view to browse them.`}
        >
          <Suspense fallback={<Skeleton className="absolute inset-0" />}>
            {size.width > 0 && (
              <ForceGraphView
                data={shown}
                width={size.width}
                height={size.height}
                palette={palette}
                selected={selected}
                onSelect={onSelect}
                showLabels={tools.labels}
                physics={tools.physics}
                reducedMotion={reducedMotion}
                watchlisted={watchlisted}
                pins={pins}
                graphRef={graphRef}
                container={container}
                onViewChange={bump}
              />
            )}
          </Suspense>
        </div>
      ) : (
        <GraphList data={shown} selected={selected} onSelect={onSelect} />
      )}
      {/* Overlays let pointer events through to the canvas except on their controls. */}
      <div className="pointer-events-none absolute top-3 right-3 left-3">
        <GraphToolbar
          nodes={graph.nodes}
          shownCount={shown.nodes.length}
          linkCount={shown.links.length}
          types={types}
          state={tools}
          onChange={(next) => {
            setTools((current) => ({ ...current, ...next }))
          }}
          onJump={jump}
          scope={props.scope}
          depth={props.scope?.value === 'global' ? undefined : props.depth}
        />
        {graph.truncated && (
          <p className="mt-2 inline-block rounded-md border border-border material-popover px-2.5 py-1 font-mono text-[11px] text-muted-foreground tabular-nums">
            Showing the {graph.nodes.length.toLocaleString()} best-connected of{' '}
            {graph.total_nodes.toLocaleString()} nodes
          </p>
        )}
      </div>
      {tools.mode === 'graph' && (
        <>
          <div
            className={cn(
              'pointer-events-none absolute bottom-3 left-3',
              compact ? 'max-w-[calc(100%-4.5rem)]' : 'max-w-[calc(100%-15rem)]',
            )}
          >
            <GraphLegend types={types} palette={palette} pinned={pins.pinned.size > 0} />
          </div>
          <div className="pointer-events-none absolute right-3 bottom-3">
            <GraphControls
              graphRef={graphRef}
              nodes={shown.nodes}
              palette={palette}
              view={size}
              version={version}
              reducedMotion={reducedMotion}
              showMiniMap={!compact}
            />
          </div>
        </>
      )}
    </div>
  )
}
