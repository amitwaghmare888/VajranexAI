import { ENTITY_LABEL, type EntityKind, type Severity } from '@/shared/config/fraud'
import { cn } from '@/shared/lib/utils'

import { MonoText } from './mono-text'

/** Entity indicator dots use neutral monochrome tokens; color is reserved strictly for risk severity. */
const DOT: Record<EntityKind, string> = {
  person: 'bg-entity-person',
  phone: 'bg-entity-phone',
  email: 'bg-entity-email',
  url: 'bg-entity-url',
  domain: 'bg-entity-domain',
  ip: 'bg-entity-ip',
  upi: 'bg-entity-upi',
  account: 'bg-entity-upi',
  organization: 'bg-entity-organization',
  message: 'bg-entity-message',
  document: 'bg-entity-document',
  transaction: 'bg-entity-upi',
  device: 'bg-entity-document',
}

const SEVERITY_PILL: Record<Severity, string> = {
  critical: 'border-severity-critical/50 bg-severity-critical/10',
  high: 'border-severity-high/50 bg-severity-high/10',
  medium: 'border-severity-medium/50 bg-severity-medium/10',
  low: 'border-border bg-surface-1',
}

interface EntityChipProps {
  type: EntityKind
  /** The identifier, already masked or defanged by the caller (e.g. technova-careers[.]in). */
  value: string
  /** Show the entity type as text (default). When hidden it stays available to screen readers. */
  showType?: boolean
  /** Risk severity when known; severity is the sole source of chromatic highlight on pills. */
  severity?: Severity
  /** Threat-intelligence sources that flagged the identifier: source -> malicious|suspicious. */
  threatIntel?: Record<string, string>
  className?: string
}

/**
 * Void-Emerald monospace indicator pill (`JetBrains Mono` + `tabular-nums`):
 * emerald/slate/amber signal dot, uppercase type tag, indicator value, and threat severity highlight.
 */
export function EntityChip({
  type,
  value,
  showType = true,
  severity,
  threatIntel,
  className,
}: EntityChipProps) {
  const flagged = Object.entries(threatIntel ?? {})
  const malicious = flagged.some(([, verdict]) => verdict === 'malicious')
  const suspicious = !malicious && flagged.some(([, verdict]) => verdict === 'suspicious')
  const resolvedSeverity: Severity | undefined =
    severity ?? (malicious ? 'critical' : suspicious ? 'medium' : undefined)

  return (
    <span
      data-entity={type}
      data-severity={resolvedSeverity}
      className={cn(
        'inline-flex h-6 max-w-full items-center gap-1.5 rounded-md border border-border bg-surface-2 px-2 font-mono text-[11px] tabular-nums shadow-[inset_0_1px_0_0_rgba(134,239,172,0.08)]',
        resolvedSeverity && SEVERITY_PILL[resolvedSeverity],
        className,
      )}
    >
      <span
        aria-hidden
        className={cn(
          'size-1.5 shrink-0 rounded-full',
          DOT[type],
          resolvedSeverity === 'critical' && 'bg-severity-critical',
          resolvedSeverity === 'high' && 'bg-severity-high',
          resolvedSeverity === 'medium' && 'bg-severity-medium',
        )}
      />
      <span
        className={
          showType
            ? 'shrink-0 text-[10px] font-medium tracking-wider text-muted-foreground uppercase'
            : 'sr-only'
        }
      >
        {ENTITY_LABEL[type]}
      </span>
      <MonoText truncate className="min-w-0 text-foreground">
        {value}
      </MonoText>
      {flagged.length > 0 && (
        <span
          className={cn(
            'shrink-0 border-l border-border pl-1.5 text-[10px] font-medium tracking-wider uppercase',
            malicious ? 'text-severity-critical' : 'text-severity-medium',
          )}
          title={flagged.map(([source, verdict]) => `${source}: ${verdict}`).join(', ')}
        >
          {malicious ? 'Malicious' : 'Suspicious'} · {flagged.length}
        </span>
      )}
    </span>
  )
}
