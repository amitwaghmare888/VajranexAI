import { useEffect, useRef } from 'react'

import { cn } from '@/shared/lib/utils'

interface QuadtreeHeroCanvasProps {
  className?: string
}

interface EmitterSpec {
  ox: number
  oy: number
  rx: number
  ry: number
  sx: number
  sy: number
  phase: number
  radius: number
}

interface ActiveEmitter {
  x: number
  y: number
  r: number
  strength: number
}

const EMITTERS: readonly EmitterSpec[] = [
  { ox: 0.68, oy: 0.32, rx: 0.14, ry: 0.13, sx: 0.36, sy: 0.28, phase: 0.0, radius: 225 },
  { ox: 0.84, oy: 0.58, rx: 0.13, ry: 0.16, sx: 0.3, sy: 0.4, phase: 1.8, radius: 245 },
  { ox: 0.52, oy: 0.68, rx: 0.15, ry: 0.13, sx: 0.26, sy: 0.34, phase: 3.4, radius: 195 },
  { ox: 0.76, oy: 0.18, rx: 0.14, ry: 0.1, sx: 0.42, sy: 0.25, phase: 5.1, radius: 185 },
  { ox: 0.28, oy: 0.48, rx: 0.18, ry: 0.18, sx: 0.3, sy: 0.26, phase: 2.5, radius: 210 },
]

const ROOT_SIZE = 204
const MAX_DEPTH = 4
const BLOOM_SCALE = 0.28

function hash2(x: number, y: number): number {
  const n = Math.sin(x * 12.9898 + y * 78.233) * 43758.5453
  return n - Math.floor(n)
}

/**
 * 60fps recursive quadtree subdivision canvas with 5 drifting organic energy emitters,
 * smooth cursor radar injection, and dual-pass half-resolution optical emerald bloom.
 */
export function QuadtreeHeroCanvas({ className }: QuadtreeHeroCanvasProps) {
  const canvasRef = useRef<HTMLCanvasElement>(null)

  useEffect(() => {
    const canvas = canvasRef.current
    const ctx = canvas?.getContext('2d')
    const parent = canvas?.parentElement
    if (!canvas || !ctx || !parent) return undefined

    const bloomCanvas = document.createElement('canvas')
    const bctx = bloomCanvas.getContext('2d')

    const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    let width = 0
    let height = 0
    let mx = -9999
    let my = -9999
    let smx = -9999
    let smy = -9999
    let inView = true
    let visible = !document.hidden
    let rafId = 0

    const resize = () => {
      const rect = parent.getBoundingClientRect()
      width = rect.width
      height = rect.height
      const dpr = Math.min(window.devicePixelRatio || 1, 1.5)
      canvas.width = Math.max(1, Math.floor(width * dpr))
      canvas.height = Math.max(1, Math.floor(height * dpr))
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0)

      bloomCanvas.width = Math.max(1, Math.floor(width * BLOOM_SCALE))
      bloomCanvas.height = Math.max(1, Math.floor(height * BLOOM_SCALE))
    }

    const energyAt = (x: number, y: number, t: number, activeEmitters: ActiveEmitter[]): number => {
      let e = 0
      for (const em of activeEmitters) {
        const dx = x - em.x
        const dy = y - em.y
        const d2 = dx * dx + dy * dy
        const r2 = em.r * em.r
        if (d2 < r2 * 2.4) {
          e += Math.exp(-d2 / (r2 * 0.72)) * em.strength
        }
      }
      if (smx > -500) {
        const dx = x - smx
        const dy = y - smy
        e += Math.exp(-(dx * dx + dy * dy) / (155 * 155)) * 0.96
      }
      e += (Math.sin(x * 0.012 + t * 1.2) * Math.cos(y * 0.014 - t * 0.95) * 0.5 + 0.5) * 0.11
      return e
    }

    const subdivide = (
      x: number,
      y: number,
      size: number,
      depth: number,
      t: number,
      activeEmitters: ActiveEmitter[],
      scaleX: number,
      scaleY: number,
    ) => {
      const cx = x + size * 0.5
      const cy = y + size * 0.5
      const e = energyAt(cx, cy, t, activeEmitters)

      const threshold = 0.27 + depth * 0.21
      if (depth < MAX_DEPTH && e > threshold && size > 15) {
        const half = size * 0.5
        subdivide(x, y, half, depth + 1, t, activeEmitters, scaleX, scaleY)
        subdivide(x + half, y, half, depth + 1, t, activeEmitters, scaleX, scaleY)
        subdivide(x, y + half, half, depth + 1, t, activeEmitters, scaleX, scaleY)
        subdivide(x + half, y + half, half, depth + 1, t, activeEmitters, scaleX, scaleY)
        return
      }

      if (e < 0.23) return

      const intensity = Math.min(1, (e - 0.23) * 1.2)
      const seed = hash2(Math.floor(x * 0.1), Math.floor(y * 0.1))

      const strokeAlpha = Math.min(0.88, intensity * (depth >= 3 ? 0.86 : 0.44))
      ctx.strokeStyle =
        intensity > 0.76
          ? `rgba(167, 243, 208, ${strokeAlpha})`
          : `rgba(34, 197, 94, ${strokeAlpha})`
      ctx.lineWidth = depth >= 3 ? 0.9 : 0.72
      ctx.strokeRect(x + 0.5, y + 0.5, size - 1, size - 1)

      // Smart luminance zoning: mint-white hot cores in open matrix, calm deep emerald behind copy
      const tx = (cx - width * 0.24) / Math.max(1, width * 0.26)
      const ty = (cy - height * 0.5) / Math.max(1, height * 0.3)
      const textZoneFactor = Math.max(0, Math.min(1, (Math.hypot(tx, ty) - 0.65) / 0.55))

      if (intensity > 0.44) {
        const baseAlpha = (intensity - 0.34) * (depth >= 3 ? 0.66 : 0.28)
        const fillAlpha = baseAlpha * (0.58 + 0.42 * textZoneFactor)
        ctx.fillStyle =
          intensity > 0.8 && depth >= 3 && textZoneFactor > 0.45
            ? `rgba(224, 255, 238, ${Math.min(0.92, fillAlpha * 1.42 * textZoneFactor)})`
            : `rgba(34, 197, 94, ${Math.min(0.52, fillAlpha)})`
        ctx.fillRect(x + 1.5, y + 1.5, size - 3, size - 3)

        if (bctx) {
          const bloomScale = 0.52 + 0.48 * textZoneFactor
          bctx.fillStyle =
            intensity > 0.76 && textZoneFactor > 0.45
              ? `rgba(134, 239, 172, ${Math.min(0.9, intensity * 0.85 * bloomScale)})`
              : `rgba(22, 163, 74, ${intensity * 0.58 * bloomScale})`
          bctx.fillRect(
            x * scaleX,
            y * scaleY,
            Math.max(2, size * scaleX),
            Math.max(2, size * scaleY),
          )
        }
      }

      if (depth >= 2 && seed > 0.75 && intensity > 0.52) {
        ctx.fillStyle = `rgba(134, 239, 172, ${intensity * 0.72})`
        ctx.fillRect(x + size * 0.5 - 0.5, y - 6, 1, size + 12)
      }
    }

    const t0 = performance.now()
    const drawFrame = (now: number) => {
      if (width <= 0 || height <= 0) return

      const t = (now - t0) * 0.001
      if (mx > -500) {
        smx += (mx - smx) * 0.085
        smy += (my - smy) * 0.085
      }

      ctx.fillStyle = '#020403'
      ctx.fillRect(0, 0, width, height)
      bctx?.clearRect(0, 0, bloomCanvas.width, bloomCanvas.height)

      const activeEmitters: ActiveEmitter[] = EMITTERS.map((em, idx) => ({
        x: (em.ox + Math.sin(t * em.sx + em.phase) * em.rx) * width,
        y: (em.oy + Math.cos(t * em.sy + em.phase * 1.2) * em.ry) * height,
        r: em.radius * (0.86 + 0.22 * Math.sin(t * 0.82 + idx)),
        strength: 0.74 + 0.34 * (Math.sin(t * 0.72 + idx * 1.7) * 0.5 + 0.5),
      }))

      const cols = Math.ceil(width / ROOT_SIZE)
      const rows = Math.ceil(height / ROOT_SIZE)
      const scaleX = bloomCanvas.width / width
      const scaleY = bloomCanvas.height / height

      for (let r = 0; r < rows; r++) {
        for (let c = 0; c < cols; c++) {
          subdivide(c * ROOT_SIZE, r * ROOT_SIZE, ROOT_SIZE, 0, t, activeEmitters, scaleX, scaleY)
        }
      }

      if (bctx) {
        ctx.save()
        ctx.globalCompositeOperation = 'lighter'
        ctx.filter = 'blur(24px)'
        ctx.globalAlpha = 0.8
        ctx.drawImage(bloomCanvas, 0, 0, width, height)
        ctx.filter = 'blur(8px)'
        ctx.globalAlpha = 0.5
        ctx.drawImage(bloomCanvas, 0, 0, width, height)
        ctx.restore()
      }
    }

    const tick = (now: number) => {
      rafId = 0
      if (!inView || !visible || reducedMotion) return
      drawFrame(now)
      rafId = requestAnimationFrame(tick)
    }

    const sync = () => {
      if (inView && visible && !reducedMotion) {
        if (rafId === 0) rafId = requestAnimationFrame(tick)
      } else if (rafId !== 0) {
        cancelAnimationFrame(rafId)
        rafId = 0
      }
    }

    const onPointerMove = (event: PointerEvent) => {
      const rect = canvas.getBoundingClientRect()
      mx = event.clientX - rect.left
      my = event.clientY - rect.top
      if (smx < -1000) {
        smx = mx
        smy = my
      }
    }

    const onVisibility = () => {
      visible = !document.hidden
      sync()
    }

    const resizeObserver = new ResizeObserver(() => {
      resize()
      if (reducedMotion) drawFrame(t0)
    })
    resizeObserver.observe(parent)

    const intersection =
      typeof IntersectionObserver !== 'undefined'
        ? new IntersectionObserver(([entry]) => {
            inView = entry?.isIntersecting ?? true
            sync()
          })
        : undefined
    intersection?.observe(canvas)

    resize()
    drawFrame(t0)
    if (!reducedMotion) sync()

    window.addEventListener('pointermove', onPointerMove, { passive: true })
    document.addEventListener('visibilitychange', onVisibility)

    return () => {
      cancelAnimationFrame(rafId)
      resizeObserver.disconnect()
      intersection?.disconnect()
      window.removeEventListener('pointermove', onPointerMove)
      document.removeEventListener('visibilitychange', onVisibility)
    }
  }, [])

  return <canvas ref={canvasRef} aria-hidden className={cn('block size-full', className)} />
}
