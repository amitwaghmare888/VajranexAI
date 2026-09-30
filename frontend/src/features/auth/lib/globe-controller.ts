import {
  decayVelocity,
  frameLerp,
  parallaxTilt,
  proximityFalloff,
  trailLight,
  trailPath,
  type Projected,
} from './globe-math'
import { createScene, drawGlobe, parseHex, type GlobePalette, type Pulse } from './globe-renderer'
import { TRACE_ROW_STAGGER_MS } from './trace-scenarios'

const BASE_YAW = 0.6
const BASE_PITCH = -0.22
/** Idle spin in radians per 60 fps frame: one turn in about 50 s. */
const AUTO_SPEED = 0.12 / 60
const AUTO_EASE = 0.02
const IDLE_MS = 3000
const MAX_TILT = (12 * Math.PI) / 180
const PARALLAX_EASE = 0.06
const FRICTION = 0.95
/** Drag: radians of spin per CSS pixel; a release after holding still has no momentum. */
const DRAG_RATE = 0.006
const STILL_RELEASE_MS = 80
const GLOW_RADIUS = 120
const GLOW_EASE = 0.2
const TRAIL_LENGTH = 5
const TRAIL = { staggerMs: TRACE_ROW_STAGGER_MS, riseMs: 220, holdMs: 2600, fadeMs: 900 }
/** The pulse crosses one trail edge in this time. */
const PULSE_EDGE_MS = 320
const MAX_DPR = 2
const FRAME_MS = 1000 / 60
/** Soft clear zone around the story copy (CSS mask): padding and feather, CSS pixels. */
const CLEAR_PAD = 20
const CLEAR_FEATHER = 56

interface Zone {
  left: number
  top: number
  right: number
  bottom: number
}

export interface GlobeOptions {
  /** Panel the pointer is tracked over (parallax, proximity). */
  surface: HTMLElement
  /** Story copy the globe keeps clear of (gradient mask). */
  clearOf: HTMLElement | null
  reducedMotion: boolean
}

export interface GlobeController {
  setPalette: (palette: GlobePalette) => void
  /** Light a short evidence trail across the visible front of the globe. */
  startTrail: () => void
  destroy: () => void
}

/** Globe colours from the `--globe-*` tokens on `element` (both themes). */
export function readPalette(element: Element, light: boolean): GlobePalette {
  const css = getComputedStyle(element)
  const token = (name: string) => css.getPropertyValue(name)
  return {
    node: parseHex(token('--globe-node'), [99, 102, 241]),
    alt: parseHex(token('--globe-node-alt'), [125, 211, 252]),
    accent: parseHex(token('--globe-accent'), [129, 140, 248]),
    haloStrength: light ? 0.55 : 1,
  }
}

/**
 * Runs the sign-in globe on a 2D canvas: idle spin, drag with momentum, pointer parallax,
 * proximity glow and the evidence trail, in one render loop that pauses when the tab is hidden
 * or the canvas is off-screen. Reduced motion draws on demand: drag rotates, nothing else moves.
 */
export function createGlobeController(
  canvas: HTMLCanvasElement,
  ctx: CanvasRenderingContext2D,
  { surface, clearOf, reducedMotion }: GlobeOptions,
): GlobeController {
  const scene = createScene()
  const lit = new Float32Array(scene.points.length)
  const view = { width: 0, height: 0, dpr: 1, zone: undefined as Zone | undefined }
  const m = { yaw: 0, velocity: AUTO_SPEED, tiltX: 0, tiltY: 0, targetX: 0, targetY: 0 }
  const input = { pointer: null as { x: number; y: number } | null, lastInteraction: -IDLE_MS }
  const drag = { active: false, id: -1, x: 0, time: 0 }
  const flags = { visible: !document.hidden, inView: true }
  let palette = readPalette(canvas, false)
  let projected: Projected[] = []
  let trail: { path: number[]; start: number } | null = null
  let trailCount = 0
  let frameId = 0
  let last = 0

  const draw = (pulse?: Pulse) => {
    projected = drawGlobe(ctx, scene, {
      width: view.width,
      height: view.height,
      dpr: view.dpr,
      yaw: BASE_YAW + m.yaw + m.tiltX,
      pitch: BASE_PITCH + m.tiltY,
      palette,
      lit,
      pulse,
    })
  }
  const requestDraw = () => {
    if (frameId === 0)
      frameId = requestAnimationFrame(() => {
        frameId = 0
        draw()
      })
  }

  const updateLight = (now: number, frames: number): Pulse | undefined => {
    const elapsed = trail ? now - trail.start : 0
    const pointer = input.pointer
    for (let i = 0; i < lit.length; i += 1) {
      const p = projected[i]
      const near =
        pointer && p
          ? proximityFalloff(Math.hypot(p.x - pointer.x, p.y - pointer.y), GLOW_RADIUS)
          : 0
      const step = trail ? trail.path.indexOf(i) : -1
      const target = Math.max(near, step >= 0 ? trailLight(elapsed, step, TRAIL) : 0)
      lit[i] = frameLerp(lit[i] ?? 0, target, GLOW_EASE, frames)
    }
    if (!trail) return undefined
    if (elapsed > TRAIL.holdMs + TRAIL.fadeMs) {
      trail = null
      return undefined
    }
    const at = Math.min(elapsed / PULSE_EDGE_MS, trail.path.length - 1)
    return { path: trail.path, at, strength: trailLight(elapsed, 0, TRAIL) }
  }

  const tick = (now: number) => {
    frameId = requestAnimationFrame(tick)
    if (now - last < FRAME_MS - 1) return // cap at 60 fps on high-refresh displays
    const frames = last === 0 ? 0 : Math.min((now - last) / 1000, 0.1) * 60
    last = now
    if (!drag.active) {
      const idle = now - input.lastInteraction > IDLE_MS
      m.velocity = idle
        ? frameLerp(m.velocity, AUTO_SPEED, AUTO_EASE, frames)
        : decayVelocity(m.velocity, FRICTION, frames)
      m.yaw += m.velocity * frames
    }
    const inside = input.pointer !== null
    m.tiltX = frameLerp(m.tiltX, inside ? m.targetX : 0, PARALLAX_EASE, frames)
    m.tiltY = frameLerp(m.tiltY, inside ? m.targetY : 0, PARALLAX_EASE, frames)
    draw(updateLight(now, frames))
  }

  const sync = () => {
    const run = flags.visible && flags.inView && !reducedMotion
    if (run && frameId === 0) {
      last = 0
      frameId = requestAnimationFrame(tick)
    } else if (!run && frameId !== 0 && !reducedMotion) {
      cancelAnimationFrame(frameId)
      frameId = 0
    }
  }

  const resize = () => {
    const rect = canvas.getBoundingClientRect()
    view.dpr = Math.min(window.devicePixelRatio || 1, MAX_DPR)
    view.width = rect.width
    view.height = rect.height
    canvas.width = Math.round(rect.width * view.dpr)
    canvas.height = Math.round(rect.height * view.dpr)
    view.zone = clearOf ? zoneOf(rect, clearOf.getBoundingClientRect()) : undefined
    canvas.style.maskImage = view.zone ? clearMask(view.zone) : ''
    draw()
  }

  const onPointerMove = (event: PointerEvent) => {
    const rect = canvas.getBoundingClientRect()
    const x = event.clientX - rect.left
    const y = event.clientY - rect.top
    if (drag.active && event.pointerId === drag.id) {
      const dx = event.clientX - drag.x
      const frames = Math.max(1, (event.timeStamp - drag.time) / FRAME_MS)
      m.yaw += dx * DRAG_RATE
      m.velocity = 0.2 * m.velocity + 0.8 * ((dx * DRAG_RATE) / frames)
      drag.x = event.clientX
      drag.time = event.timeStamp
      if (reducedMotion) requestDraw()
    }
    if (reducedMotion || event.pointerType === 'touch') return
    const bounds = surface.getBoundingClientRect()
    m.targetX = parallaxTilt(((event.clientX - bounds.left) / bounds.width) * 2 - 1, MAX_TILT)
    m.targetY = parallaxTilt(((event.clientY - bounds.top) / bounds.height) * 2 - 1, MAX_TILT)
    input.pointer = { x, y }
    input.lastInteraction = performance.now()
  }
  const onPointerLeave = () => {
    input.pointer = null
  }
  const onPointerDown = (event: PointerEvent) => {
    if (event.button !== 0) return
    drag.active = true
    drag.id = event.pointerId
    drag.x = event.clientX
    drag.time = event.timeStamp
    m.velocity = 0
    input.lastInteraction = performance.now()
    canvas.setPointerCapture(event.pointerId)
    canvas.style.cursor = 'grabbing'
  }
  const onPointerUp = (event: PointerEvent) => {
    if (!drag.active || event.pointerId !== drag.id) return
    drag.active = false
    if (reducedMotion || event.timeStamp - drag.time > STILL_RELEASE_MS) m.velocity = 0
    input.lastInteraction = performance.now()
    canvas.style.cursor = ''
  }
  // Pressing on the canvas must never move focus out of the form or start a text selection.
  const keepFocus = (event: MouseEvent) => {
    event.preventDefault()
  }
  const onVisibility = () => {
    flags.visible = !document.hidden
    sync()
  }

  resize()
  const resizeObserver = new ResizeObserver(resize)
  resizeObserver.observe(canvas)
  if (clearOf) resizeObserver.observe(clearOf)
  const intersection = new IntersectionObserver(([entry]) => {
    flags.inView = entry?.isIntersecting ?? true
    sync()
  })
  intersection.observe(canvas)
  document.addEventListener('visibilitychange', onVisibility)
  surface.addEventListener('pointermove', onPointerMove)
  surface.addEventListener('pointerleave', onPointerLeave)
  canvas.addEventListener('pointerdown', onPointerDown)
  canvas.addEventListener('pointerup', onPointerUp)
  canvas.addEventListener('pointercancel', onPointerUp)
  canvas.addEventListener('mousedown', keepFocus)
  sync()

  return {
    setPalette: (next) => {
      palette = next
      requestDraw()
    },
    startTrail: () => {
      if (reducedMotion) return
      const usable = (i: number) => {
        const p = projected[i]
        return !!p && p.depth > 0.6 && !inside(p, view.zone)
      }
      const starts = projected.map((_, i) => i).filter(usable)
      trailCount += 1
      const start = starts[(trailCount * 7) % Math.max(1, starts.length)]
      if (start === undefined) return
      const path = trailPath(scene.neighbours, start, TRAIL_LENGTH, usable)
      if (path.length >= 3) trail = { path, start: performance.now() }
    },
    destroy: () => {
      cancelAnimationFrame(frameId)
      resizeObserver.disconnect()
      intersection.disconnect()
      document.removeEventListener('visibilitychange', onVisibility)
      surface.removeEventListener('pointermove', onPointerMove)
      surface.removeEventListener('pointerleave', onPointerLeave)
      canvas.removeEventListener('pointerdown', onPointerDown)
      canvas.removeEventListener('pointerup', onPointerUp)
      canvas.removeEventListener('pointercancel', onPointerUp)
      canvas.removeEventListener('mousedown', keepFocus)
    },
  }
}

function zoneOf(canvas: DOMRect, copy: DOMRect): Zone {
  return {
    left: copy.left - canvas.left - CLEAR_PAD,
    top: copy.top - canvas.top - CLEAR_PAD,
    right: copy.right - canvas.left + CLEAR_PAD,
    bottom: copy.bottom - canvas.top + CLEAR_PAD,
  }
}

function inside(p: Projected, zone: Zone | undefined): boolean {
  if (!zone) return false
  const f = CLEAR_FEATHER
  return p.x > zone.left - f && p.x < zone.right + f && p.y > zone.top - f && p.y < zone.bottom + f
}

/**
 * Two feathered bands whose union (the default mask composite) hides a soft-edged rectangle
 * around the copy. GPU-composited, so it costs nothing per frame.
 */
function clearMask({ left, top, right, bottom }: Zone): string {
  const px = (n: number) => `${String(Math.round(n))}px`
  const f = CLEAR_FEATHER
  const band = (dir: string, a: number, b: number) =>
    `linear-gradient(${dir}, #000 ${px(a - f)}, transparent ${px(a)}, transparent ${px(b)}, #000 ${px(b + f)})`
  return `${band('to right', left, right)}, ${band('to bottom', top, bottom)}`
}
