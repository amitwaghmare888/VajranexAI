import { FolderOpen, Network, RotateCw } from 'lucide-react'
import { useState } from 'react'
import { Link, useSearchParams } from 'react-router'

import { GraphExplorer } from '@/features/graph'
import { toSeverity } from '@/shared/config/fraud'
import { Button } from '@/shared/ui/button'
import { EmptyState } from '@/shared/ui/empty-state'
import { plural } from '@/shared/lib/plural'
import { MonoText } from '@/shared/ui/mono-text'
import { PageHeader } from '@/shared/ui/page-header'
import { SeverityDot } from '@/shared/ui/severity-dot'
import { Skeleton } from '@/shared/ui/skeleton'

import { useCampaignGraph, useCampaigns } from '../api'
import type { Campaign } from '../types'
import { CampaignCard } from './campaign-card'

/** Campaigns page (Stitch `campaigns`): campaign cards on the left; a preview of the selected
 * campaign (graph and member cases) on the right, kept in `?campaign=`. Each campaign opens on
 * its own page (`/campaigns/:campaignId`). */
export function CampaignsView() {
  const campaigns = useCampaigns()
  const [params, setParams] = useSearchParams()
  const items = campaigns.data ?? []
  const selected = items.find((c) => c.id === params.get('campaign')) ?? items[0]
  const header = (
    <PageHeader
      title="Campaigns"
      description="Groups of cases linked by shared identifiers or near-identical messages."
    />
  )
  if (campaigns.isPending) {
    return (
      <div className="space-y-6">
        {header}
        <div
          className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,0.8fr)]"
          aria-label="Loading campaigns"
        >
          <Skeleton className="h-64" />
          <Skeleton className="h-96" />
        </div>
      </div>
    )
  }
  if (campaigns.isError) {
    return (
      <div className="space-y-6">
        {header}
        <div role="alert" className="rounded-xl border bg-card px-5 py-4 text-sm">
          <p className="font-medium">Campaigns could not be loaded.</p>
          <Button className="mt-3" variant="outline" onClick={() => void campaigns.refetch()}>
            <RotateCw aria-hidden />
            Retry
          </Button>
        </div>
      </div>
    )
  }
  if (!selected) {
    return (
      <div className="space-y-6">
        {header}
        <EmptyState
          icon={Network}
          title="No campaigns detected yet"
          description="Campaigns appear when two or more risky cases share a phone number, UPI ID, account, domain or email, or carry near-identical messages."
          actions={
            <Button asChild variant="outline">
              <Link to="/cases">
                <FolderOpen aria-hidden />
                Go to cases
              </Link>
            </Button>
          }
        />
      </div>
    )
  }
  return (
    <div className="space-y-6">
      {header}
      <div className="grid items-start gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,0.8fr)]">
        <div className="space-y-4">
          {items.map((campaign) => (
            <CampaignCard
              key={campaign.id}
              campaign={campaign}
              selected={campaign.id === selected.id}
              onSelect={() => {
                setParams({ campaign: campaign.id }, { replace: true })
              }}
            />
          ))}
        </div>
        <CampaignDetail key={selected.id} campaign={selected} />
      </div>
    </div>
  )
}

function CampaignDetail({ campaign }: { campaign: Campaign }) {
  const graph = useCampaignGraph(campaign.id)
  const [node, setNode] = useState<string | null>(null)
  return (
    <section
      aria-label={`${campaign.name} details`}
      className="space-y-5 rounded-xl border bg-card p-5 lg:sticky lg:top-16"
    >
      <div className="flex items-start justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold">Campaign graph</h2>
          <p className="text-[13px] text-muted-foreground">
            {plural(campaign.cases.length, 'case')} connected through{' '}
            {plural(campaign.shared_identifiers.length, 'shared identifier')}
            {campaign.text_links > 0 && ' and similar messages'}
          </p>
        </div>
        <Link
          to={`/campaigns/${campaign.id}`}
          className="shrink-0 text-xs text-primary hover:underline"
        >
          Open campaign
        </Link>
      </div>
      <GraphExplorer
        graph={graph.data}
        isPending={graph.isPending}
        isError={graph.isError}
        onRetry={() => void graph.refetch()}
        selected={node}
        onSelect={setNode}
        empty={{ title: 'No graph', description: 'The member cases have no graph yet.' }}
        className="h-[380px]"
      />
      <div>
        <h3 className="mb-2 text-sm font-medium">Member cases</h3>
        <ul className="space-y-1.5">
          {campaign.cases.map((item) => (
            <li key={item.id}>
              <Link
                to={`/cases/${item.id}`}
                className="flex items-center gap-3 rounded-lg px-2 py-1.5 text-sm hover:bg-surface-2"
              >
                {item.risk_level && (
                  <SeverityDot severity={toSeverity(item.risk_level)} showLabel={false} />
                )}
                <span className="min-w-0 flex-1 truncate">{item.title}</span>
                <MonoText className="shrink-0 text-xs text-primary">{item.reference}</MonoText>
              </Link>
            </li>
          ))}
        </ul>
      </div>
    </section>
  )
}
