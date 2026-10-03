import { act, fireEvent, render } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'

import { PHYSICS } from '../lib/forces'
import { toForceData } from '../lib/graph-model'
import type { GraphPalette } from '../lib/palette'
import type { Graph } from '../types'
import ForceGraphView, { type GraphHandle } from './force-graph-view'

// The canvas needs a real browser: the stub records the props force-graph would receive.
const stub = vi.hoisted(() => {
  const props: Record<string, unknown> = {}
  return {
    props,
    handle: {
      d3Force: vi.fn(),
      d3ReheatSimulation: vi.fn(),
      zoom: vi.fn(() => 1),
      zoomToFit: vi.fn(),
      pauseAnimation: vi.fn(),
      resumeAnimation: vi.fn(),
      graph2ScreenCoords: vi.fn((x: number, y: number) => ({ x, y })),
    },
  }
})
vi.mock('react-force-graph-2d', async () => {
  const { forwardRef, useImperativeHandle } = await import('react')
  return {
    default: forwardRef(function ForceGraphStub(props: Record<string, unknown>, ref) {
      stub.props = props
      useImperativeHandle(ref, () => stub.handle)
      return null
    }),
  }
})

function call(name: string, ...args: unknown[]) {
  act(() => {
    ;(stub.props[name] as (...a: unknown[]) => void)(...args)
  })
}

const GRAPH: Graph = {
  nodes: ['Evidence:e1', 'Phone:p1', 'Domain:d1'].map((key) => ({
    key,
    type: key.split(':')[0] ?? '',
    label: key,
    value: key,
    degree: 1,
    risk: null,
    case_count: 1,
    cross_case: false,
    threat_intel: [],
    case_id: null,
    watchlist: null,
  })),
  edges: ['Phone:p1', 'Domain:d1'].map((target) => ({
    id: target,
    source: 'Evidence:e1',
    target,
    type: 'MENTIONS',
    artifact_id: null,
    case_ids: ['c1'],
  })),
  truncated: false,
  total_nodes: 3,
}

function setup(overrides: { reducedMotion?: boolean } = {}) {
  const data = toForceData(GRAPH)
  const props = {
    data,
    width: 800,
    height: 600,
    palette: {} as GraphPalette,
    selected: null as string | null,
    onSelect: vi.fn(),
    showLabels: true,
    physics: true,
    reducedMotion: overrides.reducedMotion ?? false,
    watchlisted: new Set<string>(),
    pins: { pinned: new Set<string>() as ReadonlySet<string>, setPin: vi.fn() },
    graphRef: { current: undefined as GraphHandle | undefined },
    container: null,
    onViewChange: vi.fn(),
  }
  const view = render(<ForceGraphView {...props} />)
  const phone = data.nodes.find((n) => n.type === 'Phone')
  if (!phone) throw new Error('fixture')
  return { props, view, phone }
}

describe('ForceGraphView', () => {
  it('runs the documented physics with accessors that survive a selection change', () => {
    const { props, view } = setup()
    expect(stub.props).toMatchObject({
      d3VelocityDecay: PHYSICS.velocityDecay,
      d3AlphaDecay: PHYSICS.alphaDecay,
      cooldownTime: PHYSICS.cooldownMs,
      cooldownTicks: Infinity,
      warmupTicks: 0,
    })
    expect(stub.handle.d3Force).toHaveBeenCalledWith('center', null)
    const accessors = ['nodeCanvasObject', 'linkColor', 'linkWidth', 'linkCanvasObject']
    const before = accessors.map((name) => stub.props[name])

    view.rerender(<ForceGraphView {...props} selected="Phone:p1" />)
    expect(accessors.map((name) => stub.props[name])).toEqual(before)
  })

  it('releases a dropped node into the simulation', () => {
    const { props, phone } = setup()
    phone.fx = 12 // force-graph fixes a node while it is dragged
    phone.fy = 34
    call('onNodeDragEnd', phone, { x: 0, y: 0 })
    expect([phone.fx, phone.fy]).toEqual([undefined, undefined])
    expect(props.pins.setPin).not.toHaveBeenCalled()
  })

  it('pins a node dropped with Shift held', () => {
    const { props, phone } = setup()
    fireEvent.keyDown(window, { key: 'Shift', shiftKey: true })
    call('onNodeDragEnd', phone, { x: 0, y: 0 })
    fireEvent.keyUp(window, { key: 'Shift', shiftKey: false })
    expect(props.pins.setPin).toHaveBeenCalledWith('Phone:p1', true)
    expect([phone.fx, phone.fy]).toEqual([phone.x, phone.y])
  })

  it('keeps pinned nodes fixed and releases them when unpinned', () => {
    const { props, view, phone } = setup()
    view.rerender(
      <ForceGraphView {...props} pins={{ ...props.pins, pinned: new Set([phone.id]) }} />,
    )
    expect([phone.fx, phone.fy]).toEqual([phone.x, phone.y])
    stub.handle.d3ReheatSimulation.mockClear()

    view.rerender(<ForceGraphView {...props} pins={{ ...props.pins, pinned: new Set() }} />)
    expect(phone.fx).toBeUndefined()
    expect(stub.handle.d3ReheatSimulation).toHaveBeenCalled()
  })

  it('selects on click and unpins on double-click', () => {
    const { props, phone } = setup()
    call('onNodeClick', phone)
    expect(props.onSelect).toHaveBeenCalledWith('Phone:p1')
    call('onNodeClick', phone)
    expect(props.pins.setPin).toHaveBeenCalledWith('Phone:p1', false)
  })

  it('under reduced motion runs the simulation only while a node is dragged', () => {
    const { phone } = setup({ reducedMotion: true })
    expect(stub.props).toMatchObject({
      cooldownTicks: 0,
      warmupTicks: PHYSICS.reducedMotionWarmupTicks,
      d3VelocityDecay: PHYSICS.reducedMotionVelocityDecay,
    })
    call('onNodeDrag', phone, { x: 5, y: 0 })
    expect(stub.props.cooldownTicks).toBe(Infinity)
    call('onNodeDragEnd', phone, { x: 5, y: 0 })
    expect(stub.props.cooldownTicks).toBe(0)
  })
})
