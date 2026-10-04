import { Link2, MessagesSquare } from 'lucide-react'
import { Link } from 'react-router'

import { MonoText } from '@/shared/ui/mono-text'

import type { Campaign } from '../types'

interface PairLinks {
  a: string
  b: string
  shared: string[]
  /** TF-IDF cosine of the pair's evidence text, when their messages are similar. */
  similarity: number | null
}

/** One entry per pair of member cases, earliest case first. */
function pairs(campaign: Campaign): PairLinks[] {
  const order = new Map(campaign.cases.map((item, index) => [item.id, index]))
  const rank = (id: string) => order.get(id) ?? Number.MAX_SAFE_INTEGER
  const byPair = new Map<string, PairLinks>()
  for (const link of campaign.links) {
    const [a, b] = rank(link.a) <= rank(link.b) ? [link.a, link.b] : [link.b, link.a]
    const pair = byPair.get(`${a}|${b}`) ?? { a, b, shared: [], similarity: null }
    if (link.reason === 'identifier' && link.label) pair.shared.push(link.label)
    if (link.reason === 'text') pair.similarity = link.score
    byPair.set(`${a}|${b}`, pair)
  }
  return [...byPair.values()].sort((x, y) => rank(x.a) - rank(y.a) || rank(x.b) - rank(y.b))
}

/** Why each pair of member cases is in the campaign: the identifiers they share and, when their
 * messages are similar, the cosine of their evidence text. */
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
  const rows = pairs(campaign)
  if (rows.length === 0) {
    return <p className="text-sm text-muted-foreground">No links recorded.</p>
  }
  return (
    <ul className="divide-y" aria-label="How the cases are linked">
      {rows.map((pair) => (
        <li
          key={`${pair.a}|${pair.b}`}
          className="flex flex-wrap items-center gap-x-2 gap-y-1 py-2 text-sm"
        >
          {pair.shared.length > 0 ? (
            <Link2 className="size-4 text-muted-foreground" aria-hidden />
          ) : (
            <MessagesSquare className="size-4 text-muted-foreground" aria-hidden />
          )}
          {/* Explicit spaces: flex gaps separate the parts visually, not in the read text. */}
          {ref(pair.a)} <span className="text-muted-foreground">and</span> {ref(pair.b)}
          {pair.shared.length > 0 && (
            <>
              {' '}
              <span className="text-muted-foreground">share</span>{' '}
              {pair.shared.map((label, index) => (
                <MonoText key={label}>
                  {label}
                  {index < pair.shared.length - 1 ? ', ' : ''}
                </MonoText>
              ))}
            </>
          )}
          {pair.similarity !== null && (
            <span className="text-muted-foreground">
              {' '}
              {pair.shared.length > 0 ? 'and carry' : 'carry'} similar messages{' '}
              <span
                className="font-mono text-xs tabular-nums"
                title="Cosine similarity of the evidence text (TF-IDF)"
              >
                {pair.similarity.toFixed(2)}
              </span>
            </span>
          )}
        </li>
      ))}
    </ul>
  )
}
