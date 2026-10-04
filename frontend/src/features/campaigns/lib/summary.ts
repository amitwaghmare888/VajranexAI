import { plural } from '@/shared/lib/plural'

import type { Campaign } from '../types'

/** "3 cases · 2 shared identifiers · 1 similar-message link · active 1 day" */
export function campaignCounts(campaign: Campaign): string {
  return [
    plural(campaign.cases.length, 'case'),
    plural(campaign.shared_identifiers.length, 'shared identifier'),
    campaign.text_links > 0 ? plural(campaign.text_links, 'similar-message link') : null,
    `active ${plural(campaign.active_days, 'day')}`,
  ]
    .filter(Boolean)
    .join(' · ')
}
