import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { LogoMark } from './logo-mark'

describe('LogoMark', () => {
  it('renders an accessible img with the default brand label', () => {
    render(<LogoMark />)
    const svg = screen.getByRole('img', { name: 'VajraNex AI' })
    expect(svg).toHaveAttribute('width', '24')
    expect(svg).toHaveAttribute('height', '24')
    expect(svg).toHaveAttribute('viewBox', '0 0 24 24')
    expect(svg.querySelector('path')).toHaveAttribute('d', 'M3 5L12 20L21 5H16.8L12 13.2L7.2 5H3Z')
  })

  it('supports custom size, label, and className', () => {
    render(<LogoMark size={20} label="Home" className="text-white" />)
    const svg = screen.getByRole('img', { name: 'Home' })
    expect(svg).toHaveAttribute('width', '20')
    expect(svg).toHaveAttribute('height', '20')
    expect(svg).toHaveClass('text-white')
  })

  it('can render as decorative aria-hidden markup', () => {
    const { container } = render(<LogoMark decorative />)
    expect(screen.queryByRole('img')).toBeNull()
    const svg = container.querySelector('svg')
    expect(svg).toHaveAttribute('aria-hidden', 'true')
  })
})
