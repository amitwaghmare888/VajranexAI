import { LoaderCircle, ScanSearch } from 'lucide-react'
import { useId, type SyntheticEvent } from 'react'

import { cn } from '@/shared/lib/utils'
import { Button } from '@/shared/ui/button'
import { Textarea } from '@/shared/ui/textarea'

import { QUICK_CHECK_MAX_CHARS } from '../api'
import { EXAMPLES } from '../examples'

interface QuickCheckFormProps {
  value: string
  onChange: (value: string) => void
  onSubmit: (text: string) => void
  pending: boolean
}

/** The message or link to check, a character counter, the Check button and examples to try. */
export function QuickCheckForm({ value, onChange, onSubmit, pending }: QuickCheckFormProps) {
  const id = useId()
  const tooLong = value.length > QUICK_CHECK_MAX_CHARS
  const blank = value.trim() === ''

  function submit(event: SyntheticEvent) {
    event.preventDefault()
    if (!blank && !tooLong && !pending) onSubmit(value)
  }

  return (
    <form onSubmit={submit} className="space-y-3 rounded-xl border bg-card p-4 sm:p-5">
      <label htmlFor={id} className="text-sm font-medium">
        Message or link
      </label>
      <Textarea
        id={id}
        value={value}
        onChange={(event) => {
          onChange(event.target.value)
        }}
        onKeyDown={(event) => {
          if (event.key === 'Enter' && (event.ctrlKey || event.metaKey)) submit(event)
        }}
        rows={5}
        placeholder="Paste a WhatsApp or SMS message, or one link. English, Hinglish or Hindi."
        aria-invalid={tooLong || undefined}
        aria-describedby={`${id}-count`}
        className="max-h-80 min-h-32 text-base"
      />
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p
          id={`${id}-count`}
          className={cn(
            'font-mono text-xs tabular-nums',
            tooLong ? 'text-destructive' : 'text-muted-foreground',
          )}
        >
          {value.length.toLocaleString('en-IN')} / {QUICK_CHECK_MAX_CHARS.toLocaleString('en-IN')}
          {tooLong && ' · too long for a Quick Check; open a case instead'}
        </p>
        <Button type="submit" disabled={blank || tooLong || pending} className="w-full sm:w-auto">
          {pending ? (
            <LoaderCircle className="animate-spin" aria-hidden />
          ) : (
            <ScanSearch aria-hidden />
          )}
          {pending ? 'Checking…' : 'Check'}
        </Button>
      </div>
      <div className="flex flex-wrap items-center gap-2 border-t pt-3">
        <span className="text-xs text-muted-foreground">Try an example:</span>
        {EXAMPLES.map((example) => (
          <button
            key={example.label}
            type="button"
            disabled={pending}
            onClick={() => {
              onChange(example.text)
            }}
            className="h-7 rounded-md border bg-surface-2 px-2.5 text-xs transition-colors hover:bg-surface-3 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none disabled:opacity-50"
          >
            {example.label}
          </button>
        ))}
      </div>
    </form>
  )
}
