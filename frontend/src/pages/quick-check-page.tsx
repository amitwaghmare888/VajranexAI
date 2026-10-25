import { Clock, FolderPlus, RotateCw, ScanSearch } from 'lucide-react'
import { useState } from 'react'
import { useNavigate } from 'react-router'

import { useMe } from '@/features/auth'
import { useCreateInvestigatedCase } from '@/features/cases'
import {
  QuickCheckForm,
  QuickCheckResultSkeleton,
  QuickCheckResultView,
  useQuickCheck,
} from '@/features/quick-check'
import { ApiError } from '@/shared/api/problem'
import { Button } from '@/shared/ui/button'
import { showErrorToast } from '@/shared/ui/error-toast'
import { PageHeader } from '@/shared/ui/page-header'

const HTTP_TOO_MANY_REQUESTS = 429
const CASE_TITLE_WORDS = 8

/** "Quick Check: Congratulations! Aapka selection ho gaya…" from the checked text. */
function caseTitle(text: string): string {
  const words = text.trim().split(/\s+/)
  const head = words.slice(0, CASE_TITLE_WORDS).join(' ')
  return `Quick Check: ${head}${words.length > CASE_TITLE_WORDS ? '…' : ''}`.slice(0, 200)
}

/**
 * Quick Check (mobile-first): paste one message or link, get the investigation pipeline's
 * answer in plain language without creating a case. "Open as a case" turns the same text into
 * a real case and starts an investigation.
 */
export function QuickCheckPage() {
  const [text, setText] = useState('')
  const [checkedText, setCheckedText] = useState('')
  const check = useQuickCheck()
  const openCase = useCreateInvestigatedCase()
  const navigate = useNavigate()
  const { data: account } = useMe()
  const canOpenCase = account?.role !== 'viewer'

  function run(value: string) {
    setCheckedText(value)
    check.mutate(value)
  }

  function openAsCase() {
    const result = check.data
    if (!result) return
    const isUrl = result.input_kind === 'url'
    openCase.mutate(
      {
        title: caseTitle(checkedText),
        description: 'Opened from Quick Check.',
        text: isUrl ? '' : checkedText,
        kind: 'text',
        urls: isUrl ? [checkedText.trim()] : [],
      },
      {
        onSuccess: (caseId) => void navigate(`/cases/${caseId}`),
        onError: (error) => {
          showErrorToast('Could not open the case', error)
        },
      },
    )
  }

  const rateLimit =
    check.error instanceof ApiError && check.error.status === HTTP_TOO_MANY_REQUESTS
      ? check.error.message
      : null

  return (
    <div className="mx-auto max-w-220 space-y-5">
      <PageHeader
        title="Quick Check"
        description="Paste a suspicious message or link to get a risk rating, the likely fraud stage and what to do next. Nothing is saved."
      />
      <QuickCheckForm value={text} onChange={setText} onSubmit={run} pending={check.isPending} />
      {check.isPending ? (
        <QuickCheckResultSkeleton />
      ) : rateLimit ? (
        <section
          role="alert"
          className="flex gap-3 rounded-xl border border-severity-medium/50 bg-card p-4 text-sm"
        >
          <Clock className="mt-0.5 size-4 shrink-0 text-severity-medium" aria-hidden />
          <div>
            <p className="font-medium">Quick Check limit reached</p>
            <p className="mt-1 text-muted-foreground">{rateLimit}</p>
          </div>
        </section>
      ) : check.isError ? (
        <section role="alert" className="rounded-xl border bg-card p-4 text-sm">
          <p className="font-medium">The check could not be completed.</p>
          <p className="mt-1 text-muted-foreground">
            {check.error instanceof ApiError
              ? check.error.message
              : 'The server could not be reached. Check that the API is running.'}
          </p>
          <Button
            className="mt-3"
            variant="outline"
            onClick={() => {
              run(checkedText)
            }}
          >
            <RotateCw aria-hidden />
            Try again
          </Button>
        </section>
      ) : check.data ? (
        <QuickCheckResultView
          result={check.data}
          actions={
            <>
              {canOpenCase && (
                <Button onClick={openAsCase} disabled={openCase.isPending}>
                  <FolderPlus aria-hidden />
                  {openCase.isPending ? 'Opening…' : 'Open as a case'}
                </Button>
              )}
              <Button
                variant="outline"
                onClick={() => {
                  check.reset()
                  setText('')
                }}
              >
                Check another
              </Button>
            </>
          }
        />
      ) : (
        <section className="flex gap-3 rounded-xl border border-dashed p-4 text-sm text-muted-foreground">
          <ScanSearch className="mt-0.5 size-4 shrink-0" aria-hidden />
          <p>
            The answer appears here in seconds: the risk, why, the fraud stage and what to do. Quick
            Check runs the same analysis as an investigation and keeps nothing but an audit entry
            without the text.
          </p>
        </section>
      )}
    </div>
  )
}
