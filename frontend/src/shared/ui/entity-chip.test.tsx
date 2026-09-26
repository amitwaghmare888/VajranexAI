import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { EntityChip } from './entity-chip'

describe('EntityChip', () => {
  it('shows the entity type as text and the value in monospace', () => {
    const { container } = render(<EntityChip type="upi" value="hr.technova@okaxis" />)

    expect(screen.getByText('UPI')).toBeVisible()
    expect(screen.getByText('hr.technova@okaxis')).toHaveClass('font-mono')
    expect(container.querySelector('[aria-hidden]')).toHaveClass('bg-entity-upi')
  })

  it('keeps the type for screen readers when hidden, and maps extra backend types', () => {
    const { container } = render(
      <EntityChip type="transaction" value="TXN 4417" showType={false} />,
    )

    expect(screen.getByText('Transaction')).toHaveClass('sr-only')
    expect(container.querySelector('[aria-hidden]')).toHaveClass('bg-entity-upi')
  })
})
