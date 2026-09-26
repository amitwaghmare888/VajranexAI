import { describe, expect, it } from 'vitest'

import { PASSWORD_POLICY_MESSAGE, signUpSchema } from './schemas'

const valid = {
  name: 'Asha Rao',
  email: ' Asha@example.com ',
  workspaceName: 'Cyber Cell',
  password: 'correct horse battery',
}

describe('signUpSchema', () => {
  it('accepts valid input and trims the email', () => {
    expect(signUpSchema.parse(valid).email).toBe('Asha@example.com')
  })

  it.each(['short', 'x'.repeat(129)])(
    'rejects password %# with the backend message',
    (password) => {
      const result = signUpSchema.safeParse({ ...valid, password })

      expect(result.success).toBe(false)
      expect(result.error?.issues[0]?.message).toBe(PASSWORD_POLICY_MESSAGE)
      expect(PASSWORD_POLICY_MESSAGE).toBe('Password must be 10 to 128 characters long.')
    },
  )
})
