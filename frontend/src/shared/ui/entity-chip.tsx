import { ENTITY_LABEL, type EntityKind } from '@/shared/config/fraud'
import { cn } from '@/shared/lib/utils'

import { MonoText } from './mono-text'

/** Entity colours (DESIGN.md). Transaction reuses Account; Device reuses Document. */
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

interface EntityChipProps {
  type: EntityKind
  /** The identifier, already masked or defanged by the caller (e.g. technova-careers[.]in). */
  value: string
  /** Show the entity type as text (default). When hidden it stays available to screen readers. */
  showType?: boolean
  className?: string
}

/** An extracted identifier: entity-type dot, type label and the value in monospace. */
export function EntityChip({ type, value, showType = true, className }: EntityChipProps) {
  return (
    <span
      data-entity={type}
      className={cn(
        'inline-flex h-[22px] max-w-full items-center gap-1.5 rounded-md border bg-surface-2 px-2 text-xs',
        className,
      )}
    >
      <span aria-hidden className={cn('size-1.5 shrink-0 rounded-full', DOT[type])} />
      <span className={showType ? 'text-muted-foreground' : 'sr-only'}>{ENTITY_LABEL[type]}</span>
      <MonoText truncate className="min-w-0 text-foreground">
        {value}
      </MonoText>
    </span>
  )
}
