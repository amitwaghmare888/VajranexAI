import { cleanup, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { describe, expect, it, vi } from 'vitest'

import { TooltipProvider } from '@/shared/ui/tooltip'

import type { ForceData } from '../lib/graph-model'
import type { Graph } from '../types'
import { GraphExplorer } from './graph-explorer'

// The canvas needs a real browser; the stub lists what it would draw.
vi.mock('./force-graph-view', () => ({
  default: ({ data }: { data: ForceData }) => (
    <ul aria-label="Drawn nodes">
      {data.nodes.map((node) => (
        <li key={node.id}>{node.label}</li>
      ))}
    </ul>
  ),
}))

const GRAPH: Graph = {
  nodes: [
    ['Case:c1', 'Case', 'VX-2026-0001', 1],
    ['Evidence:e1', 'Evidence', 'Evidence · text', 3],
    ['Phone:+919876543210', 'Phone', '+91 98••• ••210', 1],
    ['Domain:technova-careers.in', 'Domain', 'technova-careers[.]in', 1],
  ].map(([key = '', type = '', label = '', degree = 0]) => ({
    key: String(key),
    type: String(type),
    label: String(label),
    value: String(key).split(':')[1] ?? '',
    degree: Number(degree),
    risk: null,
    case_count: 1,
    cross_case: false,
    threat_intel: [],
    case_id: null,
    watchlist: null,
  })),
  edges: [
    ['Evidence:e1', 'Case:c1', 'PART_OF'],
    ['Evidence:e1', 'Phone:+919876543210', 'MENTIONS'],
    ['Evidence:e1', 'Domain:technova-careers.in', 'MENTIONS'],
  ].map(([source = '', target = '', type = '']) => ({
    id: `${source}|${type}|${target}`,
    source,
    target,
    type,
    artifact_id: null,
    case_ids: ['c1'],
  })),
  truncated: false,
  total_nodes: 4,
}

function Harness() {
  const [selected, setSelected] = useState<string | null>(null)
  return (
    <>
      <p>Selected: {selected ?? 'none'}</p>
      <GraphExplorer
        graph={GRAPH}
        isPending={false}
        isError={false}
        onRetry={() => undefined}
        selected={selected}
        onSelect={setSelected}
        empty={{ title: 'No graph yet', description: 'Run an investigation.' }}
      />
    </>
  )
}

describe('GraphExplorer', () => {
  it('jumps to a node found with the keyboard', async () => {
    const user = userEvent.setup()
    render(<Harness />, { wrapper: TooltipProvider })

    await user.type(screen.getByRole('combobox', { name: 'Search nodes' }), 'tech')
    expect(screen.getByRole('option', { name: /technova-careers\[\.\]in/ })).toHaveAttribute(
      'aria-selected',
      'true',
    )
    await user.keyboard('{Enter}')

    expect(screen.getByText('Selected: Domain:technova-careers.in')).toBeInTheDocument()
    expect(screen.queryByRole('listbox')).not.toBeInTheDocument()
  })

  it('shows the same nodes and edges as tables in the List view, selectable by keyboard', async () => {
    const user = userEvent.setup()
    render(<Harness />, { wrapper: TooltipProvider })

    await user.click(screen.getByRole('radio', { name: 'List' }))
    const nodes = screen.getByRole('table', { name: 'Nodes · 4' })
    expect(within(nodes).getAllByRole('row')).toHaveLength(5)
    expect(screen.getByRole('table', { name: 'Edges · 3' })).toBeInTheDocument()

    within(nodes).getByRole('button', { name: '+91 98••• ••210' }).focus()
    await user.keyboard('{Enter}')
    expect(screen.getByText('Selected: Phone:+919876543210')).toBeInTheDocument()
  })

  it('hides a node type from the canvas with the type filter', async () => {
    // jsdom has no layout: give the canvas container a size so the canvas mounts.
    vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockReturnValue(800)
    vi.spyOn(HTMLElement.prototype, 'clientHeight', 'get').mockReturnValue(600)
    const user = userEvent.setup()
    render(<Harness />, { wrapper: TooltipProvider })
    expect(await screen.findByText('+91 98••• ••210')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: /Types/ }))
    await user.click(screen.getByRole('menuitemcheckbox', { name: 'Phone' }))
    await user.keyboard('{Escape}') // the menu stays open for more toggles

    const drawn = screen.getByRole('list', { name: 'Drawn nodes' })
    expect(within(drawn).queryByText('+91 98••• ••210')).not.toBeInTheDocument()
    expect(within(drawn).getByText('technova-careers[.]in')).toBeInTheDocument()
  })

  it('has loading, empty and error states', async () => {
    const onRetry = vi.fn()
    const base = {
      selected: null,
      onSelect: () => undefined,
      onRetry,
      empty: { title: 'No graph yet', description: 'Run an investigation.' },
    }
    const { rerender } = render(
      <GraphExplorer {...base} graph={undefined} isPending isError={false} />,
      {
        wrapper: TooltipProvider,
      },
    )
    expect(screen.getByLabelText('Loading graph')).toBeInTheDocument()

    rerender(
      <GraphExplorer
        {...base}
        graph={{ ...GRAPH, nodes: [], edges: [] }}
        isPending={false}
        isError={false}
      />,
    )
    expect(screen.getByText('No graph yet')).toBeInTheDocument()

    // A fresh explorer: one that already shows a graph keeps it when a refetch fails.
    cleanup()
    render(<GraphExplorer {...base} graph={undefined} isPending={false} isError />, {
      wrapper: TooltipProvider,
    })
    await userEvent.setup().click(screen.getByRole('button', { name: 'Retry' }))
    expect(onRetry).toHaveBeenCalled()
  })
})
