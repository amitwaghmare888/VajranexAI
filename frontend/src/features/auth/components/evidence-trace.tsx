import { useEffect, useRef, useState, type ReactNode } from 'react'

import { STAGES, stageInfo } from '@/shared/config/fraud'
import { cn } from '@/shared/lib/utils'
import { useReducedMotion } from '@/shared/lib/use-reduced-motion'
import { ConfidenceBar } from '@/shared/ui/confidence-bar'
import { EntityChip } from '@/shared/ui/entity-chip'
import { HighlightedExcerpt } from '@/shared/ui/highlighted-excerpt'
import { SeverityDot } from '@/shared/ui/severity-dot'
import { StatusChip } from '@/shared/ui/status-chip'

import {
  TRACE_FADE_MS,
  TRACE_ROW_STAGGER_MS,
  TRACE_SCENARIO_MS,
  TRACE_SCENARIOS,
  TRACE_START_DELAY_MS,
  type TraceScenario,
} from '../lib/trace-scenarios'

interface EvidenceTraceProps {
  /** Called as each scenario starts playing, so the globe can light a trail in step. */
  onScenarioStart?: () => void
  className?: string
}

type Phase = 'waiting' | 'shown' | 'leaving'

/**
 * Obsidian threat-intel preview card on the sign-in story panel that plays one synthetic
 * investigation (excerpt, monospace entity pills, campaign, claim, lifecycle stage) in ~6 s,
 * then crossfades to the next. Color is reserved strictly for risk severity.
 */
export function EvidenceTrace({ onScenarioStart, className }: EvidenceTraceProps) {
  const reducedMotion = useReducedMotion()
  const [index, setIndex] = useState(0)
  const [phase, setPhase] = useState<Phase>('waiting')
  const onStart = useRef(onScenarioStart)
  useEffect(() => {
    onStart.current = onScenarioStart
  }, [onScenarioStart])

  useEffect(() => {
    if (reducedMotion) return undefined
    let timer = 0
    const show = () => {
      setPhase('shown')
      onStart.current?.()
      timer = window.setTimeout(leave, TRACE_SCENARIO_MS - TRACE_FADE_MS)
    }
    const leave = () => {
      setPhase('leaving')
      timer = window.setTimeout(() => {
        setIndex((current) => (current + 1) % TRACE_SCENARIOS.length)
        show()
      }, TRACE_FADE_MS)
    }
    timer = window.setTimeout(show, TRACE_START_DELAY_MS)
    return () => {
      window.clearTimeout(timer)
    }
  }, [reducedMotion])

  const scenario = TRACE_SCENARIOS[index] ?? TRACE_SCENARIOS[0]
  if (!scenario) return null
  const animate = !reducedMotion && phase === 'shown'
  const hidden = !reducedMotion && phase !== 'shown'

  return (
    <div
      aria-hidden
      data-testid="evidence-trace"
      className={cn(
        'rounded-xl border border-border bg-card/95 p-4 shadow-[inset_0_1px_0_0_rgb(255_255_255/0.04)] backdrop-blur-[2px] dark:border-zinc-800/80',
        className,
      )}
    >
      <div className="flex items-center justify-between gap-3 border-b border-border pb-3 dark:border-zinc-800/80">
        <div
          className={cn(
            'flex min-w-0 items-center gap-2 transition-opacity duration-300 ease-out',
            hidden && 'opacity-0',
          )}
        >
          <p className="truncate text-[13px] font-medium text-foreground">{scenario.title}</p>
          <span className="shrink-0 rounded border border-border bg-background px-1.5 py-0.5 font-mono text-[10px] tracking-wider text-muted-foreground uppercase tabular-nums dark:border-zinc-800/80">
            {scenario.channel}
          </span>
        </div>
        <div
          className={cn(
            'flex shrink-0 items-center gap-2.5 transition-opacity duration-300 ease-out',
            hidden && 'opacity-0',
          )}
        >
          <SeverityDot severity={scenario.severity} className="text-xs" />
          <span className="font-mono text-[10px] tracking-wider text-tertiary uppercase">
            Synthetic
          </span>
        </div>
      </div>
      <ol
        key={index}
        className={cn(
          'relative mt-3.5 space-y-3 transition-opacity duration-300 ease-out',
          'before:absolute before:top-2 before:bottom-2 before:left-[3px] before:w-px before:bg-border',
          hidden && 'opacity-0',
        )}
      >
        {rows(scenario).map((row, i) => (
          <li
            key={i}
            className={cn(
              'relative pl-5',
              animate &&
                'animate-in duration-300 ease-out fill-mode-both fade-in slide-in-from-bottom-1',
            )}
            style={
              animate ? { animationDelay: `${String(i * TRACE_ROW_STAGGER_MS)}ms` } : undefined
            }
          >
            <span className="absolute top-1.5 left-0 size-[7px] rounded-full border border-border-strong bg-card" />
            {row}
          </li>
        ))}
      </ol>
    </div>
  )
}

function rows(s: TraceScenario): ReactNode[] {
  const next = stageInfo(s.next.stage)
  return [
    <div
      key="excerpt"
      className="rounded-lg border border-border bg-background px-3 py-2 dark:border-zinc-800/80"
    >
      <HighlightedExcerpt excerpt={s.excerpt} className="line-clamp-2 min-h-10 text-xs leading-5" />
    </div>,
    <div key="entities" className="flex flex-wrap gap-1.5 overflow-hidden">
      {s.entities.map((entity) => (
        <EntityChip
          key={entity.value}
          type={entity.type}
          value={entity.value}
          severity={entity.severity}
        />
      ))}
    </div>,
    <p key="campaign" className="text-[13px] text-muted-foreground">
      Seen in{' '}
      <span className="font-mono text-foreground tabular-nums">{s.campaign.otherCases}</span> other
      cases
      <span className="ml-2 rounded-md border border-border bg-surface-2 px-1.5 py-0.5 font-mono text-[11px] text-foreground dark:border-zinc-800/80">
        {s.campaign.name}
      </span>
    </p>,
    <div key="claim" className="space-y-1.5">
      <div className="flex items-center gap-2">
        <StatusChip status={s.claim.status} />
        <span className="truncate text-[13px] text-foreground">{s.claim.statement}</span>
      </div>
      <div className="flex items-center gap-3 font-mono text-[11px] text-muted-foreground tabular-nums">
        <ConfidenceBar
          value={s.claim.confidence}
          label="Claim confidence"
          tone={s.severity}
          className="w-28"
        />
        <span>{s.claim.sources} independent sources</span>
      </div>
    </div>,
    <div key="stage" className="space-y-1.5">
      <div className="flex gap-1">
        {STAGES.map((stage) => (
          <span
            key={stage.number}
            className={cn(
              'h-1 flex-1 rounded-full',
              stage.number <= s.stage && 'bg-foreground',
              stage.number === s.next.stage &&
                'bg-foreground/20 outline outline-1 outline-foreground/45',
              stage.number > s.stage && stage.number !== s.next.stage && 'bg-surface-3',
            )}
          />
        ))}
      </div>
      <p className="flex justify-between gap-2 text-xs text-muted-foreground">
        <span>
          <span className="font-mono text-foreground tabular-nums">S{s.stage}</span>{' '}
          {stageInfo(s.stage)?.label}
        </span>
        <span className="font-mono tabular-nums">
          Next: {next?.label} ·{' '}
          <span className="text-foreground">{s.next.probability.toFixed(2)}</span>
        </span>
      </p>
    </div>,
  ]
}
