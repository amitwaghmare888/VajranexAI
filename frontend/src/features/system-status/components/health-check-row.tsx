import { cn } from '@/shared/lib/utils'

import type { CheckStatus, ComponentCheck } from '../types'

/** Human names for backend readiness checks; unknown checks fall back to their id. */
const CHECK_LABEL: Record<string, string> = {
  database: 'Provenance database',
  llm_gateway: 'LLM gateway (OmniRoute)',
  decision_model: 'Decision model',
  ocr: 'Local OCR (Tesseract)',
}

const STATUS_LABEL: Record<CheckStatus, string> = {
  ok: 'Operational',
  fail: 'Failing',
  disabled: 'Off',
  unavailable: 'Unavailable',
}

const STATUS_DOT: Record<CheckStatus, string> = {
  ok: 'bg-status-online',
  fail: 'bg-status-offline',
  disabled: 'bg-muted-foreground/50',
  unavailable: 'bg-status-degraded',
}

/** One readiness check: name, status text with a colour dot, and the backend's detail. */
export function HealthCheckRow({ name, check }: { name: string; check: ComponentCheck }) {
  return (
    <li className="flex items-start justify-between gap-4 px-5 py-3 text-sm">
      <div className="min-w-0">
        <p className="flex items-center gap-2">
          {CHECK_LABEL[name] ?? name}
          {check.optional && (
            <span className="rounded-md border px-1.5 text-[11px] text-muted-foreground">
              Optional
            </span>
          )}
        </p>
        {check.detail && (
          <p className="mt-0.5 truncate text-xs text-muted-foreground" title={check.detail}>
            {check.detail}
          </p>
        )}
      </div>
      <span className="flex shrink-0 items-center gap-2 pt-0.5">
        <span aria-hidden className={cn('size-2 rounded-full', STATUS_DOT[check.status])} />
        <span className="text-xs text-muted-foreground">{STATUS_LABEL[check.status]}</span>
      </span>
    </li>
  )
}
