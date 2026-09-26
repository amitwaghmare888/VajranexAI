import { ApiError } from '@/shared/api/problem'
import { showErrorToast } from '@/shared/ui/error-toast'

const HTTP_UNAUTHORIZED = 401
const HTTP_FORBIDDEN = 403
const HTTP_UNPROCESSABLE = 422
const HTTP_TOO_MANY_REQUESTS = 429
const EXPECTED_STATUSES = new Set([
  HTTP_UNAUTHORIZED,
  HTTP_FORBIDDEN,
  HTTP_UNPROCESSABLE,
  HTTP_TOO_MANY_REQUESTS,
])

interface ServerErrorTargets<Field extends string> {
  /** Backend body field name -> form field name, e.g. `workspace_name` -> `workspaceName`. */
  fields: Partial<Record<string, Field>>
  setFieldError: (field: Field, message: string) => void
  setFormError: (message: string) => void
  toastTitle: string
}

/**
 * Show an auth API failure where the user will look for it: field-level validation errors
 * next to their inputs, expected refusals (wrong credentials, rate limit) in the form alert,
 * and anything unexpected (API down, 5xx) as a toast with details.
 */
export function reportServerError<Field extends string>(
  error: unknown,
  targets: ServerErrorTargets<Field>,
): void {
  if (!(error instanceof ApiError) || !EXPECTED_STATUSES.has(error.status)) {
    showErrorToast(targets.toastTitle, error)
    return
  }
  let placed = false
  for (const item of error.problem?.errors ?? []) {
    const field = targets.fields[String(item.loc.at(-1))]
    if (field) {
      targets.setFieldError(field, item.msg)
      placed = true
    }
  }
  if (!placed) targets.setFormError(error.message)
}
