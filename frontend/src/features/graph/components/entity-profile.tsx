import { Copy, RotateCw, SearchX } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router'

import { toSeverity } from '@/shared/config/fraud'
import { ApiError } from '@/shared/api/problem'
import { copyToClipboard } from '@/shared/lib/copy'
import { formatDate } from '@/shared/lib/format-date'
import { Button } from '@/shared/ui/button'
import { EmptyState } from '@/shared/ui/empty-state'
import { MonoText } from '@/shared/ui/mono-text'
import { PageHeader } from '@/shared/ui/page-header'
import { SeverityDot } from '@/shared/ui/severity-dot'
import { Skeleton } from '@/shared/ui/skeleton'
import { StatCard } from '@/shared/ui/stat-card'

import { IDENTIFIER_TYPES, WatchlistButton, WatchlistStatusChip } from '@/features/watchlist'

import { useEntityProfile, useNeighbourhood } from '../api'
import { typeLabel } from '../lib/palette'
import { Card, CasesTable, EvidenceExcerpts, RelatedClaims, Verdicts } from './entity-sections'
import { GraphExplorer } from './graph-explorer'

const WATCHABLE: ReadonlySet<string> = new Set(IDENTIFIER_TYPES)

/**
 * Entity profile (`/entities/:key`): what the workspace knows about one phone, link, domain,
 * UPI ID, account or organisation: summary, cases, threat-intelligence verdicts, related claims,
 * evidence excerpts and its local graph (1 or 2 hops).
 */
export function EntityProfileView({ entityKey }: { entityKey: string }) {
  const profile = useEntityProfile(entityKey)
  if (profile.isPending) return <ProfileSkeleton />
  if (profile.isError) {
    if (profile.error instanceof ApiError && profile.error.status === 404) {
      return (
        <EmptyState
          icon={SearchX}
          title="Entity not found"
          description="No case in this workspace mentions it."
          actions={
            <Button asChild variant="outline">
              <Link to="/graph">Open the graph</Link>
            </Button>
          }
        />
      )
    }
    return (
      <div role="alert" className="rounded-xl border bg-card px-5 py-4 text-sm">
        <p className="font-medium">The entity profile could not be loaded.</p>
        <Button className="mt-3" variant="outline" onClick={() => void profile.refetch()}>
          <RotateCw aria-hidden />
          Retry
        </Button>
      </div>
    )
  }
  const data = profile.data
  const { node } = data
  return (
    <div className="space-y-5">
      <PageHeader
        title={<MonoText className="break-all">{node.label}</MonoText>}
        meta={
          <span className="flex flex-wrap items-center gap-x-2 text-[13px] text-muted-foreground">
            <span>{typeLabel(node.type)}</span>
            {data.roles.map((role) => (
              <span key={role}>· {role}</span>
            ))}
            {node.risk && <SeverityDot severity={toSeverity(node.risk)} className="ml-1" />}
          </span>
        }
        actions={
          <Button
            variant="outline"
            onClick={() => {
              copyToClipboard(node.value)
            }}
          >
            <Copy aria-hidden />
            Copy value
          </Button>
        }
      />
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard label="Cases" value={data.cases.length} hint="Cases whose evidence mentions it" />
        <StatCard
          label="First seen"
          value={data.first_seen ? formatDate(data.first_seen) : '—'}
          hint="When the first evidence naming it was added"
        />
        <StatCard
          label="Last seen"
          value={data.last_seen ? formatDate(data.last_seen) : '—'}
          hint="When the latest evidence naming it was added"
        />
        <StatCard
          label="Threat-intel verdicts"
          value={data.verdicts.length}
          hint="Answers from threat-intelligence sources"
        />
      </div>
      <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
        <div className="space-y-4">
          {WATCHABLE.has(node.type) && (
            <Card title="Watchlist">
              <div className="flex flex-wrap items-start justify-between gap-3">
                {node.watchlist ? (
                  <div className="min-w-0 space-y-1.5">
                    <WatchlistStatusChip status={node.watchlist.status} />
                    <p className="text-sm break-words">
                      {node.watchlist.note || (
                        <span className="text-muted-foreground">No note.</span>
                      )}
                    </p>
                  </div>
                ) : (
                  <p className="text-sm text-muted-foreground">
                    Not on the watchlist. Add it to flag new cases that contain it.
                  </p>
                )}
                <WatchlistButton subject={node} />
              </div>
            </Card>
          )}
          <Card title={`Cases · ${String(data.cases.length)}`}>
            <CasesTable cases={data.cases} />
          </Card>
          <Card title="Related claims">
            <RelatedClaims claims={data.claims} cases={data.cases} />
          </Card>
          <Card title="Threat intelligence">
            <Verdicts verdicts={data.verdicts} />
          </Card>
        </div>
        <div className="space-y-4">
          <LocalGraph entityKey={entityKey} />
          <Card title="Evidence">
            <EvidenceExcerpts evidence={data.evidence} cases={data.cases} />
          </Card>
        </div>
      </div>
    </div>
  )
}

function LocalGraph({ entityKey }: { entityKey: string }) {
  const [depth, setDepth] = useState(1)
  const [selected, setSelected] = useState<string | null>(entityKey)
  const graph = useNeighbourhood(entityKey, depth)
  return (
    <GraphExplorer
      graph={graph.data}
      isPending={graph.isPending}
      isError={graph.isError}
      onRetry={() => void graph.refetch()}
      selected={selected}
      onSelect={setSelected}
      depth={{ value: depth, max: 2, onChange: setDepth, hint: 'hops' }}
      empty={{ title: 'No links yet', description: 'Nothing is linked to this entity.' }}
      className="h-[460px]"
    />
  )
}

function ProfileSkeleton() {
  return (
    <div className="space-y-5" aria-busy="true" aria-label="Loading entity">
      <Skeleton className="h-8 w-96" />
      <div className="grid gap-4 xl:grid-cols-4">
        {[0, 1, 2, 3].map((i) => (
          <Skeleton key={i} className="h-24" />
        ))}
      </div>
      <div className="grid gap-4 xl:grid-cols-2">
        <Skeleton className="h-80" />
        <Skeleton className="h-80" />
      </div>
    </div>
  )
}
