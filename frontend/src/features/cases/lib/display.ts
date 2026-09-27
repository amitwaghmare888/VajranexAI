import type { ClaimStatus, EntityKind, Severity } from '@/shared/config/fraud'

/** Backend enums are upper case (HIGH, CONFIRMED); display vocabulary is lower case. */
export function toSeverity(value: string): Severity {
  return value.toLowerCase() as Severity
}

export function toClaimStatus(value: string): ClaimStatus {
  return value.toLowerCase() as ClaimStatus
}

/** Entity chip kind; a UPI ID is an `Account` in the backend but shown as UPI. */
export function toEntityKind(type: string, value: string): EntityKind {
  if (type === 'Account' && value.includes('@')) return 'upi'
  return type.toLowerCase() as EntityKind
}

/** Defang links so they never render as clickable in evidence views (technova[.]in). */
export function defang(value: string): string {
  return value.replace(/^http/i, 'hxxp').replace(/\.(?=[^./]+(?:\/|$))/g, '[.]')
}

/** Short, stable case reference shown in mono (first 8 characters of the id). */
export function caseRef(id: string): string {
  return id.slice(0, 8).toUpperCase()
}

const DATE = new Intl.DateTimeFormat('en-IN', { day: 'numeric', month: 'short', year: 'numeric' })
const DATE_TIME = new Intl.DateTimeFormat('en-IN', {
  day: 'numeric',
  month: 'short',
  hour: '2-digit',
  minute: '2-digit',
})

export function formatDate(iso: string): string {
  return DATE.format(new Date(iso))
}

export function formatDateTime(iso: string): string {
  return DATE_TIME.format(new Date(iso))
}
