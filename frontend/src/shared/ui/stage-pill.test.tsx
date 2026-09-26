import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { StagePill } from './stage-pill'

describe('StagePill', () => {
  it('shows the stage code in monospace and the full label', () => {
    render(<StagePill stage="S6_ACCOUNT_TAKEOVER" />)

    expect(screen.getByText('S6')).toHaveClass('font-mono')
    expect(screen.getByText('Account takeover')).toBeInTheDocument()
  })

  it('supports the short label, a probability and the current highlight', () => {
    const { container } = render(
      <StagePill stage={7} variant="short" probability={0.6234} current />,
    )

    expect(screen.getByText('Payment')).toBeInTheDocument()
    expect(screen.getByText('0.62')).toBeInTheDocument()
    expect(container.firstChild).toHaveClass('bg-primary-subtle')
  })

  it('does not invent a label for unknown stages', () => {
    render(<StagePill stage="S9" />)

    expect(screen.getByText('Unknown stage')).toBeInTheDocument()
  })
})
