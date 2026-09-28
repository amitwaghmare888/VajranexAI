import { CalendarClock, RotateCw } from 'lucide-react'

import { Button } from '@/shared/ui/button'
import { EmptyState } from '@/shared/ui/empty-state'
import { Skeleton } from '@/shared/ui/skeleton'
import { StagePill } from '@/shared/ui/stage-pill'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/shared/ui/tooltip'

import { useCaseTimeline } from '../api'
import type { TimelineItem } from '../types'
import { SimulatedBadge } from './simulated-badge'

const DAY = new Intl.DateTimeFormat('en-IN', {
  weekday: 'short',
  day: 'numeric',
  month: 'short',
  year: 'numeric',
})
const TIME = new Intl.DateTimeFormat('en-IN', { hour: '2-digit', minute: '2-digit' })
const SOURCE: Record<TimelineItem['time_source'], string> = {
  message: 'Message time',
  document: 'Document date',
  event: 'Event time',
  added: 'Added to the case (no time of its own)',
}

/** Evidence in the order it happened, grouped by day, with stage pills (DESIGN.md 9.6). */
export function TimelineTab({ caseId }: { caseId: string }) {
  const timeline = useCaseTimeline(caseId)
  if (timeline.isPending) {
    return (
      <div className="space-y-3" aria-busy="true" aria-label="Loading timeline">
        {[0, 1, 2].map((key) => (
          <Skeleton key={key} className="h-16 w-full" />
        ))}
      </div>
    )
  }
  if (timeline.isError) {
    return (
      <div role="alert" className="rounded-xl border bg-card px-5 py-4 text-sm">
        <p className="font-medium">The timeline could not be loaded.</p>
        <Button className="mt-3" variant="outline" onClick={() => void timeline.refetch()}>
          <RotateCw aria-hidden />
          Retry
        </Button>
      </div>
    )
  }
  if (timeline.data.length === 0) {
    return (
      <EmptyState
        icon={CalendarClock}
        title="Nothing on the timeline yet"
        description="Evidence appears here in the order it happened once it is added."
      />
    )
  }
  const days = new Map<string, TimelineItem[]>()
  for (const item of timeline.data) {
    const day = DAY.format(new Date(item.occurred_at))
    days.set(day, [...(days.get(day) ?? []), item])
  }
  return (
    <div className="space-y-5">
      {[...days.entries()].map(([day, items]) => (
        <section key={day} aria-label={day} className="rounded-xl border bg-card">
          <h2 className="border-b px-5 py-2.5 text-xs font-medium text-muted-foreground">{day}</h2>
          <ol className="divide-y">
            {items.map((item) => (
              <TimelineRow key={item.evidence_id} item={item} />
            ))}
          </ol>
        </section>
      ))}
    </div>
  )
}

function TimelineRow({ item }: { item: TimelineItem }) {
  return (
    <li className="grid grid-cols-[64px_minmax(0,1fr)] gap-3 px-5 py-3">
      <time
        dateTime={item.occurred_at}
        title={SOURCE[item.time_source]}
        className={
          item.time_source === 'added'
            ? 'font-mono text-xs text-muted-foreground italic'
            : 'font-mono text-xs'
        }
      >
        {TIME.format(new Date(item.occurred_at))}
      </time>
      <div className="min-w-0">
        <p className="flex flex-wrap items-center gap-2 text-sm">
          <span className="font-medium">{item.sender ?? item.source_name}</span>
          {item.simulated && <SimulatedBadge />}
          {item.media && (
            <span className="rounded-md border bg-surface-2 px-1.5 py-px text-xs text-muted-foreground">
              {item.media}
            </span>
          )}
          {item.time_source === 'added' && (
            <span className="text-xs text-muted-foreground">added to the case</span>
          )}
        </p>
        {item.excerpt && (
          <p className="mt-1 line-clamp-3 font-mono text-[13px] whitespace-pre-line text-muted-foreground">
            {item.excerpt}
          </p>
        )}
        {item.stage_hints.length > 0 && (
          <div className="mt-2 flex flex-wrap gap-1.5">
            {item.stage_hints.map((hint) => (
              <Tooltip key={hint.stage}>
                <TooltipTrigger asChild>
                  <button
                    type="button"
                    className="rounded-md focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
                  >
                    <StagePill stage={hint.stage} variant="short" />
                  </button>
                </TooltipTrigger>
                <TooltipContent className="max-w-64">{hint.reason}</TooltipContent>
              </Tooltip>
            ))}
          </div>
        )}
      </div>
    </li>
  )
}
