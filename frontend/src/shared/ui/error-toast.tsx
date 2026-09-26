import { toast } from 'sonner'

import { ApiError } from '@/shared/api/problem'

/**
 * Error toast: a human message, plus a collapsed "Details" section with the HTTP status,
 * error code and request id to quote when reporting the problem.
 */
export function showErrorToast(title: string, error: unknown) {
  const message =
    error instanceof ApiError
      ? error.message
      : 'The server could not be reached. Check that the API is running.'
  const details =
    error instanceof ApiError
      ? [
          `Status ${String(error.status)}`,
          error.problem?.code,
          error.problem?.request_id && `Request ${error.problem.request_id}`,
        ]
      : [error instanceof Error ? error.message : String(error)]

  toast.error(title, {
    description: (
      <div className="space-y-1">
        <p>{message}</p>
        <details className="text-xs text-muted-foreground">
          <summary className="cursor-pointer select-none">Details</summary>
          <p className="mt-1 font-mono break-all">{details.filter(Boolean).join(' · ')}</p>
        </details>
      </div>
    ),
  })
}
