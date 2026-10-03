import { describe, expect, it, vi } from 'vitest'

import type { ForceNode } from './graph-model'
import {
  CLICK_TOLERANCE_PX,
  FIT_PADDING,
  fitView,
  hitRadius,
  isClick,
  MAX_FIT_ZOOM,
  MIN_HIT_PX,
  nodeAt,
} from './layout'

function graphAt(fittedZoom: number) {
  let zoom = 1
  const zoomToFit = vi.fn(() => {
    zoom = fittedZoom
  })
  const setZoom = vi.fn()
  return {
    zoomToFit,
    setZoom,
    handle: {
      zoomToFit,
      zoom: ((scale?: number) => {
        if (scale === undefined) return zoom
        setZoom(scale)
        zoom = scale
        return undefined
      }) as { (): number; (scale: number, durationMs?: number): unknown },
    },
  }
}

describe('fitView', () => {
  it('fits with room for the toolbar and legend, and never zooms past the cap', () => {
    const small = graphAt(4.7)
    fitView(small.handle)
    expect(small.zoomToFit).toHaveBeenCalledWith(0, FIT_PADDING)
    expect(small.setZoom).toHaveBeenCalledWith(MAX_FIT_ZOOM)

    const large = graphAt(0.4)
    fitView(large.handle)
    expect(large.setZoom).not.toHaveBeenCalled()
  })
})

function at(id: string, x: number, y: number, radius = 5) {
  return { id, x, y, radius } as ForceNode
}

describe('hit testing', () => {
  it('gives every node at least MIN_HIT_PX of screen radius at any zoom', () => {
    const small = at('a', 0, 0, 4)
    expect(hitRadius(small, 1)).toBe(MIN_HIT_PX)
    expect(hitRadius(small, 0.25) * 0.25).toBe(MIN_HIT_PX) // zoomed out: still 12 px on screen
    expect(hitRadius(small, 10)).toBe(4) // zoomed in: the drawn radius is larger than 12 px
  })

  it('picks the nearest node when hit areas overlap, and nothing outside them', () => {
    const nodes = [at('far', 0, 0, 18), at('near', 9, 0, 4)]
    expect(nodeAt(nodes, { x: 8, y: 0 }, 1)?.id).toBe('near')
    expect(nodeAt(nodes, { x: 2, y: 0 }, 1)?.id).toBe('far')
    expect(nodeAt(nodes, { x: 9 + MIN_HIT_PX - 0.5, y: 0 }, 1)?.id).toBe('near')
    expect(nodeAt(nodes, { x: 9 + MIN_HIT_PX + 0.5, y: 0 }, 1)).toBeUndefined()
  })
})

describe('isClick', () => {
  it('counts small pointer movement as a click and larger movement as a drag', () => {
    expect(isClick({ x: 10, y: 10 }, { x: 10, y: 10 })).toBe(true)
    expect(isClick({ x: 10, y: 10 }, { x: 12, y: 12 })).toBe(true)
    expect(isClick({ x: 10, y: 10 }, { x: 10 + CLICK_TOLERANCE_PX, y: 10 })).toBe(false)
  })
})
