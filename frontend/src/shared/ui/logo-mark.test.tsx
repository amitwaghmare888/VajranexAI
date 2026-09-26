import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { LogoMark } from './logo-mark'

function referencedIds(svg: Element): string[] {
  return Array.from(svg.querySelectorAll('[fill^="url(#"]')).map(
    (node) => node.getAttribute('fill')?.slice(5, -1) ?? '',
  )
}

describe('LogoMark', () => {
  it('renders the full mark with facet lines at the default size', () => {
    render(<LogoMark />)

    const svg = screen.getByRole('img', { name: 'VAJRANEX AI' })
    expect(svg).toHaveAttribute('width', '32')
    expect(svg).toHaveAttribute('data-variant', 'full')
    expect(svg.querySelectorAll('[data-part="facet"]')).toHaveLength(2)
    expect(svg.querySelector('[data-part="edge"]')).not.toBeNull()
  })

  it('renders the simplified mark without thin lines at 20px and below', () => {
    render(<LogoMark size={20} label="Home" />)

    const svg = screen.getByRole('img', { name: 'Home' })
    expect(svg).toHaveAttribute('data-variant', 'simple')
    expect(svg.querySelectorAll('[data-part="facet"]')).toHaveLength(0)
    expect(svg.querySelector('[data-part="edge"]')).toBeNull()
    expect(svg).toHaveStyle({ width: '20px', height: '20px' })
  })

  it('gives every mark on a page its own gradient ids', () => {
    const { container } = render(
      <>
        <LogoMark />
        <LogoMark size={16} />
      </>,
    )

    const [first, second] = Array.from(container.querySelectorAll('svg'))
    if (!first || !second) throw new Error('expected two marks')
    const ids = [...first.querySelectorAll('[id]'), ...second.querySelectorAll('[id]')].map(
      (node) => node.id,
    )
    expect(new Set(ids).size).toBe(ids.length)
    for (const svg of [first, second]) {
      for (const id of referencedIds(svg)) {
        expect(svg.querySelector(`#${id}`)).not.toBeNull()
      }
    }
  })

  it('is hidden from assistive technology when decorative', () => {
    const { container } = render(<LogoMark decorative />)

    expect(screen.queryByRole('img')).toBeNull()
    expect(container.querySelector('svg')).toHaveAttribute('aria-hidden', 'true')
  })
})
