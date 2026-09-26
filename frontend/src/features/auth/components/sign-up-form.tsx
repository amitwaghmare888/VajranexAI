import { zodResolver } from '@hookform/resolvers/zod'
import { LoaderCircle } from 'lucide-react'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { useNavigate, useSearchParams } from 'react-router'

import { Button } from '@/shared/ui/button'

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
import { FormField } from './form-field'

/** Creates a new workspace with the user as its admin, then continues to `?next=` or the dashboard. */
export function SignUpForm() {
  const [searchParams] = useSearchParams()
  const navigate = useNavigate()
  const signUp = useSignUp()
  const [formError, setFormError] = useState<string>()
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
    <form onSubmit={(event) => void onSubmit(event)} className="space-y-4" noValidate>
      <FormField
        label="Full name"
        autoComplete="name"
        autoFocus
        error={errors.name?.message}
        {...register('name')}
      />
      <FormField
        label="Work email"
        type="email"
        autoComplete="email"
        placeholder="you@agency.gov.in"
        error={errors.email?.message}
        {...register('email')}
      />
      <FormField
        label="Workspace name"
        autoComplete="organization"
        placeholder="e.g. Cyber Cell, Navi Mumbai"
        hint="You will be the admin of this workspace."
        error={errors.workspaceName?.message}
        {...register('workspaceName')}
      />
      <FormField
        label="Password"
        type="password"
        autoComplete="new-password"
        hint={`${String(PASSWORD_MIN_LENGTH)} to ${String(PASSWORD_MAX_LENGTH)} characters.`}
        error={errors.password?.message}
        {...register('password')}
      />
      {formError ? <FormAlert message={formError} /> : null}
      <Button type="submit" className="h-10 w-full" disabled={isSubmitting}>
        {isSubmitting ? (
          <>
            <LoaderCircle className="animate-spin" aria-hidden />
            Creating account…
          </>
        ) : (
          'Create account'
        )}
      </Button>
    </form>
  )
}
