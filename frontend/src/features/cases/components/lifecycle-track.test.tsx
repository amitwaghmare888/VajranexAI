import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { TooltipProvider } from '@/shared/ui/tooltip'

import { LifecycleTrack } from './lifecycle-track'

const REACHED = ['S1_INITIAL_CONTACT', 'S2_SOCIAL_ENGINEERING', 'S7_FINANCIAL_EXPLOITATION']

function steps() {
  return within(screen.getByRole('list', { name: 'Fraud lifecycle' })).getAllByRole('listitem')
}

describe('LifecycleTrack', () => {
  it('fills every reached stage and marks gaps "Not observed", never "Skipped"', () => {
    render(<LifecycleTrack current="S7_FINANCIAL_EXPLOITATION" reached={REACHED} />, {
      wrapper: TooltipProvider,
    })

    const items = steps()
    expect(items[0]).toHaveTextContent('reached')
    expect(items[1]).toHaveTextContent('reached')
    expect(items[6]).toHaveTextContent('current stage')
    for (const gap of [2, 3, 4, 5]) expect(items[gap]).toHaveTextContent('Not observed')
    expect(items[7]).not.toHaveTextContent('Not observed')
    expect(screen.queryByText(/skipped/i)).not.toBeInTheDocument()
  })

  it('lists the contributing hints in each stage tooltip', async () => {
    render(
      <LifecycleTrack
        current="S7_FINANCIAL_EXPLOITATION"
        reached={REACHED}
        stages={[
          {
            id: 'S2_SOCIAL_ENGINEERING',
            confidence: 0.54,
            reached: true,
            reasons: ['Legitimate employers never charge a registration fee.'],
          },
        ]}
      />,
      { wrapper: TooltipProvider },
    )

    const [, socialEngineering] = within(screen.getByRole('list')).getAllByRole('button')
    if (!socialEngineering) throw new Error('S2 step missing')
    await userEvent.hover(socialEngineering)

    const tip = await screen.findByRole('tooltip')
    expect(tip).toHaveTextContent('Social engineering · reached')
    expect(tip).toHaveTextContent('score 0.54')
    expect(tip).toHaveTextContent('Legitimate employers never charge a registration fee.')
  })
})
