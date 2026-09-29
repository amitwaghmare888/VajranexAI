import { Eye, Plus, RotateCw, Search } from 'lucide-react'
import { useState } from 'react'

import { useMe } from '@/features/auth'
import { Button } from '@/shared/ui/button'
import { EmptyState } from '@/shared/ui/empty-state'
import { PageHeader } from '@/shared/ui/page-header'
import { Skeleton } from '@/shared/ui/skeleton'
import { StatCard } from '@/shared/ui/stat-card'

import { useWatchlist } from '../api'
import { IDENTIFIER_TYPES, type WatchlistFilters } from '../types'
import { WatchlistDialog } from './watchlist-dialog'
import { WatchlistTable } from './watchlist-table'

const SELECT = 'h-8 rounded-lg border bg-surface-3 px-2 text-sm'

/** Watchlist page (Stitch `watchlist`): stats, filters and the entries with recent matches. */
export function WatchlistView() {
  const [filters, setFilters] = useState<WatchlistFilters>({})
  const [adding, setAdding] = useState(false)
  const watchlist = useWatchlist(filters)
  const { data: account } = useMe()
  const canEdit = account?.role !== 'viewer'
  const filtered = Boolean(filters.q) || filters.type !== undefined || filters.status !== undefined
  const addButton = canEdit ? (
    <Button
      onClick={() => {
        setAdding(true)
      }}
    >
      <Plus aria-hidden />
      Add identifier
    </Button>
  ) : undefined

  return (
    <div className="space-y-6">
      <PageHeader
        title="Watchlist"
        description="Identifiers marked by investigators. New evidence containing them is flagged automatically."
        actions={addButton}
      />
      {watchlist.isError ? (
        <div role="alert" className="rounded-xl border bg-card px-5 py-4 text-sm">
          <p className="font-medium">The watchlist could not be loaded.</p>
          <Button className="mt-3" variant="outline" onClick={() => void watchlist.refetch()}>
            <RotateCw aria-hidden />
            Retry
          </Button>
        </div>
      ) : (
        <>
          <div className="grid gap-4 sm:grid-cols-2">
            <StatCard
              label="Matches this week"
              value={watchlist.data?.matches_this_week ?? 0}
              hint="Watchlisted identifiers found by investigations in the last 7 days"
              loading={watchlist.isPending}
            />
            <StatCard
              label="Cases auto-flagged"
              value={watchlist.data?.cases_flagged ?? 0}
              hint="Cases in which an investigation found a watchlisted identifier"
              loading={watchlist.isPending}
            />
          </div>
          <div
            role="search"
            className="flex flex-wrap items-center gap-2 rounded-xl border bg-card p-2"
          >
            <div className="relative min-w-60 flex-1">
              <Search
                className="pointer-events-none absolute top-1/2 left-2.5 size-3.5 -translate-y-1/2 text-muted-foreground"
                aria-hidden
              />
              <input
                type="search"
                aria-label="Search identifiers and notes"
                placeholder="Search identifiers, notes…"
                value={filters.q ?? ''}
                onChange={(event) => {
                  setFilters((f) => ({ ...f, q: event.target.value }))
                }}
                className="h-8 w-full rounded-lg border bg-surface-3 pr-2 pl-8 text-sm placeholder:text-muted-foreground focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
              />
            </div>
            <select
              aria-label="Type"
              className={SELECT}
              value={filters.type ?? ''}
              onChange={(event) => {
                const type = IDENTIFIER_TYPES.find((t) => t === event.target.value)
                setFilters((f) => ({ ...f, type }))
              }}
            >
              <option value="">All types</option>
              {IDENTIFIER_TYPES.map((type) => (
                <option key={type} value={type}>
                  {type === 'Account' ? 'UPI / Account' : type}
                </option>
              ))}
            </select>
            <select
              aria-label="Status"
              className={SELECT}
              value={filters.status ?? ''}
              onChange={(event) => {
                const value = event.target.value
                setFilters((f) => ({
                  ...f,
                  status: value === 'malicious' || value === 'suspicious' ? value : undefined,
                }))
              }}
            >
              <option value="">All statuses</option>
              <option value="malicious">Malicious</option>
              <option value="suspicious">Suspicious</option>
            </select>
          </div>
          {watchlist.isPending ? (
            <Skeleton className="h-64 w-full rounded-xl" aria-label="Loading watchlist" />
          ) : watchlist.data.items.length > 0 ? (
            <WatchlistTable items={watchlist.data.items} canEdit={canEdit} />
          ) : filtered ? (
            <p className="rounded-xl border bg-card px-5 py-8 text-center text-sm text-muted-foreground">
              No entry matches these filters.
            </p>
          ) : (
            <EmptyState
              icon={Eye}
              title="Your watchlist is empty"
              description="Add a phone number, URL, domain, email or account; new cases containing it are flagged."
              actions={addButton}
            />
          )}
        </>
      )}
      <WatchlistDialog open={adding} onOpenChange={setAdding} />
    </div>
  )
}
