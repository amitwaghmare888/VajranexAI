import { ArrowLeft, Network, RotateCw } from 'lucide-react'
import { useState, type ReactNode } from 'react'
import { Link } from 'react-router'

import { formatDate } from '@/features/cases'
import { GraphExplorer } from '@/features/graph'
import { toEntityKind, toSeverity } from '@/shared/config/fraud'
import { entityPath } from '@/shared/lib/entity-path'
import { plural } from '@/shared/lib/plural'
import { Button } from '@/shared/ui/button'
import { EmptyState } from '@/shared/ui/empty-state'
import { EntityChip } from '@/shared/ui/entity-chip'
import { PageHeader } from '@/shared/ui/page-header'
import { SeverityDot } from '@/shared/ui/severity-dot'
import { Skeleton } from '@/shared/ui/skeleton'

import { useCampaign, useCampaignGraph } from '../api'
import { campaignCounts } from '../lib/summary'
import type { Campaign } from '../types'
import { CampaignLinks } from './campaign-links'
import { MemberCasesTable } from './member-cases-table'
import { StageStrip } from './stage-strip'

const BACK = (
  <Button asChild variant="outline">
    <Link to="/campaigns">
      <ArrowLeft aria-hidden />
      Back to campaigns
    </Link>
  </Button>
)

/** One campaign (`/campaigns/:campaignId`): header, stages, shared identifiers, graph, member
 * cases and how they are linked. */
export function CampaignDetailView({ campaignId }: { campaignId: string }) {
  const query = useCampaign(campaignId)
  if (query.isPending) {
    return (
      <div className="space-y-4" aria-busy="true" aria-label="Loading campaign">
        <Skeleton className="h-10 w-96" />
        <Skeleton className="h-24" />
        <Skeleton className="h-[560px]" />
      </div>
    )
  }
  if (query.isError) {
    return (
      <div role="alert" className="rounded-xl border bg-card px-5 py-4 text-sm">
        <p className="font-medium">The campaign could not be loaded.</p>
        <Button className="mt-3" variant="outline" onClick={() => void query.refetch()}>
          <RotateCw aria-hidden />
          Retry
        </Button>
      </div>
    )
  }
  if (!query.data) {
    return (
      <EmptyState
        icon={Network}
        title="This campaign no longer exists"
        description="Campaigns are regrouped whenever their cases change; this one is no longer formed by the same cases."
        actions={BACK}
      />
    )
  }
  return <CampaignBody campaign={query.data} />
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  const id = `campaign-${title.toLowerCase().replace(/\W+/g, '-')}`
  return (
    <section aria-labelledby={id} className="space-y-3">
      <h2 id={id} className="text-base font-semibold">
        {title}
      </h2>
      {children}
    </section>
  )
}

function CampaignBody({ campaign }: { campaign: Campaign }) {
  const graph = useCampaignGraph(campaign.id)
  const [node, setNode] = useState<string | null>(null)
  return (
    <div className="space-y-8">
      <PageHeader
        title={
          <span className="flex flex-wrap items-center gap-3">
            {campaign.name}
            {campaign.risk && <SeverityDot severity={toSeverity(campaign.risk)} />}
          </span>
        }
        meta={
          <span className="flex flex-wrap gap-x-2 text-[13px] text-muted-foreground">
            <span>{campaignCounts(campaign)}</span>
            <span>
              · First seen {formatDate(campaign.first_seen)} · Last seen{' '}
              {formatDate(campaign.last_seen)}
            </span>
          </span>
        }
      />
      <div className="rounded-xl border bg-card p-5">
        <StageStrip distribution={campaign.stage_distribution} dominant={campaign.dominant_stage} />
      </div>
      <Section title="Shared identifiers">
        {campaign.shared_identifiers.length === 0 ? (
          <p className="text-sm text-muted-foreground">
            No shared identifier: the cases are linked by similar messages.
          </p>
        ) : (
          <ul className="flex flex-wrap gap-2">
            {campaign.shared_identifiers.map((item) => (
              <li key={item.key} className="flex items-center gap-1.5">
                <Link to={entityPath(item.key)} className="rounded-md hover:opacity-80">
                  <EntityChip type={toEntityKind(item.type, item.label)} value={item.label} />
                </Link>
                <span className="text-xs text-muted-foreground">
                  in {plural(item.case_count, 'case')}
                </span>
              </li>
            ))}
          </ul>
        )}
      </Section>
      <Section title="Campaign graph">
        <GraphExplorer
          graph={graph.data}
          isPending={graph.isPending}
          isError={graph.isError}
          onRetry={() => void graph.refetch()}
          selected={node}
          onSelect={setNode}
          empty={{ title: 'No graph', description: 'The member cases have no graph yet.' }}
          className="h-[560px]"
        />
      </Section>
      <Section title={`Member cases · ${String(campaign.cases.length)}`}>
        <MemberCasesTable cases={campaign.cases} />
      </Section>
      <Section title="How the cases are linked">
        <div className="rounded-xl border bg-card px-5 py-2">
          <CampaignLinks campaign={campaign} />
        </div>
      </Section>
    </div>
  )
}
