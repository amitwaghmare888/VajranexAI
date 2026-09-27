import { ChevronLeft, ChevronRight, FolderOpen, Plus, RotateCw } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router'

import { CasesTable, useCases } from '@/features/cases'
import { Button } from '@/shared/ui/button'
import { EmptyState } from '@/shared/ui/empty-state'
import { PageHeader } from '@/shared/ui/page-header'
import { Skeleton } from '@/shared/ui/skeleton'

const PAGE_SIZE = 20

export function CasesPage() {
  // Cursors of the pages before the current one; the last entry is the current page's cursor.
  const [cursors, setCursors] = useState<(string | null)[]>([null])
  const cursor = cursors[cursors.length - 1] ?? null
  const { data, isPending, isError, error, refetch, isFetching } = useCases(cursor, PAGE_SIZE)
  const newCase = (
    <Button asChild>
      <Link to="/cases/new">
        <Plus aria-hidden />
        New case
      </Link>
    </Button>
  )

  return (
    <div className="space-y-6">
      <PageHeader
        title="Cases"
        description="All investigations in this workspace."
        actions={data && data.items.length > 0 ? newCase : undefined}
      />
      {isPending ? (
        <div className="space-y-2" aria-label="Loading cases">
          {Array.from({ length: 6 }, (_, index) => (
            <Skeleton key={index} className="h-10 w-full" />
          ))}
        </div>
      ) : isError ? (
        <div role="alert" className="rounded-xl border bg-card px-5 py-4 text-sm">
          <p className="font-medium">Cases could not be loaded.</p>
          <details className="mt-1 text-xs text-muted-foreground">
            <summary className="cursor-pointer">Details</summary>
            <p className="mt-1 font-mono">{error.message}</p>
          </details>
          <Button className="mt-3" variant="outline" onClick={() => void refetch()}>
            <RotateCw className={isFetching ? 'animate-spin' : undefined} aria-hidden />
            Retry
          </Button>
        </div>
      ) : data.items.length === 0 && cursors.length === 1 ? (
        <EmptyState
          icon={FolderOpen}
          title="No cases yet"
          description="Create your first case, paste a suspicious message and run an investigation."
          actions={newCase}
        />
      ) : (
        <>
          <CasesTable cases={data.items} />
          <nav aria-label="Pagination" className="flex items-center justify-between text-sm">
            <span className="text-muted-foreground">
              Page {cursors.length} · {data.items.length} cases
            </span>
            <div className="flex gap-2">
              <Button
                variant="outline"
                disabled={cursors.length === 1}
                onClick={() => {
                  setCursors((list) => list.slice(0, -1))
                }}
              >
                <ChevronLeft aria-hidden />
                Previous
              </Button>
              <Button
                variant="outline"
                disabled={!data.next_cursor}
                onClick={() => {
                  setCursors((list) => [...list, data.next_cursor ?? null])
                }}
              >
                Next
                <ChevronRight aria-hidden />
              </Button>
            </div>
          </nav>
        </>
      )}
    </div>
  )
}
