import { ChevronLeft, ChevronRight, FolderOpen, Plus, RotateCw, SearchX } from 'lucide-react'
import { useState } from 'react'
import { Link, useSearchParams } from 'react-router'

import { CasesTable, useCases, type CaseFilters } from '@/features/cases'
import { STAGES } from '@/shared/config/fraud'
import { defang } from '@/shared/lib/defang'
import { Button } from '@/shared/ui/button'
import { MonoText } from '@/shared/ui/mono-text'
import { EmptyState } from '@/shared/ui/empty-state'
import { PageHeader } from '@/shared/ui/page-header'
import { Skeleton } from '@/shared/ui/skeleton'

const PAGE_SIZE = 20

/** An entity key ("Phone:+919876543210") for display: phones masked, links defanged. */
function entityLabel(key: string): string {
  const split = key.indexOf(':')
  const type = key.slice(0, split)
  const value = key.slice(split + 1)
  if (type === 'Phone') return `${type} ••${value.slice(-3)}`
  if (type === 'URL' || type === 'Domain') return `${type} ${defang(value)}`
  return `${type} ${value}`
}

/** Filters from the URL (`?stage=<id>&entity=<key>`), set by the dashboard links. */
function useCaseFilters(): [CaseFilters, () => void] {
  const [params, setParams] = useSearchParams()
  const stage = STAGES.find((item) => item.id === params.get('stage'))?.id as CaseFilters['stage']
  const entity = params.get('entity') ?? undefined
  return [
    { stage, entity },
    () => {
      setParams({})
    },
  ]
}

export function CasesPage() {
  const [filters, clearFilters] = useCaseFilters()
  const filterKey = `${filters.stage ?? ''}|${filters.entity ?? ''}`
  // Cursors of the pages before the current one; the last entry is the current page's cursor.
  const [cursors, setCursors] = useState<(string | null)[]>([null])
  const [pagedFilter, setPagedFilter] = useState(filterKey)
  if (pagedFilter !== filterKey) {
    setPagedFilter(filterKey)
    setCursors([null])
  }
  const filtered = Boolean(filters.stage ?? filters.entity)
  const cursor = cursors[cursors.length - 1] ?? null
  const { data, isPending, isError, error, refetch, isFetching } = useCases(
    cursor,
    PAGE_SIZE,
    filters,
  )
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
        actions={data && (data.items.length > 0 || filtered) ? newCase : undefined}
      />
      {filtered && <FilterBar filters={filters} onClear={clearFilters} />}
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
      ) : data.items.length === 0 && cursors.length === 1 && filtered ? (
        <EmptyState
          icon={SearchX}
          title="No matching cases"
          description="No case in this workspace matches these filters."
          actions={
            <Button variant="outline" onClick={clearFilters}>
              Clear filters
            </Button>
          }
        />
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

function FilterBar({ filters, onClear }: { filters: CaseFilters; onClear: () => void }) {
  const stage = STAGES.find((item) => item.id === filters.stage)
  return (
    <div className="flex flex-wrap items-center gap-2 text-[13px]" aria-label="Active filters">
      <span className="text-muted-foreground">Filtered by</span>
      {stage && (
        <span className="inline-flex h-[22px] items-center gap-1.5 rounded-md border bg-surface-2 px-2 text-xs">
          <span className="text-muted-foreground">Stage</span>
          <MonoText>S{stage.number}</MonoText> {stage.label}
        </span>
      )}
      {filters.entity && (
        <span className="inline-flex h-[22px] max-w-80 items-center gap-1.5 rounded-md border bg-surface-2 px-2 text-xs">
          <span className="text-muted-foreground">Identifier</span>
          <MonoText truncate className="min-w-0">
            {entityLabel(filters.entity)}
          </MonoText>
        </span>
      )}
      <Button variant="ghost" size="sm" onClick={onClear}>
        Clear filters
      </Button>
    </div>
  )
}
