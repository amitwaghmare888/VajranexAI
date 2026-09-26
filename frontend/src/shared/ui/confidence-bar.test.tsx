import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { ConfidenceBar } from './confidence-bar'
import { TooltipProvider } from './tooltip'

describe('ConfidenceBar', () => {
  it('exposes a meter with the value to two decimals', () => {
    render(<ConfidenceBar value={0.9349} label="Claim confidence" />)

    const meter = screen.getByRole('meter', { name: 'Claim confidence' })
    expect(meter).toHaveAttribute('aria-valuetext', '0.93')
    expect(screen.getByText('0.93')).toHaveClass('font-mono')
  })

  it('clamps out-of-range and invalid values', () => {
    const { rerender } = render(<ConfidenceBar value={1.7} label="c" />)
    expect(screen.getByText('1.00')).toBeInTheDocument()

    rerender(<ConfidenceBar value={Number.NaN} label="c" />)
    expect(screen.getByText('0.00')).toBeInTheDocument()
  })

  it('explains where the number comes from on hover', async () => {
    render(
      <TooltipProvider delayDuration={0}>
        <ConfidenceBar
          value={0.62}
          label="S7 probability"
          source="Transition matrix with graph boosts"
        />
      </TooltipProvider>,
    )

    await userEvent.hover(screen.getByRole('button', { name: /S7 probability: 0.62/ }))

    expect(await screen.findByRole('tooltip')).toHaveTextContent(
      'Transition matrix with graph boosts',
    )
  })
})
