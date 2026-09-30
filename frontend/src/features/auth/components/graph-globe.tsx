import { useEffect, useRef, type RefObject } from 'react'

import { cn } from '@/shared/lib/utils'
import { useTheme } from '@/shared/lib/theme'

import { createGlobeController, readPalette, type GlobeController } from '../lib/globe-controller'

interface GraphGlobeProps {
  /** Story copy the globe keeps clear of (soft gradient mask). */
  clearOf?: RefObject<HTMLElement | null>
  /** Increments each time the Evidence Trace starts a scenario; lights a trail in step. */
  trail?: number
  className?: string
}

/**
 * Interactive network sphere for the sign-in story panel (2D canvas, no WebGL): drag to spin,
 * tilts toward the pointer, lights nodes near it and plays the evidence trail. The pointer is
 * tracked over the canvas's parent panel; the canvas itself never takes focus.
 */
export function GraphGlobe({ clearOf, trail = 0, className }: GraphGlobeProps) {
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const controller = useRef<GlobeController | null>(null)
  const { theme } = useTheme()

  useEffect(() => {
    const canvas = canvasRef.current
    const ctx = canvas?.getContext('2d')
    const surface = canvas?.parentElement
    if (!canvas || !ctx || !surface) return undefined
    const globe = createGlobeController(canvas, ctx, {
      surface,
      clearOf: clearOf?.current ?? null,
      reducedMotion: window.matchMedia('(prefers-reduced-motion: reduce)').matches,
    })
    controller.current = globe
    return () => {
      globe.destroy()
      controller.current = null
    }
  }, [clearOf])

  // Read the tokens a frame later: the theme class on <html> is applied after this effect runs.
  useEffect(() => {
    const frame = requestAnimationFrame(() => {
      const canvas = canvasRef.current
      if (canvas) controller.current?.setPalette(readPalette(canvas, theme === 'light'))
    })
    return () => {
      cancelAnimationFrame(frame)
    }
  }, [theme])

  useEffect(() => {
    if (trail > 0) controller.current?.startTrail()
  }, [trail])

  return (
    <canvas
      ref={canvasRef}
      aria-hidden
      className={cn('cursor-grab touch-pan-y select-none', className)}
    />
  )
}
