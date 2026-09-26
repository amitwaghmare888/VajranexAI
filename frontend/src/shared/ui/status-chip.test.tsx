import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { StatusChip } from './status-chip'

describe('StatusChip', () => {
  it.each([
    ['confirmed', 'Confirmed', 'bg-claim-confirmed-bg'],
    ['inferred', 'Inferred', 'border-claim-inferred/60'],
    ['context', 'Context', 'bg-surface-3'],
  ] as const)('%s renders "%s" in sentence case', (status, label, style) => {
    render(<StatusChip status={status} />)

    const chip = screen.getByText(label)
    expect(chip).toHaveClass(style)
    expect(chip).not.toHaveClass('uppercase')
  })
})
