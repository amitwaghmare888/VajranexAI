import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { FormField } from './form-field'

describe('FormField', () => {
  it('warns while Caps Lock is on in a focused password field', async () => {
    render(<FormField label="Password" type="password" />)
    const user = userEvent.setup()

    await user.click(screen.getByLabelText('Password'))
    await user.keyboard('a')
    expect(screen.queryByText('Caps Lock is on')).not.toBeInTheDocument()

    await user.keyboard('{CapsLock}A')
    expect(screen.getByRole('status')).toHaveTextContent('Caps Lock is on')

    await user.tab()
    expect(screen.queryByText('Caps Lock is on')).not.toBeInTheDocument()
  })

  it('never warns on a plain text field', async () => {
    render(<FormField label="Email" type="email" />)
    const user = userEvent.setup()

    await user.click(screen.getByLabelText('Email'))
    await user.keyboard('{CapsLock}A')
    expect(screen.queryByText('Caps Lock is on')).not.toBeInTheDocument()
  })
})
