import { zodResolver } from '@hookform/resolvers/zod'
import { LoaderCircle } from 'lucide-react'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { useNavigate, useSearchParams } from 'react-router'

import { Button } from '@/shared/ui/button'

import { useSignIn } from '../api'
import { safeRedirectPath } from '../lib/safe-redirect'
import { reportServerError } from '../lib/server-errors'
import { signInSchema, type SignInValues } from '../schemas'
import { FormAlert } from './form-alert'
import { FormField } from './form-field'

/** Email + password sign in. On success returns to `?next=` (validated) or the dashboard. */
export function SignInForm() {
  const [searchParams] = useSearchParams()
  const navigate = useNavigate()
  const signIn = useSignIn()
  const [formError, setFormError] = useState<string>()
  const {
    register,
    handleSubmit,
    setError,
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

  return (
    <form onSubmit={(event) => void onSubmit(event)} className="space-y-5" noValidate>
      <FormField
        label="Email"
        type="email"
        autoComplete="email"
        autoFocus
        placeholder="you@agency.gov.in"
        error={errors.email?.message}
        {...register('email')}
      />
      <FormField
        label="Password"
        type="password"
        autoComplete="current-password"
        error={errors.password?.message}
        {...register('password')}
      />
      {formError ? <FormAlert message={formError} /> : null}
      <Button type="submit" className="h-11 w-full" disabled={isSubmitting}>
        {isSubmitting ? (
          <>
            <LoaderCircle className="animate-spin" aria-hidden />
            Signing in…
          </>
        ) : (
          'Sign in'
        )}
      </Button>
    </form>
  )
}
