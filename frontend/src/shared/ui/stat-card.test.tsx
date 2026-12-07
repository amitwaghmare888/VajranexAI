import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { StatCard } from './stat-card'

describe('StatCard', () => {
  it('shows label, value, a coloured delta and the sparkline slot', () => {
    render(
      <StatCard
        label="High Risk Cases"
        value={9}
        dotClassName="bg-amber-400"
        delta={{ text: '+3 vs prev period', className: 'text-severity-high' }}
        sparkline={<svg data-testid="spark" />}
      />,
    )

    const card = screen.getByRole('region', { name: 'High Risk Cases' })
    expect(card).toHaveTextContent('9')
    expect(screen.getByText('+3 vs prev period')).toHaveClass('text-severity-high')
    expect(screen.getByTestId('spark')).toBeInTheDocument()
  })

  it('shows a hint when there is no delta, and skeletons while loading', () => {
    const { rerender } = render(<StatCard label="Open Cases" value="None" hint="No cases yet" />)
    expect(screen.getByText('No cases yet')).toBeInTheDocument()

    rerender(<StatCard label="Open Cases" value="None" loading />)
    expect(screen.getByRole('region', { name: 'Open Cases' })).toHaveAttribute('aria-busy', 'true')
    expect(screen.queryByText('None')).not.toBeInTheDocument()
  })
})
