import { useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'

import { notificationKeys } from '@/features/notifications'
import { env } from '@/shared/config/env'

import { caseKeys } from '../api'
import { investigationEventSchema, type InvestigationEvent } from '../types'

const FINAL = new Set(['succeeded', 'failed'])
const NARRATIVE_FINAL = new Set(['succeeded', 'failed', 'skipped'])

interface Stream {
  runId: string | undefined
  events: InvestigationEvent[]
}

/**
 * Progress events of one investigation run over SSE (`/api/v1/investigations/{id}/events`).
 * The server replays stored events first, so a page refresh never loses progress; the browser
 * reconnects with `Last-Event-ID` after a network drop. On the run's final event the case, its
 * runs, its report and the notifications are refetched. When a `narrative` follow-up started
 * (it starts before the run's final event), the stream stays open until the narrative's final
 * event and the report is refetched again, so the LLM narrative replaces the template in place.
 */
export function useInvestigationEvents(caseId: string, runId: string | undefined) {
  const queryClient = useQueryClient()
  const [stream, setStream] = useState<Stream>({ runId: undefined, events: [] })

  useEffect(() => {
    if (!runId || typeof EventSource === 'undefined') return
    const origin = env.apiBaseUrl || window.location.origin
    const source = new EventSource(`${origin}/api/v1/investigations/${runId}/events`, {
      withCredentials: true,
    })
    let narrativePending = false
    const refetch = (...keys: (readonly unknown[])[]) => {
      for (const queryKey of keys) void queryClient.invalidateQueries({ queryKey })
    }
    const onProgress = (message: MessageEvent<string>) => {
      const parsed = investigationEventSchema.safeParse(JSON.parse(message.data))
      if (!parsed.success) return
      const event = parsed.data
      setStream((current) => {
        const events = current.runId === runId ? current.events : []
        return events.some((e) => e.seq === event.seq)
          ? current
          : { runId, events: [...events, event] }
      })
      if (event.node === 'narrative') {
        narrativePending = event.status === 'started'
        if (NARRATIVE_FINAL.has(event.status)) {
          source.close()
          refetch(caseKeys.report(caseId))
        }
      } else if (event.node === 'run' && FINAL.has(event.status)) {
        if (!narrativePending) source.close()
        // A run can match the watchlist, which notifies: refresh the bell too.
        refetch(
          caseKeys.detail(caseId),
          caseKeys.runs(caseId),
          caseKeys.report(caseId),
          notificationKeys.all,
        )
      }
    }
    source.addEventListener('progress', onProgress)
    return () => {
      source.removeEventListener('progress', onProgress)
      source.close()
    }
  }, [caseId, runId, queryClient])

  return { events: stream.runId === runId ? stream.events : [] }
}
