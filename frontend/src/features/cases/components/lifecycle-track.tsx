import { Check } from 'lucide-react'
import { useEffect, useState } from 'react'

import { STAGES } from '@/shared/config/fraud'
import { useReducedMotion } from '@/shared/lib/use-reduced-motion'
import { cn } from '@/shared/lib/utils'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/shared/ui/tooltip'

type StepState = 'reached' | 'current' | 'not-observed' | 'future'

/** What the report says about one stage (CaseReport `stages`). */
export interface StageEvidence {
  id: string
  confidence: number
  reached: boolean
  reasons?: string[]
}

interface LifecycleTrackProps {
  current: string | null | undefined
  reached: string[]
  /** Per-stage score and contributing hints, for the tooltips. */
  stages?: StageEvidence[]
  /** Fill the reached stages one after another, then ring the current one (live runs). */
  animate?: boolean
}

const STAGGER_MS = 120

/** How many of `total` items to show: all at once, or one more every 120 ms. */
function useStagger(total: number, enabled: boolean): number {
  const reduced = useReducedMotion()
  const staggered = enabled && !reduced
  const [shown, setShown] = useState(staggered ? 0 : total)
  const pending = staggered && shown < total
  useEffect(() => {
    if (!pending) return
    const timer = setTimeout(
      () => {
        setShown((count) => count + 1)
      },
      shown === 0 ? 0 : STAGGER_MS,
    )
    return () => {
      clearTimeout(timer)
    }
  }, [pending, shown])
  return staggered ? Math.min(shown, total) : total
}

/**
 * Fraud lifecycle track S1 to S8 (DESIGN.md signature component). Every reached stage is filled
 * with a check, and consecutive reached stages are joined by a solid accent line. Stages before
 * the current one without supporting evidence are dashed and captioned "Not observed" (nothing
 * says they did not happen, only that the evidence does not show them). The current stage has
 * an accent ring; later stages are hollow. Each step has a tooltip with its score and the hints
 * that contributed, and its state as text for screen readers. With `animate`, the reached stages
 * fill in one after another, 120 ms apart (all at once under reduced motion).
 */
export function LifecycleTrack({
  current: currentId,
  reached: reachedIds,
  stages = [],
  animate = false,
}: LifecycleTrackProps) {
  // Fill order: the reached stages and the current one, in lifecycle order.
  const fill = STAGES.filter((s) => reachedIds.includes(s.id) || s.id === currentId).map(
    (s) => s.id,
  )
  const shown = new Set(fill.slice(0, useStagger(fill.length, animate)))
  const reached = reachedIds.filter((id) => shown.has(id))
  const current = currentId && shown.has(currentId) ? currentId : undefined
  const currentIndex = STAGES.findIndex((stage) => stage.id === current)
  const evidence = new Map(stages.map((stage) => [stage.id, stage]))

  function stateOf(index: number, id: string): StepState {
    if (id === current) return 'current'
    if (reached.includes(id)) return 'reached'
    return currentIndex >= 0 && index < currentIndex ? 'not-observed' : 'future'
  }

  return (
    <ol className="grid grid-cols-8" aria-label="Fraud lifecycle">
      {STAGES.map((stage, index) => {
        const state = stateOf(index, stage.id)
        const previous = STAGES[index - 1]
        const joined =
          previous !== undefined &&
          (reached.includes(previous.id) || previous.id === current) &&
          (state === 'reached' || state === 'current')
        const detail = evidence.get(stage.id)
        return (
          <li key={stage.id} className="relative flex flex-col items-center text-center">
            {index > 0 && (
              <span
                aria-hidden
                className={cn(
                  'absolute top-3 right-1/2 left-[-50%] h-px transition-colors duration-200 ease-console',
                  joined ? 'bg-primary' : 'border-t border-dashed',
                )}
              />
            )}
            <Tooltip>
              <TooltipTrigger asChild>
                <button
                  type="button"
                  className="relative z-10 flex flex-col items-center rounded-md focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
                >
                  <span
                    className={cn(
                      'flex size-6 items-center justify-center rounded-full border-2 bg-card transition-[background-color,border-color,box-shadow] duration-200 ease-console',
                      state === 'reached' && 'border-primary bg-primary text-primary-foreground',
                      state === 'current' && 'border-primary ring-4 ring-primary/25',
                      state === 'not-observed' && 'border-dashed border-muted-foreground/50',
                      state === 'future' && 'border-border-strong',
                    )}
                  >
                    {state === 'reached' && (
                      <Check className="size-3.5 animate-in duration-200 zoom-in-50" aria-hidden />
                    )}
                    {state === 'current' && (
                      <span className="size-2 rounded-full bg-primary" aria-hidden />
                    )}
                  </span>
                  <span
                    className={cn(
                      'mt-2 font-mono text-xs',
                      state === 'current' || state === 'reached'
                        ? 'text-primary'
                        : 'text-muted-foreground',
                    )}
                  >
                    S{stage.number}
                  </span>
                  <span
                    className={cn(
                      'text-xs',
                      state === 'current' ? 'font-medium text-foreground' : 'text-muted-foreground',
                    )}
                  >
                    {stage.shortLabel}
                  </span>
                  <span className="sr-only">{STATE_LABEL[state]}</span>
                </button>
              </TooltipTrigger>
              <TooltipContent side="bottom" className="max-w-72 text-left">
                <StageTooltip label={stage.label} state={state} detail={detail} />
              </TooltipContent>
            </Tooltip>
            {state === 'not-observed' && (
              <span className="text-[10px] tracking-[0.04em] text-muted-foreground uppercase">
                Not observed
              </span>
            )}
          </li>
        )
      })}
    </ol>
  )
}

function StageTooltip({
  label,
  state,
  detail,
}: {
  label: string
  state: StepState
  detail: StageEvidence | undefined
}) {
  return (
    <div className="space-y-1">
      <p className="font-medium">
        {label} · {STATE_LABEL[state]}
      </p>
      {detail ? (
        <>
          <p className="font-mono text-[11px]">
            score {detail.confidence.toFixed(2)} (reached at 0.50, capped at 0.95)
          </p>
          <ul className="list-disc space-y-0.5 pl-4">
            {(detail.reasons ?? []).map((reason) => (
              <li key={reason}>{reason}</li>
            ))}
          </ul>
        </>
      ) : (
        <p>No evidence in this case points to this stage.</p>
      )}
    </div>
  )
}

const STATE_LABEL: Record<StepState, string> = {
  reached: 'reached',
  current: 'current stage',
  'not-observed': 'not observed',
  future: 'not observed',
}
