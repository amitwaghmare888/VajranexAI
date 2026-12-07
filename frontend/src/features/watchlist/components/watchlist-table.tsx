import { ArrowRight, ChevronDown, ExternalLink, Pencil } from 'lucide-react'
import { Fragment, useState } from 'react'
import { Link } from 'react-router'

import { entityPath } from '@/shared/lib/entity-path'
import { formatRelative } from '@/shared/lib/format-relative'
import { cn } from '@/shared/lib/utils'
import { Button } from '@/shared/ui/button'
import { MonoText } from '@/shared/ui/mono-text'

import type { IdentifierType, WatchlistItem, WatchlistStatus } from '../types'
import { WatchlistDialog } from './watchlist-dialog'
import { WatchlistStatusChip } from './watchlist-status-chip'

const TYPE_LABEL: Record<string, string> = { Account: 'UPI / Account' }

function initials(name: string | null | undefined): string {
  if (!name) return 'NA'
  return name
    .split(/\s+/)
    .map((part) => part[0] ?? '')
    .join('')
    .slice(0, 2)
    .toUpperCase()
}

/** Watchlist table (Stitch `watchlist`): a row per entry; expand a row to see its recent
 * matches. Editors get an edit button per row (status, note, remove). */
export function WatchlistTable({ items, canEdit }: { items: WatchlistItem[]; canEdit: boolean }) {
  const [expanded, setExpanded] = useState<string | null>(null)
  const [editing, setEditing] = useState<WatchlistItem | null>(null)
  return (
    <>
      <div className="overflow-x-auto rounded-xl border bg-card">
        <table className="w-full text-sm">
          <thead className="sticky top-0 bg-card text-xs text-muted-foreground">
            <tr className="h-8 border-b text-left [&>th]:px-3 [&>th]:font-medium">
              <th>Identifier</th>
              <th>Type</th>
              <th>Status</th>
              <th>Note</th>
              <th>Added by</th>
              <th>Last match</th>
              <th className="text-right">Matches</th>
              <th>
                <span className="sr-only">Actions</span>
              </th>
            </tr>
          </thead>
          <tbody>
            {items.map((item) => {
              const open = expanded === item.id
              return (
                <Fragment key={item.id}>
                  <tr
                    className={cn(
                      'h-10 border-b hover:bg-surface-2 [&>td]:px-3',
                      open && 'bg-surface-3',
                    )}
                  >
                    <td className="max-w-64">
                      <Link
                        to={entityPath(item.entity_key)}
                        className="block truncate hover:text-primary"
                      >
                        <MonoText>{item.label}</MonoText>
                      </Link>
                    </td>
                    <td className="text-muted-foreground">
                      {TYPE_LABEL[item.entity_type] ?? item.entity_type}
                    </td>
                    <td>
                      <WatchlistStatusChip status={item.status} />
                    </td>
                    <td className="max-w-72 truncate" title={item.note}>
                      {item.note || <span className="text-muted-foreground">No note</span>}
                    </td>
                    <td>
                      <span
                        title={item.added_by ?? undefined}
                        className="inline-flex size-6 items-center justify-center rounded-full border bg-surface-2 font-mono text-[10px]"
                      >
                        {initials(item.added_by)}
                      </span>
                    </td>
                    <td className="text-muted-foreground">
                      {item.last_match_at ? formatRelative(item.last_match_at) : 'Never'}
                    </td>
                    <td className="text-right font-mono tabular-nums">{item.match_count}</td>
                    <td className="w-20 text-right whitespace-nowrap">
                      {canEdit && (
                        <Button
                          variant="ghost"
                          size="icon-sm"
                          aria-label={`Edit ${item.label}`}
                          onClick={() => {
                            setEditing(item)
                          }}
                        >
                          <Pencil aria-hidden />
                        </Button>
                      )}
                      <Button
                        variant="ghost"
                        size="icon-sm"
                        aria-expanded={open}
                        aria-label={`${open ? 'Hide' : 'Show'} recent matches of ${item.label}`}
                        onClick={() => {
                          setExpanded(open ? null : item.id)
                        }}
                      >
                        <ChevronDown
                          className={cn('transition-transform', open && 'rotate-180')}
                          aria-hidden
                        />
                      </Button>
                    </td>
                  </tr>
                  {open && (
                    <tr className="border-b bg-surface-2/50">
                      <td colSpan={8} className="border-l-2 border-l-primary px-4 py-3">
                        <RecentMatches item={item} />
                      </td>
                    </tr>
                  )}
                </Fragment>
              )
            })}
          </tbody>
        </table>
      </div>
      {editing && (
        <WatchlistDialog
          open
          onOpenChange={(value) => {
            if (!value) setEditing(null)
          }}
          target={{
            type: editing.entity_type as IdentifierType,
            value: editing.value,
            label: editing.label,
          }}
          entry={{ id: editing.id, status: editing.status as WatchlistStatus, note: editing.note }}
        />
      )}
    </>
  )
}

function RecentMatches({ item }: { item: WatchlistItem }) {
  return (
    <section aria-label={`Recent matches of ${item.label}`} className="space-y-2">
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-medium">
          Recent matches{' '}
          <span className="font-mono text-xs text-muted-foreground">
            {item.recent_matches.length} of {item.match_count}
          </span>
        </h3>
        {item.match_count > 0 && (
          <Link
            to={entityPath(item.entity_key)}
            className="flex items-center gap-1 text-xs text-primary hover:underline"
          >
            View all {item.match_count} matches
            <ArrowRight className="size-3" aria-hidden />
          </Link>
        )}
      </div>
      {item.recent_matches.length === 0 ? (
        <p className="text-sm text-muted-foreground">
          No case has contained it since it was added.
        </p>
      ) : (
        <ul className="grid gap-2 md:grid-cols-3">
          {item.recent_matches.map((match) => (
            <li key={match.case_id}>
              <Link
                to={`/cases/${match.case_id}`}
                className="flex items-start justify-between gap-2 rounded-lg border bg-card px-3 py-2 hover:border-border-strong"
              >
                <span className="min-w-0">
                  <span className="block truncate text-sm">{match.title}</span>
                  <MonoText className="text-xs text-muted-foreground">
                    {match.reference} · {formatRelative(match.matched_at)}
                  </MonoText>
                </span>
                <ExternalLink className="size-3.5 shrink-0 text-muted-foreground" aria-hidden />
              </Link>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
