import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { StatCard } from './stat-card'

describe('StatCard', () => {
  it('shows label, value, a coloured delta and the sparkline slot', () => {
    render(
      <StatCard
        label="High-risk cases"
        value={9}
        delta={{ text: '+3 vs prev period', className: 'text-severity-high' }}
        sparkline={<svg data-testid="spark" />}
      />,
    )

    const card = screen.getByRole('region', { name: 'High-risk cases' })
    expect(card).toHaveTextContent('9')
    expect(screen.getByText('+3 vs prev period')).toHaveClass('text-severity-high')
    expect(screen.getByTestId('spark')).toBeInTheDocument()
  })

  it('shows a hint when there is no delta, and skeletons while loading', () => {
    const { rerender } = render(<StatCard label="Open cases" value="—" hint="No cases yet" />)
    expect(screen.getByText('No cases yet')).toBeInTheDocument()

    rerender(<StatCard label="Open cases" value="—" loading />)
    expect(screen.getByRole('region', { name: 'Open cases' })).toHaveAttribute('aria-busy', 'true')
    expect(screen.queryByText('—')).not.toBeInTheDocument()
  })
})
