import { describe, expect, it, vi } from 'vitest'

import { FIT_PADDING, fitView, MAX_FIT_ZOOM } from './layout'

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
