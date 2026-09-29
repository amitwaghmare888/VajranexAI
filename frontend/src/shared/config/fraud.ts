/**
 * Display vocabulary for the fraud domain, mirroring the backend contracts in
 * backend/app/core/schemas.py (StageId, Severity, ClaimStatus, EntityType).
 * Labels are sentence case; colours live in styles/tokens.css and are for data only.
 */

export type Severity = 'critical' | 'high' | 'medium' | 'low'

export const SEVERITY_LABEL: Record<Severity, string> = {
  critical: 'Critical',
  high: 'High',
  medium: 'Medium',
  low: 'Low',
}

export type ClaimStatus = 'confirmed' | 'inferred' | 'context'

export const CLAIM_STATUS_LABEL: Record<ClaimStatus, string> = {
  confirmed: 'Confirmed',
  inferred: 'Inferred',
  context: 'Context',
}

export type StageNumber = 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8

export interface StageInfo {
  number: StageNumber
  /** Backend StageId, e.g. `S6_ACCOUNT_TAKEOVER`. */
  id: string
  label: string
  /** Compact label for the lifecycle track and dense tables. */
  shortLabel: string
}

export const STAGES: readonly StageInfo[] = [
  { number: 1, id: 'S1_INITIAL_CONTACT', label: 'Initial contact', shortLabel: 'Contact' },
  {
    number: 2,
    id: 'S2_SOCIAL_ENGINEERING',
    label: 'Social engineering',
    shortLabel: 'Social eng.',
  },
  { number: 3, id: 'S3_PHISHING_DELIVERY', label: 'Phishing delivery', shortLabel: 'Phishing' },
  {
    number: 4,
    id: 'S4_CREDENTIAL_HARVEST',
    label: 'Credential harvest',
    shortLabel: 'Credentials',
  },
  { number: 5, id: 'S5_IMPERSONATION', label: 'Impersonation', shortLabel: 'Impersonation' },
  { number: 6, id: 'S6_ACCOUNT_TAKEOVER', label: 'Account takeover', shortLabel: 'Takeover' },
  {
    number: 7,
    id: 'S7_FINANCIAL_EXPLOITATION',
    label: 'Financial exploitation',
    shortLabel: 'Payment',
  },
  { number: 8, id: 'S8_MONEY_MOVEMENT', label: 'Money movement', shortLabel: 'Laundering' },
]

/**
 * Look up a stage by number (6), code (`S6`) or backend id (`S6_ACCOUNT_TAKEOVER`).
 * @returns The stage, or undefined for anything outside S1 to S8.
 */
export function stageInfo(stage: StageNumber | string): StageInfo | undefined {
  const match = /^S?([1-8])(?:_|$)/i.exec(String(stage))
  const number = match ? Number(match[1]) : Number.NaN
  return STAGES.find((item) => item.number === number)
}

export type EntityKind =
  | 'person'
  | 'phone'
  | 'email'
  | 'url'
  | 'domain'
  | 'ip'
  | 'upi'
  | 'account'
  | 'organization'
  | 'message'
  | 'document'
  | 'transaction'
  | 'device'

export const ENTITY_LABEL: Record<EntityKind, string> = {
  person: 'Person',
  phone: 'Phone',
  email: 'Email',
  url: 'URL',
  domain: 'Domain',
  ip: 'IP',
  upi: 'UPI',
  account: 'Account',
  organization: 'Organization',
  message: 'Message',
  document: 'Document',
  transaction: 'Transaction',
  device: 'Device',
}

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
