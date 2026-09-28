import type { ThreatIntelSource } from './types'

export type Tone = 'online' | 'degraded' | 'muted'

export const TONE_DOT: Record<Tone, string> = {
  online: 'bg-status-online',
  degraded: 'bg-status-degraded',
  muted: 'bg-muted-foreground/50',
}

/** One status for a source, most limiting first: what an investigation can expect from it. */
export function sourceStatus(source: ThreatIntelSource): { label: string; tone: Tone } {
  if (source.mode === 'disabled') return { label: 'Off', tone: 'muted' }
  if (source.mode === 'fixtures') return { label: 'Recorded fixtures', tone: 'online' }
  if (!source.configured) return { label: 'Not configured', tone: 'muted' }
  if (source.circuit === 'open') return { label: 'Paused after failures', tone: 'degraded' }
  if (source.over_budget) return { label: 'Over budget', tone: 'degraded' }
  return { label: 'Ready', tone: 'online' }
}

/** "42 of 500 today" or "3 of 1,000 this month". */
export function usageText(source: ThreatIntelSource): string {
  const period = source.budget_period === 'day' ? 'today' : 'this month'
  return `${source.used.toLocaleString('en-IN')} of ${source.budget.toLocaleString('en-IN')} ${period}`
}
