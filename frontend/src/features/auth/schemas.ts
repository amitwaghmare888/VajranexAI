import { z } from 'zod'

/** Same rule and message as the backend DTO (backend/app/core/security.py). */
export const PASSWORD_MIN_LENGTH = 10
export const PASSWORD_MAX_LENGTH = 128
export const PASSWORD_POLICY_MESSAGE = `Password must be ${String(PASSWORD_MIN_LENGTH)} to ${String(PASSWORD_MAX_LENGTH)} characters long.`
const EMAIL_MAX_LENGTH = 254
const NAME_MAX_LENGTH = 100

const email = z
  .string()
  .trim()
  .min(1, 'Enter your email address.')
  .max(EMAIL_MAX_LENGTH, 'Email address is too long.')
  .pipe(z.email('Enter a valid email address.'))

export const signInSchema = z.object({
  email,
  password: z
    .string()
    .min(1, 'Enter your password.')
    .max(PASSWORD_MAX_LENGTH, PASSWORD_POLICY_MESSAGE),
})

export const signUpSchema = z.object({
  name: z.string().trim().min(1, 'Enter your name.').max(NAME_MAX_LENGTH, 'Name is too long.'),
  email,
  workspaceName: z
    .string()
    .trim()
    .min(1, 'Enter a workspace name.')
    .max(NAME_MAX_LENGTH, 'Workspace name is too long.'),
  password: z
    .string()
    .min(PASSWORD_MIN_LENGTH, PASSWORD_POLICY_MESSAGE)
    .max(PASSWORD_MAX_LENGTH, PASSWORD_POLICY_MESSAGE),
})

export type SignInValues = z.infer<typeof signInSchema>
export type SignUpValues = z.infer<typeof signUpSchema>

export const changePasswordSchema = z
  .object({
    currentPassword: z
      .string()
      .min(1, 'Enter your current password.')
      .max(PASSWORD_MAX_LENGTH, PASSWORD_POLICY_MESSAGE),
    newPassword: z
      .string()
      .min(PASSWORD_MIN_LENGTH, PASSWORD_POLICY_MESSAGE)
      .max(PASSWORD_MAX_LENGTH, PASSWORD_POLICY_MESSAGE),
    confirmPassword: z.string(),
  })
  .refine((values) => values.confirmPassword === values.newPassword, {
    path: ['confirmPassword'],
    message: 'The passwords do not match.',
  })

export type ChangePasswordValues = z.infer<typeof changePasswordSchema>
