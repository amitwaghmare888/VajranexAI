import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { MonoText } from './mono-text'

const SCRIPT_LIKE = '<img src=x onerror=alert(1)>'
const HASH = 'a8f3c1d2e4b5f6a7b8c9d0e1f2a3b4c5d6e7f8a9b0c1d2e3f4a5b6c7d8e9f0012b'

describe('MonoText', () => {
  it('renders evidence as monospace text, never as HTML', () => {
    render(<MonoText>{SCRIPT_LIKE}</MonoText>)

    const node = screen.getByText(SCRIPT_LIKE)
    expect(node).toHaveClass('font-mono', 'tabular-nums')
    expect(node.querySelector('img')).toBeNull()
  })

  it('keeps the full value in the title when truncated', () => {
    render(<MonoText truncate>{HASH}</MonoText>)

    expect(screen.getByTitle(HASH)).toHaveClass('truncate')
  })
})
