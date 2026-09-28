import { cn } from '@/shared/lib/utils'

import { TONE_DOT, type Tone } from '../source-status'

/** A colour dot with its label (colour is never the only signal). */
export function StatusText({ label, tone }: { label: string; tone: Tone }) {
  return (
    <span className="inline-flex items-center gap-1.5 text-xs">
      <span aria-hidden className={cn('size-2 rounded-full', TONE_DOT[tone])} />
      {label}
    </span>
  )
}
