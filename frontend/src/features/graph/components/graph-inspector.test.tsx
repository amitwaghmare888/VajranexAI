import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'
import { describe, expect, it, vi } from 'vitest'

import { TooltipProvider } from '@/shared/ui/tooltip'

import type { Graph } from '../types'
import { GraphInspector } from './graph-inspector'

const GRAPH: Graph = {
  nodes: [
    {
      key: 'Case:c1',
      type: 'Case',
      label: 'VX-2026-0001',
      value: 'c1',
      degree: 0,
      risk: null,
      case_count: 1,
      cross_case: false,
      threat_intel: [],
      case_id: 'c1',
      watchlist: null,
    },
  ],
  edges: [],
  truncated: false,
  total_nodes: 1,
}

function renderInspector(pinned: ReadonlySet<string>, setPin: (key: string, on: boolean) => void) {
  return render(
    <MemoryRouter>
      <TooltipProvider>
        <GraphInspector
          graph={GRAPH}
          selected="Case:c1"
          onSelect={() => undefined}
          pins={{ pinned, setPin }}
        />
      </TooltipProvider>
    </MemoryRouter>,
  )
}

describe('GraphInspector pin action', () => {
  it('pins the selected node, and unpins it once pinned', async () => {
    const user = userEvent.setup()
    const setPin = vi.fn()
    const { unmount } = renderInspector(new Set(), setPin)
    await user.click(screen.getByRole('button', { name: 'Pin' }))
    expect(setPin).toHaveBeenCalledWith('Case:c1', true)
    unmount()

    renderInspector(new Set(['Case:c1']), setPin)
    await user.click(screen.getByRole('button', { name: 'Unpin' }))
    expect(setPin).toHaveBeenCalledWith('Case:c1', false)
  })
})
