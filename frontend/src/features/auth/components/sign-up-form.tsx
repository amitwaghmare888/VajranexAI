import { zodResolver } from '@hookform/resolvers/zod'
import { Eye, EyeOff, LoaderCircle, User } from 'lucide-react'
import { useId, useState } from 'react'
import { useForm } from 'react-hook-form'
import { useNavigate, useSearchParams } from 'react-router'

import { useSignUp } from '../api'
import { safeRedirectPath } from '../lib/safe-redirect'
import { reportServerError } from '../lib/server-errors'
import {
  PASSWORD_MAX_LENGTH,
  PASSWORD_MIN_LENGTH,
  signUpSchema,
  type SignUpValues,
} from '../schemas'
import { FormAlert } from './form-alert'

/** Creates a new workspace with the user as its admin, then continues to `?next=` or the dashboard. */
export function SignUpForm() {
  const nameId = useId()
  const emailId = useId()
  const workspaceId = useId()
  const passwordId = useId()
  const [searchParams] = useSearchParams()
  const navigate = useNavigate()
  const signUp = useSignUp()
  const [formError, setFormError] = useState<string>()
  const [revealed, setRevealed] = useState(false)
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<SignUpValues>({
    resolver: zodResolver(signUpSchema),
    defaultValues: { name: '', email: '', workspaceName: '', password: '' },
  })

  const onSubmit = handleSubmit(async (values) => {
    setFormError(undefined)
    try {
      await signUp.mutateAsync(values)
      await navigate(safeRedirectPath(searchParams.get('next')), { replace: true })
    } catch (error) {
      reportServerError(error, {
        fields: {
          name: 'name',
          email: 'email',
          password: 'password',
          workspace_name: 'workspaceName',
        },
        setFieldError: (field, message) => {
          setError(field, { message })
        },
        setFormError,
        toastTitle: 'Could not create your account',
      })
    }
  })

  return (
    <form onSubmit={(event) => void onSubmit(event)} className="space-y-3.5" noValidate>
      <div className="space-y-1">
        <label htmlFor={nameId} className="sr-only">
          Full name
        </label>
        <div className="relative">
          <input
            id={nameId}
            type="text"
            autoComplete="name"
            autoFocus
            placeholder="Full name"
            aria-invalid={errors.name ? true : undefined}
            className="prism-input"
            {...register('name')}
          />
          <span className="pointer-events-none absolute top-1/2 right-4 -translate-y-1/2 text-emerald-100/75">
            <User className="h-[19px] w-[19px]" strokeWidth={1.6} aria-hidden />
          </span>
        </div>
        {errors.name?.message ? (
          <p className="text-xs text-red-400">{errors.name.message}</p>
        ) : null}
      </div>

      <div className="space-y-1">
        <label htmlFor={emailId} className="sr-only">
          Work email
        </label>
        <input
          id={emailId}
          type="email"
          autoComplete="email"
          placeholder="Work email (you@agency.gov.in)"
          aria-invalid={errors.email ? true : undefined}
          className="prism-input"
          {...register('email')}
        />
        {errors.email?.message ? (
          <p className="text-xs text-red-400">{errors.email.message}</p>
        ) : null}
      </div>

      <div className="space-y-1">
        <label htmlFor={workspaceId} className="sr-only">
          Workspace name
        </label>
        <input
          id={workspaceId}
          type="text"
          autoComplete="organization"
          placeholder="Workspace name (e.g. Cyber Cell)"
          aria-invalid={errors.workspaceName ? true : undefined}
          className="prism-input"
          {...register('workspaceName')}
        />
        {errors.workspaceName?.message ? (
          <p className="text-xs text-red-400">{errors.workspaceName.message}</p>
        ) : (
          <p className="text-xs text-emerald-100/55">You will be the admin of this workspace.</p>
        )}
      </div>

      <div className="space-y-1">
        <label htmlFor={passwordId} className="sr-only">
          Password
        </label>
        <div className="relative">
          <input
            id={passwordId}
            type={revealed ? 'text' : 'password'}
            autoComplete="new-password"
            placeholder="Password"
            aria-invalid={errors.password ? true : undefined}
            className="prism-input"
            {...register('password')}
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
        {errors.password?.message ? (
          <p className="text-xs text-red-400">{errors.password.message}</p>
        ) : (
          <p className="text-xs text-emerald-100/55">
            {String(PASSWORD_MIN_LENGTH)} to {String(PASSWORD_MAX_LENGTH)} characters.
          </p>
        )}
      </div>

      {formError ? <FormAlert message={formError} /> : null}

      <button
        type="submit"
        className="prism-btn mt-2 inline-flex cursor-pointer items-center justify-center gap-2 focus-visible:ring-2 focus-visible:ring-emerald-400 focus-visible:outline-none"
        disabled={isSubmitting}
      >
        {isSubmitting ? (
          <>
            <LoaderCircle className="h-4 w-4 animate-spin" aria-hidden />
            Creating account…
          </>
        ) : (
          'Create account'
        )}
      </button>
    </form>
  )
}
