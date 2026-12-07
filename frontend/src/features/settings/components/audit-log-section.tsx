import { RotateCw, ScrollText } from 'lucide-react'
import { useState } from 'react'

import { formatDateTime } from '@/shared/lib/format-date'
import { Button } from '@/shared/ui/button'
import { EmptyState } from '@/shared/ui/empty-state'
import { MonoText } from '@/shared/ui/mono-text'
import { Skeleton } from '@/shared/ui/skeleton'

import { useAuditLog, useMembers, type AuditFilters } from '../api'

/** Audit actions the server records (backend AuditAction), with readable labels. */
const ACTIONS: Record<string, string> = {
  login: 'Signed in',
  login_failed: 'Sign-in failed',
  logout: 'Signed out',
  signup: 'Signed up',
  token_reuse: 'Session token reused',
  password_change: 'Changed password',
  create: 'Created',
  view: 'Viewed',
  update: 'Updated',
  delete: 'Deleted',
  export: 'Exported',
  role_change: 'Changed role',
  deactivate: 'Deactivated member',
  reactivate: 'Reactivated member',
  quick_check: 'Ran a Quick Check',
}
const TH = 'px-3 py-2 font-medium whitespace-nowrap'
const SELECT =
  'h-8 rounded-md border border-input bg-surface-3 px-2 text-sm focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none'

/** The workspace audit log (admins): newest first, filter by action and member, read-only. */
export function AuditLogSection() {
  const [filters, setFilters] = useState<AuditFilters>({})
  const members = useMembers()
  const log = useAuditLog(filters, true)
  const entries = log.data?.pages.flatMap((page) => page.items) ?? []

  return (
    <section aria-labelledby="audit-title" className="rounded-xl border bg-card">
      <div className="flex flex-wrap items-end justify-between gap-3 border-b px-5 py-4">
        <div>
          <h2 id="audit-title" className="text-base font-semibold">
            Audit log
          </h2>
          <p className="mt-1 text-[13px] text-muted-foreground">
            Who did what, when and from where. Read-only: entries are never changed or deleted.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <select
            aria-label="Filter by action"
            className={SELECT}
            value={filters.action ?? ''}
            onChange={(event) => {
              setFilters({ ...filters, action: event.target.value || undefined })
            }}
          >
            <option value="">All actions</option>
            {Object.entries(ACTIONS).map(([id, label]) => (
              <option key={id} value={id}>
                {label}
              </option>
            ))}
          </select>
          <select
            aria-label="Filter by member"
            className={SELECT}
            value={filters.actor ?? ''}
            onChange={(event) => {
              setFilters({ ...filters, actor: event.target.value || undefined })
            }}
          >
            <option value="">All members</option>
            {members.data?.map((member) => (
              <option key={member.id} value={member.id}>
                {member.name}
              </option>
            ))}
          </select>
        </div>
      </div>
      {log.isPending ? (
        <div className="space-y-2 p-5" aria-busy="true" aria-label="Loading the audit log">
          <Skeleton className="h-8 w-full" />
          <Skeleton className="h-8 w-full" />
          <Skeleton className="h-8 w-full" />
        </div>
      ) : log.isError ? (
        <div role="alert" className="px-5 py-4 text-sm">
          <p className="font-medium">The audit log could not be loaded.</p>
          <Button className="mt-3" variant="outline" onClick={() => void log.refetch()}>
            <RotateCw aria-hidden />
            Retry
          </Button>
        </div>
      ) : entries.length === 0 ? (
        <EmptyState
          className="rounded-none border-0"
          icon={ScrollText}
          title="No matching entries"
          description="Nothing was recorded for these filters."
          actions={
            <Button
              variant="outline"
              onClick={() => {
                setFilters({})
              }}
            >
              Clear filters
            </Button>
          }
        />
      ) : (
        <>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="text-left text-xs text-muted-foreground">
                <tr className="border-b">
                  <th scope="col" className={`${TH} pl-5`}>
                    Time
                  </th>
                  <th scope="col" className={TH}>
                    Member
                  </th>
                  <th scope="col" className={TH}>
                    Action
                  </th>
                  <th scope="col" className={TH}>
                    Target
                  </th>
                  <th scope="col" className={`${TH} pr-5`}>
                    IP
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y">
                {entries.map((entry) => (
                  <tr key={entry.id} className="hover:bg-surface-2">
                    <td className="px-3 py-2 pl-5 font-mono text-xs whitespace-nowrap tabular-nums">
                      {formatDateTime(entry.created_at)}
                    </td>
                    <td className="px-3 py-2 whitespace-nowrap">
                      {entry.actor_name ?? <span className="text-muted-foreground">System</span>}
                    </td>
                    <td className="px-3 py-2 whitespace-nowrap">
                      {ACTIONS[entry.action] ?? entry.action}
                    </td>
                    <td className="px-3 py-2 whitespace-nowrap">
                      <span className="text-muted-foreground">{entry.target_type}</span>
                      {entry.target_id && (
                        <MonoText className="ml-1.5 text-xs" title={entry.target_id}>
                          {entry.target_id.slice(0, 8)}
                        </MonoText>
                      )}
                    </td>
                    <td className="px-3 py-2 pr-5">
                      <MonoText className="text-xs text-muted-foreground">
                        {entry.ip ?? 'Unknown'}
                      </MonoText>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {log.hasNextPage && (
            <div className="border-t px-5 py-3">
              <Button
                variant="outline"
                size="sm"
                disabled={log.isFetchingNextPage}
                onClick={() => void log.fetchNextPage()}
              >
                {log.isFetchingNextPage ? 'Loading…' : 'Load older entries'}
              </Button>
            </div>
          )}
        </>
      )}
    </section>
  )
}
