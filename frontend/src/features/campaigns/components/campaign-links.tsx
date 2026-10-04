import { Link2, MessagesSquare } from 'lucide-react'
import { Link } from 'react-router'

import { MonoText } from '@/shared/ui/mono-text'

import type { Campaign } from '../types'

/** Why each pair of member cases is in the campaign: a shared identifier, or similar messages
 * (with the TF-IDF cosine of their evidence text). */
export function CampaignLinks({ campaign }: { campaign: Campaign }) {
  const byId = new Map(campaign.cases.map((item) => [item.id, item]))
  const ref = (id: string) => {
    const item = byId.get(id)
    return item ? (
      <Link to={`/cases/${id}`} className="text-primary hover:underline" title={item.title}>
        <MonoText>{item.reference}</MonoText>
      </Link>
    ) : (
      <MonoText>{id.slice(0, 8)}</MonoText>
    )
  }
  if (campaign.links.length === 0) {
    return <p className="text-sm text-muted-foreground">No links recorded.</p>
  }
  return (
    <ul className="divide-y" aria-label="How the cases are linked">
      {campaign.links.map((link) => (
        <li
          key={`${link.a}|${link.b}|${link.reason}|${link.label ?? ''}`}
          className="flex flex-wrap items-center gap-x-2 gap-y-1 py-2 text-sm"
        >
          {link.reason === 'identifier' ? (
            <Link2 className="size-4 text-muted-foreground" aria-hidden />
          ) : (
            <MessagesSquare className="size-4 text-muted-foreground" aria-hidden />
          )}
          {ref(link.a)}
          <span className="text-muted-foreground">and</span>
          {ref(link.b)}
          <span className="text-muted-foreground">
            {link.reason === 'identifier' ? 'share' : 'carry similar messages'}
          </span>
          {link.reason === 'identifier' ? (
            <MonoText>{link.label}</MonoText>
          ) : (
            <span
              className="font-mono text-xs text-muted-foreground tabular-nums"
              title="Cosine similarity of the evidence text (TF-IDF)"
            >
              {link.score.toFixed(2)}
            </span>
          )}
        </li>
      ))}
    </ul>
  )
}
