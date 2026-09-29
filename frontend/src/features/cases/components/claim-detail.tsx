import { Check, X } from 'lucide-react'
import { toast } from 'sonner'

import { Button } from '@/shared/ui/button'
import { showErrorToast } from '@/shared/ui/error-toast'
import { MonoText } from '@/shared/ui/mono-text'
import { SeverityDot } from '@/shared/ui/severity-dot'
import { StatusChip } from '@/shared/ui/status-chip'
import { HighlightedExcerpt } from '@/shared/ui/highlighted-excerpt'

import { useClaimFeedback } from '../api'
import { formatDateTime, toClaimStatus, toSeverity } from '../lib/display'
import type { CaseClaim, ChainLink } from '../types'

/** One claim: its corroboration chain (DESIGN.md 9.8) and investigator feedback. */
export function ClaimDetail({
  caseId,
  claim,
  canGiveFeedback,
}: {
  caseId: string
  claim: CaseClaim
  canGiveFeedback: boolean
}) {
  const feedback = useClaimFeedback(caseId)
  function give(verdict: 'confirmed' | 'rejected') {
    feedback.mutate(
      { claimId: claim.id, verdict },
      {
        onSuccess: () => {
          toast.success(verdict === 'confirmed' ? 'Claim confirmed' : 'Claim rejected')
        },
        onError: (error) => {
          showErrorToast('Could not save the feedback', error)
        },
      },
    )
  }
  return (
    <section className="rounded-xl border bg-card p-5" aria-label="Claim detail">
      <div className="flex items-start justify-between gap-4">
        <div className="flex flex-wrap items-center gap-2">
          <StatusChip status={toClaimStatus(claim.status)} />
          <SeverityDot severity={toSeverity(claim.severity)} />
        </div>
        <div className="text-right">
          <p className="text-xs text-muted-foreground">Confidence</p>
          <p
            className="font-mono text-2xl tabular-nums"
            title="Noisy-OR over independent source families, capped at 0.97"
          >
            {claim.confidence.toFixed(2)}
          </p>
        </div>
      </div>
      <h3 className="mt-3 text-lg font-semibold break-words">{claim.statement}</h3>
      {claim.mitre_ids.length > 0 && (
        <p className="mt-2 flex flex-wrap gap-1.5">
          {claim.mitre_ids.map((id) => (
            <MonoText key={id} className="rounded-md border px-1.5 py-px text-xs">
              {id}
            </MonoText>
          ))}
        </p>
      )}
      <h4 className="mt-5 border-t pt-4 text-sm text-muted-foreground">
        Independent sources · {claim.families}
      </h4>
      <ol className="mt-3 space-y-3" aria-label="Corroboration chain">
        {claim.chain.map((link) => (
          <ChainStep key={link.artifact_id} link={link} />
        ))}
      </ol>
      <div className="mt-5 flex flex-wrap items-center gap-3 border-t pt-4">
        <p className="flex-1 text-xs text-muted-foreground">
          {claim.feedback
            ? `${claim.feedback.verdict === 'confirmed' ? 'Confirmed' : 'Rejected'} by ${claim.feedback.user_name} · ${formatDateTime(claim.feedback.created_at)}`
            : 'Confidence combines independent sources.'}
        </p>
        {canGiveFeedback && (
          <>
            <Button
              variant="ghost"
              disabled={feedback.isPending}
              onClick={() => {
                give('rejected')
              }}
            >
              <X aria-hidden />
              Reject
            </Button>
            <Button
              disabled={feedback.isPending}
              onClick={() => {
                give('confirmed')
              }}
            >
              <Check aria-hidden />
              Confirm
            </Button>
          </>
        )}
      </div>
    </section>
  )
}

function ChainStep({ link }: { link: ChainLink }) {
  return (
    <li className="rounded-lg border p-3">
      <p className="flex flex-wrap items-center gap-2 text-sm">
        <span className="font-medium">{link.source}</span>
        <span className="rounded-md border bg-surface-2 px-1.5 py-px text-xs">{link.verdict}</span>
        <span className="ml-auto text-xs text-muted-foreground">family {link.family}</span>
      </p>
      <p className="mt-1 flex flex-wrap gap-x-2 text-xs text-muted-foreground">
        <time dateTime={link.ran_at}>{formatDateTime(link.ran_at)}</time>
        <MonoText title={link.artifact_id}>artifact {link.artifact_id.slice(0, 8)}</MonoText>
      </p>
      {link.excerpt && (
        <div className="mt-2 rounded-md bg-surface-2 p-2.5">
          <HighlightedExcerpt excerpt={link.excerpt} />
          {link.evidence_sha256 && (
            <p className="mt-1.5 flex flex-wrap gap-x-2 text-xs text-muted-foreground">
              <span className="truncate">{link.evidence_name}</span>
              <MonoText title={link.evidence_sha256}>
                SHA-256 {link.evidence_sha256.slice(0, 8)}…{link.evidence_sha256.slice(-8)}
              </MonoText>
            </p>
          )}
        </div>
      )}
    </li>
  )
}
