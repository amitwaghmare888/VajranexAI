import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { PageHeader } from './page-header'

describe('PageHeader', () => {
  it('renders title, description, meta and actions with a divider by default', () => {
    render(
      <PageHeader
        title="Cases"
        description="All investigations in this workspace"
        meta={<span>VX-2026-0142</span>}
        actions={<button type="button">New case</button>}
      />,
    )

    expect(screen.getByRole('heading', { level: 1, name: 'Cases' })).toBeInTheDocument()
    expect(screen.getByText('All investigations in this workspace')).toBeInTheDocument()
    expect(screen.getByText('VX-2026-0142')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'New case' })).toBeInTheDocument()
    expect(screen.getByRole('banner')).toHaveClass('border-b')
  })

  it('can drop the divider when tabs follow', () => {
    render(<PageHeader title="Case" divider={false} />)

    expect(screen.getByRole('banner')).not.toHaveClass('border-b')
  })
})
