import { ArrowBigUpDash, Eye, EyeOff } from 'lucide-react'
import {
  useId,
  useState,
  type ComponentProps,
  type FocusEvent,
  type KeyboardEvent,
  type ReactNode,
} from 'react'

import { cn } from '@/shared/lib/utils'
import { Input } from '@/shared/ui/input'
import { Label } from '@/shared/ui/label'

interface FormFieldProps extends ComponentProps<'input'> {
  label: string
  /** Validation message; marks the input invalid and is announced to screen readers. */
  error?: string | undefined
  /** Persistent helper text under the input (replaced by the error while one is shown). */
  hint?: ReactNode
}

/**
 * Labelled 44px input with inline error. Password inputs get a show/hide toggle and a Caps Lock
 * warning while the field has focus.
 */
export function FormField({ label, error, hint, type, className, ...inputProps }: FormFieldProps) {
  const id = useId()
  const [revealed, setRevealed] = useState(false)
  const [capsLock, setCapsLock] = useState(false)
  const isPassword = type === 'password'
  const messageId = `${id}-message`
  const message = error ?? hint

  return (
    <div className="grid gap-2">
      <Label htmlFor={id}>{label}</Label>
      <div className="relative">
        <Input
          id={id}
          type={isPassword && revealed ? 'text' : type}
          aria-invalid={error ? true : undefined}
          aria-describedby={message ? messageId : undefined}
          className={cn(
            'h-11 border-border bg-background px-3 font-mono text-sm placeholder:font-sans dark:border-zinc-800/80',
            isPassword && 'pr-11',
            className,
          )}
          {...inputProps}
          onKeyDown={(event: KeyboardEvent<HTMLInputElement>) => {
            if (isPassword) setCapsLock(event.getModifierState('CapsLock'))
            inputProps.onKeyDown?.(event)
          }}
          onKeyUp={(event: KeyboardEvent<HTMLInputElement>) => {
            if (isPassword) setCapsLock(event.getModifierState('CapsLock'))
            inputProps.onKeyUp?.(event)
          }}
          onBlur={(event: FocusEvent<HTMLInputElement>) => {
            setCapsLock(false)
            inputProps.onBlur?.(event)
          }}
        />
        {isPassword ? (
          <button
            type="button"
            onClick={() => {
              setRevealed((value) => !value)
            }}
            className="absolute inset-y-0 right-0 flex w-11 items-center justify-center rounded-r-lg text-muted-foreground hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
            aria-label={revealed ? 'Hide password' : 'Show password'}
            aria-pressed={revealed}
          >
            {revealed ? (
              <EyeOff className="size-4" aria-hidden />
            ) : (
              <Eye className="size-4" aria-hidden />
            )}
          </button>
        ) : null}
      </div>
      {capsLock ? (
        <p role="status" className="flex items-center gap-1.5 text-xs text-foreground">
          <ArrowBigUpDash className="size-3.5 text-muted-foreground" aria-hidden />
          Caps Lock is on
        </p>
      ) : null}
      {message ? (
        <p
          id={messageId}
          className={cn('text-xs', error ? 'text-destructive' : 'text-muted-foreground')}
        >
          {message}
        </p>
      ) : null}
    </div>
  )
}
