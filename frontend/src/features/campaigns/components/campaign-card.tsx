import { ArrowRight } from 'lucide-react'
import { Link } from 'react-router'

import { toEntityKind, toSeverity } from '@/shared/config/fraud'
import { cn } from '@/shared/lib/utils'
import { EntityChip } from '@/shared/ui/entity-chip'
import { SeverityDot } from '@/shared/ui/severity-dot'

import { campaignCounts } from '../lib/summary'
import type { Campaign } from '../types'
import { StageStrip } from './stage-strip'

const MAX_CHIPS = 4

/** One campaign (Stitch `campaigns`): name, risk, counts and span, stages, shared identifiers.
 * "View campaign" opens its page; clicking the card body previews it in the side panel. */
export function CampaignCard({
  campaign,
  selected,
  onSelect,
}: {
  campaign: Campaign
  selected: boolean
  onSelect: () => void
}) {
  const shared = campaign.shared_identifiers
  return (
    <article
      aria-label={campaign.name}
      aria-current={selected ? 'true' : undefined}
      // Mouse convenience; keyboard users open the campaign with its link.
      onClick={onSelect}
      className={cn(
        'cursor-pointer space-y-4 rounded-xl border bg-card p-5 transition-colors duration-150 hover:border-border-strong',
        selected && 'border-primary/60 hover:border-primary/60',
      )}
    >
      <div className="flex items-start justify-between gap-3">
        <h2 className="text-base font-semibold">{campaign.name}</h2>
        {campaign.risk && <SeverityDot severity={toSeverity(campaign.risk)} />}
      </div>
      <p className="text-[13px] text-muted-foreground">{campaignCounts(campaign)}</p>
      <StageStrip distribution={campaign.stage_distribution} dominant={campaign.dominant_stage} />
      {shared.length > 0 && (
        <ul className="flex flex-wrap gap-2" aria-label="Shared identifiers">
          {shared.slice(0, MAX_CHIPS).map((item) => (
            <li key={item.key}>
              <EntityChip
                type={toEntityKind(item.type, item.label)}
                value={item.label}
                showType={false}
              />
            </li>
          ))}
          {shared.length > MAX_CHIPS && (
            <li className="self-center text-xs text-muted-foreground">
              +{shared.length - MAX_CHIPS} more
            </li>
          )}
        </ul>
      )}
      <div className="border-t pt-3">
        <Link
          to={`/campaigns/${campaign.id}`}
          aria-label={`View campaign ${campaign.name}`}
          onClick={(event) => {
            event.stopPropagation()
          }}
          className="inline-flex items-center gap-1 rounded-sm text-sm text-primary hover:underline focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
        >
          View campaign
          <ArrowRight className="size-3.5" aria-hidden />
        </Link>
      </div>
    </article>
  )
}
