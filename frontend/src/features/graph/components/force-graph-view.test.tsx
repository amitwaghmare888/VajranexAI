import { act, fireEvent, render } from '@testing-library/react'
import { beforeAll, describe, expect, it, vi } from 'vitest'

import { PHYSICS } from '../lib/forces'
import { type ForceNode, toForceData } from '../lib/graph-model'
import type { GraphPalette } from '../lib/palette'
import type { Graph } from '../types'
import ForceGraphView, { type GraphHandle } from './force-graph-view'

// The canvas needs a real browser: the stub records the props force-graph would receive.
// Screen and graph coordinates are the same (zoom 1, no pan).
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
      screen2GraphCoords: vi.fn((x: number, y: number) => ({ x, y })),
    },
  }
})
vi.mock('react-force-graph-2d', async () => {
  const { forwardRef, useImperativeHandle } = await import('react')
  return {
    default: forwardRef(function ForceGraphStub(props: Record<string, unknown>, ref) {
      stub.props = props
      useImperativeHandle(ref, () => stub.handle)
      return <canvas data-testid="canvas" />
    }),
  }
})

beforeAll(() => {
  Element.prototype.setPointerCapture = vi.fn() // not in jsdom
})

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
  // Far apart, so each node's 12 px reach is its own.
  data.nodes.forEach((node, i) => Object.assign(node, { x: 100 + 200 * i, y: 100 }))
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
  const surface = view.getByTestId('canvas').parentElement // the element with the handlers
  if (!phone || !surface) throw new Error('fixture')
  return { props, view, phone, surface }
}

function call(name: string, ...args: unknown[]) {
  act(() => {
    ;(stub.props[name] as (...a: unknown[]) => void)(...args)
  })
}

interface At {
  x: number
  y: number
}
const point = (at: At, extra: object = {}) => ({
  clientX: at.x,
  clientY: at.y,
  button: 0,
  pointerId: 1,
  ...extra,
})
const centre = (node: ForceNode): At => ({ x: node.x ?? 0, y: node.y ?? 0 })

/** Press at `from`, move through `to` and release there (Shift held on release when asked). */
function press(surface: HTMLElement, from: At, to: At = from, shift = false) {
  fireEvent.pointerDown(surface, point(from))
  if (to !== from) fireEvent.pointerMove(surface, point(to))
  fireEvent.pointerUp(surface, point(to, { shiftKey: shift }))
}

describe('ForceGraphView', () => {
  it('runs the documented physics with accessors that survive a selection change', () => {
    const { props, view } = setup()
    expect(stub.props).toMatchObject({
      d3VelocityDecay: PHYSICS.velocityDecay,
      cooldownTime: PHYSICS.stopDelayMs,
      cooldownTicks: Infinity,
      warmupTicks: PHYSICS.warmupTicks,
      enablePointerInteraction: false, // its hit canvas lags up to 800 ms
      enableNodeDrag: false,
    })
    expect(stub.handle.d3Force).toHaveBeenCalledWith('center', null)
    const accessors = ['nodeCanvasObject', 'linkColor', 'linkWidth', 'linkCanvasObject']
    const before = accessors.map((name) => stub.props[name])

    view.rerender(<ForceGraphView {...props} selected="Phone:p1" />)
    expect(accessors.map((name) => stub.props[name])).toEqual(before)
  })

  it('selects a node on click, even when the pointer moved a little', () => {
    const { props, phone, surface } = setup()
    press(surface, centre(phone), { x: (phone.x ?? 0) + 3, y: (phone.y ?? 0) + 1 })
    expect(props.onSelect).toHaveBeenCalledWith('Phone:p1')
  })

  it('reaches small nodes 12 px from their centre and clears the selection elsewhere', () => {
    const { props, phone, surface } = setup()
    press(surface, { x: (phone.x ?? 0) + 11, y: phone.y ?? 0 })
    expect(props.onSelect).toHaveBeenLastCalledWith('Phone:p1')
    press(surface, { x: (phone.x ?? 0) + 60, y: phone.y ?? 0 })
    expect(props.onSelect).toHaveBeenLastCalledWith(null)
  })

  it('shows a pointer over a node and keeps a press on a node from panning', () => {
    const { phone, surface } = setup()
    fireEvent.pointerMove(surface, point(centre(phone)))
    expect(surface.style.cursor).toBe('pointer')
    fireEvent.pointerDown(surface, point(centre(phone)))
    expect((stub.props.enablePanInteraction as () => boolean)()).toBe(false)
    fireEvent.pointerUp(surface, point(centre(phone)))
    expect((stub.props.enablePanInteraction as () => boolean)()).toBe(true)
  })

  it('drags a node, reheats the layout and releases the node on drop', () => {
    const { props, phone, surface } = setup()
    stub.handle.d3ReheatSimulation.mockClear()
    fireEvent.pointerDown(surface, point(centre(phone)))
    fireEvent.pointerMove(surface, point({ x: 450, y: 180 }))
    expect([phone.fx, phone.fy]).toEqual([450, 180])
    expect(stub.handle.d3ReheatSimulation).toHaveBeenCalled()
    fireEvent.pointerUp(surface, point({ x: 450, y: 180 }))
    expect([phone.fx, phone.fy]).toEqual([undefined, undefined])
    expect(props.onSelect).not.toHaveBeenCalled() // a drag is not a click
    expect(props.pins.setPin).not.toHaveBeenCalled()
  })

  it('pins a node dropped with Shift held', () => {
    const { props, phone, surface } = setup()
    press(surface, centre(phone), { x: 330, y: 160 }, true)
    expect(props.pins.setPin).toHaveBeenCalledWith('Phone:p1', true)
    expect([phone.fx, phone.fy]).toEqual([330, 160])
  })

  it('unpins on double-click', () => {
    const { props, phone, surface } = setup()
    press(surface, centre(phone))
    press(surface, centre(phone))
    expect(props.pins.setPin).toHaveBeenCalledWith('Phone:p1', false)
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

  it('restarts the engine when it stops before the layout is at rest (a long frame)', () => {
    const { view } = setup() // a new layout: energy 1
    stub.handle.d3ReheatSimulation.mockClear()
    call('onEngineStop')
    expect(stub.handle.d3ReheatSimulation).toHaveBeenCalled()
    view.unmount()

    setup({ reducedMotion: true }) // the stop is the point: the layout was computed up front
    stub.handle.d3ReheatSimulation.mockClear()
    call('onEngineStop')
    expect(stub.handle.d3ReheatSimulation).not.toHaveBeenCalled()
  })

  it('wakes the layout when the pointer comes over the canvas, but not under reduced motion', () => {
    const { surface, view } = setup()
    stub.handle.d3ReheatSimulation.mockClear()
    fireEvent.pointerEnter(surface)
    expect(stub.handle.d3ReheatSimulation).toHaveBeenCalled()
    view.unmount()

    const still = setup({ reducedMotion: true })
    stub.handle.d3ReheatSimulation.mockClear()
    fireEvent.pointerEnter(still.surface)
    expect(stub.handle.d3ReheatSimulation).not.toHaveBeenCalled()
  })

  it('under reduced motion runs the simulation only while a node is dragged', () => {
    const { phone, surface } = setup({ reducedMotion: true })
    expect(stub.props).toMatchObject({
      cooldownTicks: 0,
      warmupTicks: PHYSICS.reducedMotionWarmupTicks,
      d3VelocityDecay: PHYSICS.reducedMotionVelocityDecay,
    })
    fireEvent.pointerDown(surface, point(centre(phone)))
    act(() => {
      fireEvent.pointerMove(surface, point({ x: 400, y: 100 }))
    })
    expect(stub.props.cooldownTicks).toBe(Infinity)
    act(() => {
      fireEvent.pointerUp(surface, point({ x: 400, y: 100 }))
    })
    expect(stub.props.cooldownTicks).toBe(0)
  })
})
