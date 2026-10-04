import { useParams } from 'react-router'

import { CampaignDetailView } from '@/features/campaigns'

export function CampaignPage() {
  const { campaignId = '' } = useParams()
  return <CampaignDetailView key={campaignId} campaignId={campaignId} />
}
