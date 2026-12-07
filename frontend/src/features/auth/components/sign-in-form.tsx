import { zodResolver } from '@hookform/resolvers/zod'
import { ArrowBigUpDash, Eye, EyeOff, LoaderCircle, User } from 'lucide-react'
import { type KeyboardEvent, useId, useState } from 'react'
import { useForm } from 'react-hook-form'
import { useNavigate, useSearchParams } from 'react-router'
import { toast } from 'sonner'

import { useSignIn } from '../api'
import { safeRedirectPath } from '../lib/safe-redirect'
import { reportServerError } from '../lib/server-errors'
import { signInSchema, type SignInValues } from '../schemas'
import { FormAlert } from './form-alert'

/** Email + password sign in inside `.prism-glass-card`. Preserves CSRF/session redirect logic. */
export function SignInForm() {
  const emailId = useId()
  const passwordId = useId()
  const [searchParams] = useSearchParams()
  const navigate = useNavigate()
  const signIn = useSignIn()
  const [formError, setFormError] = useState<string>()
  const [revealed, setRevealed] = useState(false)
  const [capsLock, setCapsLock] = useState(false)
  const [rememberMe, setRememberMe] = useState(true)

  const {
    register,
    handleSubmit,
    setError,
    setValue,
    formState: { errors, isSubmitting },
  } = useForm<SignInValues>({
    resolver: zodResolver(signInSchema),
    defaultValues: { email: '', password: '' },
  })

  const onSubmit = handleSubmit(async (values) => {
    setFormError(undefined)
    try {
      await signIn.mutateAsync(values)
      await navigate(safeRedirectPath(searchParams.get('next')), { replace: true })
    } catch (error) {
      reportServerError(error, {
        fields: { email: 'email', password: 'password' },
        setFieldError: (field, message) => {
          setError(field, { message })
        },
        setFormError,
        toastTitle: 'Could not sign in',
      })
    }
  })

  const fillDemo = () => {
    setValue('email', 'admin@vajranex.example', { shouldDirty: true, shouldValidate: false })
    setValue('password', 'VajraNexDemo#2026', { shouldDirty: true, shouldValidate: false })
    toast.success('Demo investigator credentials filled.')
  }

  const passwordRegister = register('password')

  return (
    <form onSubmit={(event) => void onSubmit(event)} className="space-y-4" noValidate>
      <div className="space-y-1.5">
        <label htmlFor={emailId} className="sr-only">
          Email
        </label>
        <div className="relative">
          <input
            id={emailId}
            type="email"
            autoComplete="email"
            autoFocus
            placeholder="Email"
            aria-invalid={errors.email ? true : undefined}
            aria-describedby={errors.email ? `${emailId}-error` : undefined}
            className="prism-input"
            {...register('email')}
          />
          <span className="pointer-events-none absolute top-1/2 right-4 -translate-y-1/2 text-emerald-100/75">
            <User className="h-[19px] w-[19px]" strokeWidth={1.6} aria-hidden />
          </span>
        </div>
        {errors.email?.message ? (
          <p id={`${emailId}-error`} className="text-xs text-red-400">
            {errors.email.message}
          </p>
        ) : null}
      </div>

      <div className="space-y-1.5">
        <label htmlFor={passwordId} className="sr-only">
          Password
        </label>
        <div className="relative">
          <input
            id={passwordId}
            type={revealed ? 'text' : 'password'}
            autoComplete="current-password"
            placeholder="Password"
            aria-invalid={errors.password ? true : undefined}
            aria-describedby={errors.password ? `${passwordId}-error` : undefined}
            className="prism-input"
            {...passwordRegister}
            onKeyDown={(event: KeyboardEvent<HTMLInputElement>) => {
              setCapsLock(event.getModifierState('CapsLock'))
            }}
            onKeyUp={(event: KeyboardEvent<HTMLInputElement>) => {
              setCapsLock(event.getModifierState('CapsLock'))
            }}
            onBlur={(event) => {
              setCapsLock(false)
              void passwordRegister.onBlur(event)
            }}
          />
          <button
            type="button"
            onClick={() => {
              setRevealed((value) => !value)
            }}
            aria-label={revealed ? 'Hide password' : 'Show password'}
            aria-pressed={revealed}
            className="absolute top-1/2 right-4 -translate-y-1/2 cursor-pointer text-emerald-100/75 transition hover:text-white focus-visible:ring-2 focus-visible:ring-emerald-400 focus-visible:outline-none"
          >
            {revealed ? (
              <Eye className="h-[19px] w-[19px]" strokeWidth={1.6} aria-hidden />
            ) : (
              <EyeOff className="h-[19px] w-[19px]" strokeWidth={1.6} aria-hidden />
            )}
          </button>
        </div>
        {capsLock ? (
          <p role="status" className="flex items-center gap-1.5 text-xs text-emerald-100">
            <ArrowBigUpDash className="size-3.5 text-emerald-300" aria-hidden />
            Caps Lock is on
          </p>
        ) : null}
        {errors.password?.message ? (
          <p id={`${passwordId}-error`} className="text-xs text-red-400">
            {errors.password.message}
          </p>
        ) : null}
      </div>

      <div className="flex items-center justify-between pt-1 pb-3">
        <label className="inline-flex cursor-pointer items-center gap-2 text-[13px] text-emerald-50/85 select-none">
          <input
            type="checkbox"
            checked={rememberMe}
            onChange={(event) => {
              setRememberMe(event.target.checked)
            }}
            className="h-3.5 w-3.5 cursor-pointer rounded accent-emerald-400"
          />
          <span>Remember me</span>
        </label>
        <button
          type="button"
          onClick={fillDemo}
          className="cursor-pointer text-[12.5px] text-emerald-200/70 transition hover:text-emerald-200 focus-visible:ring-2 focus-visible:ring-emerald-400 focus-visible:outline-none"
        >
          Demo credentials
        </button>
      </div>

      {formError ? <FormAlert message={formError} /> : null}

      <button
        type="submit"
        className="prism-btn inline-flex cursor-pointer items-center justify-center gap-2 focus-visible:ring-2 focus-visible:ring-emerald-400 focus-visible:outline-none"
        disabled={isSubmitting}
      >
        {isSubmitting ? (
          <>
            <LoaderCircle className="h-4 w-4 animate-spin" aria-hidden />
            Signing in…
          </>
        ) : (
          'Login'
        )}
      </button>
    </form>
  )
}
