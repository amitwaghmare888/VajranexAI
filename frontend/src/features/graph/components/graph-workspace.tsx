import { Plus } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router'

import { cn } from '@/shared/lib/utils'
import { Button } from '@/shared/ui/button'

import { useCaseGraph, useWorkspaceGraph } from '../api'
import { usePins } from '../lib/use-pins'
import { GraphExplorer } from './graph-explorer'
import { GraphInspector } from './graph-inspector'
import type { GraphScope } from './graph-toolbar'

const DEFAULT_DEPTH = 2 // the case plus cases sharing an identifier with it
const EMPTY = {
  title: 'No graph yet',
  description: 'Run an investigation to extract identifiers and link them into the graph.',
}

/** The case's Graph tab (Stitch `case_workspace_knowledge_graph`): the case graph by depth, or
 * the whole workspace (Global), with the inspector on the right. */
export function CaseGraph({ caseId }: { caseId: string }) {
  const [scope, setScope] = useState<GraphScope>('local')
  const [depth, setDepth] = useState(DEFAULT_DEPTH)
  const [selected, setSelected] = useState<string | null>(null)
  const pins = usePins()
  const local = useCaseGraph(caseId, depth, scope === 'local')
  const global = useWorkspaceGraph(scope === 'global')
  const query = scope === 'local' ? local : global
  return (
    <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_380px]">
      <GraphExplorer
        graph={query.data}
        isPending={query.isPending}
        isError={query.isError}
        onRetry={() => void query.refetch()}
        selected={selected}
        onSelect={setSelected}
        pins={pins}
        focusCaseId={caseId}
        scope={{ value: scope, onChange: setScope }}
        depth={{ value: depth, max: 3, onChange: setDepth, hint: 'case hops' }}
        empty={EMPTY}
      />
      <div className="h-[600px]">
        <GraphInspector graph={query.data} selected={selected} onSelect={setSelected} pins={pins} />
      </div>
    </div>
  )
}

/** The workspace's global graph (every case, identifier and link) with the inspector. */
export function WorkspaceGraph() {
  const [selected, setSelected] = useState<string | null>(null)
  const pins = usePins()
  const query = useWorkspaceGraph()
  // An empty workspace shows its empty state alone: there is nothing to inspect (QA-21).
  const empty = query.data?.nodes.length === 0
  return (
    <div className={cn('grid gap-4', !empty && 'lg:grid-cols-[minmax(0,1fr)_380px]')}>
      <GraphExplorer
        graph={query.data}
        isPending={query.isPending}
        isError={query.isError}
        onRetry={() => void query.refetch()}
        selected={selected}
        onSelect={setSelected}
        pins={pins}
        empty={{
          title: 'The workspace graph is empty',
          description: 'Investigated cases add their evidence, identifiers and links here.',
          action: (
            <Button asChild>
              <Link to="/cases/new">
                <Plus aria-hidden />
                New case
              </Link>
            </Button>
          ),
        }}
        className="h-[calc(100vh-11rem)] min-h-[520px]"
      />
      {!empty && (
        <div className="h-[calc(100vh-11rem)] min-h-[520px]">
          <GraphInspector
            graph={query.data}
            selected={selected}
            onSelect={setSelected}
            pins={pins}
          />
        </div>
      )}
    </div>
  )
}
