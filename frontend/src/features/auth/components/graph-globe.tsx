import { useEffect, useRef, type RefObject } from 'react'

import { cn } from '@/shared/lib/utils'

import { easeToward } from '../lib/globe-math'
import { createScene, drawGlobe, type ClearZone } from '../lib/globe-renderer'

const AUTO_SPEED = 0.12 // rad/s: one turn in about 50 s
const MAX_TILT = (20 * Math.PI) / 180
const BASE_YAW = 0.6
const BASE_PITCH = -0.22
const TILT_RATE = 3 // easing per second (inertia)
const SPEED_RATE = 1.5
const FRAME_MS = 1000 / 60
const MAX_DPR = 2
const START_DELAY_MS = 300

interface GraphGlobeProps {
  /** Element the globe keeps clear of lines (the headline block). */
  clearOf?: RefObject<HTMLElement | null>
  className?: string
}

function zoneOf(
  canvas: HTMLCanvasElement,
  element: HTMLElement | null | undefined,
): ClearZone | undefined {
  if (!element) return undefined
  const c = canvas.getBoundingClientRect()
  const e = element.getBoundingClientRect()
  return { x: e.left - c.left, y: e.top - c.top, width: e.width, height: e.height }
}

/**
 * Decorative network sphere for the sign-in brand panel (2D canvas, no WebGL). Starts after
 * the page is idle, pauses when hidden or off-screen, draws one static frame for reduced
 * motion, and only auto-rotates on touch devices.
 */
export function GraphGlobe({ clearOf, className }: GraphGlobeProps) {
  const canvasRef = useRef<HTMLCanvasElement>(null)

  useEffect(() => {
    const canvas = canvasRef.current
    const ctx = canvas?.getContext('2d')
    if (!canvas || !ctx) return undefined

    const scene = createScene()
    const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    const touchOnly = window.matchMedia('(hover: none), (pointer: coarse)').matches
    const view = { width: 0, height: 0, dpr: 1, zone: undefined as ClearZone | undefined }
    const motion = { yaw: 0, speed: AUTO_SPEED, tiltX: 0, tiltY: 0, targetX: 0, targetY: 0 }
    const flags = { started: false, visible: !document.hidden, inView: true, pointerInside: false }
    let frameId = 0
    let last = 0

    const draw = () => {
      drawGlobe(ctx, scene, {
        width: view.width,
        height: view.height,
        dpr: view.dpr,
        yaw: BASE_YAW + motion.yaw + motion.tiltX,
        pitch: BASE_PITCH + motion.tiltY,
        clearZone: view.zone,
      })
    }

    const resize = () => {
      const rect = canvas.getBoundingClientRect()
      view.dpr = Math.min(window.devicePixelRatio || 1, MAX_DPR)
      view.width = rect.width
      view.height = rect.height
      canvas.width = Math.round(rect.width * view.dpr)
      canvas.height = Math.round(rect.height * view.dpr)
      view.zone = zoneOf(canvas, clearOf?.current)
      draw()
    }

    const tick = (now: number) => {
      frameId = requestAnimationFrame(tick)
      if (now - last < FRAME_MS - 1) return // cap at 60fps on high-refresh displays
      const dt = last === 0 ? 0 : Math.min((now - last) / 1000, 0.1)
      last = now
      const inside = flags.pointerInside
      motion.speed = easeToward(motion.speed, inside ? 0 : AUTO_SPEED, SPEED_RATE, dt)
      motion.tiltX = easeToward(motion.tiltX, inside ? motion.targetX : 0, TILT_RATE, dt)
      motion.tiltY = easeToward(motion.tiltY, inside ? motion.targetY : 0, TILT_RATE, dt)
      motion.yaw += motion.speed * dt
      draw()
    }

    const sync = () => {
      const shouldRun = flags.started && flags.visible && flags.inView && !reducedMotion
      if (shouldRun && frameId === 0) {
        last = 0
        frameId = requestAnimationFrame(tick)
      } else if (!shouldRun && frameId !== 0) {
        cancelAnimationFrame(frameId)
        frameId = 0
      }
    }

    const onVisibility = () => {
      flags.visible = !document.hidden
      sync()
    }
    const surface = canvas.parentElement
    const onPointerMove = (event: PointerEvent) => {
      if (!surface) return
      const rect = surface.getBoundingClientRect()
      const nx = ((event.clientX - rect.left) / rect.width) * 2 - 1
      const ny = ((event.clientY - rect.top) / rect.height) * 2 - 1
      flags.pointerInside = true
      motion.targetX = Math.max(-1, Math.min(1, nx)) * MAX_TILT
      motion.targetY = Math.max(-1, Math.min(1, ny)) * MAX_TILT
    }
    const onPointerLeave = () => {
      flags.pointerInside = false
    }

    resize()
    const resizeObserver = new ResizeObserver(resize)
    resizeObserver.observe(canvas)
    if (clearOf?.current) resizeObserver.observe(clearOf.current)
    const intersection = new IntersectionObserver(([entry]) => {
      flags.inView = entry?.isIntersecting ?? true
      sync()
    })
    intersection.observe(canvas)
    document.addEventListener('visibilitychange', onVisibility)
    if (!touchOnly && !reducedMotion && surface) {
      surface.addEventListener('pointermove', onPointerMove)
      surface.addEventListener('pointerleave', onPointerLeave)
    }

    // Start once the form is interactive: after the browser is idle, not during first paint.
    const start = () => {
      flags.started = true
      sync()
    }
    const hasIdleCallback = 'requestIdleCallback' in window // missing in Safari
    const idle = hasIdleCallback
      ? window.requestIdleCallback(start, { timeout: 1500 })
      : window.setTimeout(start, START_DELAY_MS)

    return () => {
      if (hasIdleCallback) window.cancelIdleCallback(idle)
      else window.clearTimeout(idle)
      cancelAnimationFrame(frameId)
      resizeObserver.disconnect()
      intersection.disconnect()
      document.removeEventListener('visibilitychange', onVisibility)
      surface?.removeEventListener('pointermove', onPointerMove)
      surface?.removeEventListener('pointerleave', onPointerLeave)
    }
  }, [clearOf])

  return <canvas ref={canvasRef} aria-hidden className={cn('pointer-events-none', className)} />
}
