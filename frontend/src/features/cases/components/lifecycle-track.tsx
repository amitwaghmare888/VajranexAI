import { Check } from 'lucide-react'

import { STAGES } from '@/shared/config/fraud'
import { cn } from '@/shared/lib/utils'

type StepState = 'reached' | 'current' | 'skipped' | 'future'

interface LifecycleTrackProps {
  current: string | null | undefined
  reached: string[]
}

/**
 * Fraud lifecycle track S1 to S8 (DESIGN.md signature component). Reached steps are filled
 * with a check and joined by a solid accent line, steps before the current one that were not
 * reached are dashed and captioned "Skipped", the current step has an accent ring, later steps
 * are hollow. State is also given as text for screen readers.
 */
export function LifecycleTrack({ current, reached }: LifecycleTrackProps) {
  const currentIndex = STAGES.findIndex((stage) => stage.id === current)

  function stateOf(index: number, id: string): StepState {
    if (id === current) return 'current'
    if (reached.includes(id)) return 'reached'
    return currentIndex >= 0 && index < currentIndex ? 'skipped' : 'future'
  }

  return (
    <ol className="grid grid-cols-8" aria-label="Fraud lifecycle">
      {STAGES.map((stage, index) => {
        const state = stateOf(index, stage.id)
        const solid = currentIndex >= 0 && index < currentIndex
        return (
          <li key={stage.id} className="relative flex flex-col items-center text-center">
            {index > 0 && (
              <span
                aria-hidden
                className={cn(
                  'absolute top-3 right-1/2 left-[-50%] h-px',
                  solid || state === 'current' ? 'bg-primary' : 'border-t border-dashed',
                )}
              />
            )}
            <span
              className={cn(
                'relative z-10 flex size-6 items-center justify-center rounded-full border-2 bg-card',
                state === 'reached' && 'border-primary bg-primary text-primary-foreground',
                state === 'current' && 'border-primary ring-4 ring-primary/25',
                state === 'skipped' && 'border-dashed border-muted-foreground/50',
                state === 'future' && 'border-border-strong',
              )}
            >
              {state === 'reached' && <Check className="size-3.5" aria-hidden />}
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
            {state === 'skipped' && (
              <span className="text-[10px] tracking-[0.04em] text-muted-foreground uppercase">
                Skipped
              </span>
            )}
            <span className="sr-only">{STATE_LABEL[state]}</span>
          </li>
        )
      })}
    </ol>
  )
}

const STATE_LABEL: Record<StepState, string> = {
  reached: 'reached',
  current: 'current stage',
  skipped: 'skipped',
  future: 'not reached',
}
