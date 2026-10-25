import { zodResolver } from '@hookform/resolvers/zod'
import { LoaderCircle } from 'lucide-react'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { toast } from 'sonner'

import { Button } from '@/shared/ui/button'

import { useChangePassword } from '../api'
import { reportServerError } from '../lib/server-errors'
import {
  changePasswordSchema,
  PASSWORD_POLICY_MESSAGE,
  type ChangePasswordValues,
} from '../schemas'
import { FormAlert } from './form-alert'
import { FormField } from './form-field'

const EMPTY: ChangePasswordValues = { currentPassword: '', newPassword: '', confirmPassword: '' }

/** Change your own password (current one required, sign-up policy). Other sessions end. */
export function ChangePasswordForm() {
  const change = useChangePassword()
  const [formError, setFormError] = useState<string>()
  const {
    register,
    handleSubmit,
    setError,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<ChangePasswordValues>({
    resolver: zodResolver(changePasswordSchema),
    defaultValues: EMPTY,
  })

  const onSubmit = handleSubmit(async (values) => {
    setFormError(undefined)
    try {
      await change.mutateAsync(values)
      reset(EMPTY)
      toast.success('Password changed. Your other sessions were signed out.')
    } catch (error) {
      reportServerError(error, {
        fields: { current_password: 'currentPassword', new_password: 'newPassword' },
        setFieldError: (field, message) => {
          setError(field, { message })
        },
        setFormError,
        toastTitle: 'Could not change the password',
      })
    }
  })

  return (
    <form onSubmit={(event) => void onSubmit(event)} className="max-w-sm space-y-4" noValidate>
      <FormField
        label="Current password"
        type="password"
        autoComplete="current-password"
        error={errors.currentPassword?.message}
        {...register('currentPassword')}
      />
      <FormField
        label="New password"
        type="password"
        autoComplete="new-password"
        hint={PASSWORD_POLICY_MESSAGE}
        error={errors.newPassword?.message}
        {...register('newPassword')}
      />
      <FormField
        label="Confirm new password"
        type="password"
        autoComplete="new-password"
        error={errors.confirmPassword?.message}
        {...register('confirmPassword')}
      />
      {formError ? <FormAlert message={formError} /> : null}
      <Button type="submit" disabled={isSubmitting}>
        {isSubmitting && <LoaderCircle className="animate-spin" aria-hidden />}
        {isSubmitting ? 'Changing…' : 'Change password'}
      </Button>
    </form>
  )
}
