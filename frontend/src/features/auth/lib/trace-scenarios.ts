/**
 * Invented investigations for the sign-in Evidence Trace. Every number, name and identifier
 * here is synthetic (no real case data); identifiers are masked or defanged exactly as the app
 * shows them.
 */
import type { ClaimStatus, EntityKind, Severity, StageNumber } from '@/shared/config/fraud'
import { defang } from '@/shared/lib/defang'
import type { Excerpt } from '@/shared/ui/highlighted-excerpt'

/** Rows appear one after another with this gap; the globe lights its trail in step. */
export const TRACE_ROW_STAGGER_MS = 120
/** Each scenario plays for this long before crossfading to the next. */
export const TRACE_SCENARIO_MS = 6000
/** Crossfade between scenarios. */
export const TRACE_FADE_MS = 300
/** The trace starts after the headline has settled on first load. */
export const TRACE_START_DELAY_MS = 600

export interface TraceScenario {
  title: string
  channel: string
  severity: Severity
  excerpt: Excerpt
  entities: { type: EntityKind; value: string; severity?: Severity }[]
  campaign: { name: string; otherCases: number }
  claim: { status: ClaimStatus; statement: string; confidence: number; sources: number }
  stage: StageNumber
  next: { stage: StageNumber; probability: number }
}

function excerpt(text: string, match: string): Excerpt {
  const start = text.indexOf(match)
  return { text, highlight_start: start, highlight_end: start + match.length }
}

export const TRACE_SCENARIOS: readonly TraceScenario[] = [
  {
    title: 'Fake job offer',
    channel: 'WhatsApp',
    severity: 'critical',
    excerpt: excerpt(
      'You are shortlisted for a work from home role. Pay ₹2,499 registration fee to confirm your joining today.',
      'Pay ₹2,499 registration fee',
    ),
    entities: [
      { type: 'upi', value: 'hr.technova@okaxis', severity: 'critical' },
      { type: 'phone', value: '+91 98••• ••210' },
    ],
    campaign: { name: 'TechNova job offer', otherCases: 6 },
    claim: {
      status: 'confirmed',
      statement: 'Fee UPI ID was reported in earlier job scams',
      confidence: 0.91,
      sources: 2,
    },
    stage: 3,
    next: { stage: 7, probability: 0.72 },
  },
  {
    title: 'SBI KYC phishing',
    channel: 'SMS',
    severity: 'critical',
    excerpt: excerpt(
      'Dear customer, your YONO account will be blocked today. Update KYC now at the link below.',
      'account will be blocked today',
    ),
    entities: [
      { type: 'domain', value: defang('sbi-kyc-update.in'), severity: 'critical' },
      { type: 'phone', value: '+91 70••• ••118' },
    ],
    campaign: { name: 'SBI KYC update', otherCases: 11 },
    claim: {
      status: 'confirmed',
      statement: 'Link imitates the SBI login page',
      confidence: 0.93,
      sources: 2,
    },
    stage: 4,
    next: { stage: 6, probability: 0.81 },
  },
  {
    title: 'Crypto investment',
    channel: 'Telegram',
    severity: 'high',
    excerpt: excerpt(
      'Join our VIP signal group. Guaranteed 3x returns in 30 days, start with ₹10,000 on our exchange.',
      'Guaranteed 3x returns in 30 days',
    ),
    entities: [
      { type: 'domain', value: defang('bitvault-pro.com'), severity: 'high' },
      { type: 'upi', value: 'vip.returns@ybl' },
    ],
    campaign: { name: 'BitVault VIP signals', otherCases: 4 },
    claim: {
      status: 'inferred',
      statement: 'Deposit UPI ID matches a known investment scam cluster',
      confidence: 0.74,
      sources: 2,
    },
    stage: 2,
    next: { stage: 7, probability: 0.77 },
  },
]
