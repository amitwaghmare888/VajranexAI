import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { SeverityDot } from './severity-dot'

describe('SeverityDot', () => {
  it('pairs the colour with a sentence-case label', () => {
    render(<SeverityDot severity="critical" />)

    const label = screen.getByText('Critical')
    expect(label).toBeVisible()
    expect(label.parentElement).toHaveClass('text-severity-critical')
  })

  it('keeps the label for screen readers when visually hidden', () => {
    render(<SeverityDot severity="medium" showLabel={false} />)

    expect(screen.getByText('Medium')).toHaveClass('sr-only')
  })
})
