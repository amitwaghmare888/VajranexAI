import { RotateCcw, TriangleAlert } from 'lucide-react'
import { isRouteErrorResponse, useRouteError } from 'react-router'

import { Button } from '@/shared/ui/button'

function describe(error: unknown): { message: string; details: string } {
  if (isRouteErrorResponse(error)) {
    return {
      message: `${String(error.status)} ${error.statusText}`,
      details: typeof error.data === 'string' ? error.data : JSON.stringify(error.data),
    }
  }
  if (error instanceof Error) {
    return { message: 'This page failed to load.', details: error.stack ?? error.message }
  }
  return { message: 'This page failed to load.', details: String(error) }
}

/** Per-route error boundary: human message, collapsible technical details and a retry. */
export function RouteErrorBoundary() {
  const { message, details } = describe(useRouteError())

  return (
    <div role="alert" className="mx-auto flex max-w-lg flex-col items-center py-16 text-center">
      <div className="mb-4 flex size-10 items-center justify-center rounded-lg border bg-muted">
        <TriangleAlert className="size-5 text-destructive" aria-hidden />
      </div>
      <h2 className="text-base font-medium">Something went wrong</h2>
      <p className="mt-1.5 text-sm text-muted-foreground">{message}</p>
      <Button
        className="mt-6"
        onClick={() => {
          window.location.reload()
        }}
      >
        <RotateCcw aria-hidden />
        Retry
      </Button>
      <details className="mt-6 w-full text-left text-xs text-muted-foreground">
        <summary className="cursor-pointer text-center">Details</summary>
        <pre className="mt-2 max-h-60 overflow-auto rounded-md bg-muted p-3 font-mono whitespace-pre-wrap">
          {details}
        </pre>
      </details>
    </div>
  )
}
