import { type RefObject, useEffect, useRef } from 'react'

import { cn } from '@/shared/lib/utils'

interface ParticleCoreCanvasProps {
  /** Scroll-driven morph progress from 0 (sphere) -> 0.5 (correlation knot) -> 1 (orbital rings). */
  progressRef: RefObject<number>
  className?: string
}

interface Vec3 {
  x: number
  y: number
  z: number
}

interface Particle {
  s0: Vec3
  s1: Vec3
  s2: Vec3
  size: number
  alpha: number
  bright: boolean
}

const PARTICLE_COUNT = 1350

function buildParticles(): Particle[] {
  const list: Particle[] = []
  for (let i = 0; i < PARTICLE_COUNT; i++) {
    const phi = Math.acos(1 - (2 * (i + 0.5)) / PARTICLE_COUNT)
    const theta = Math.PI * (1 + Math.sqrt(5)) * i
    const r0 = 155 + (Math.random() - 0.5) * 18
    const s0: Vec3 = {
      x: r0 * Math.sin(phi) * Math.cos(theta),
      y: r0 * Math.cos(phi),
      z: r0 * Math.sin(phi) * Math.sin(theta),
    }

    const branch = i % 2 === 0 ? 1 : -1
    const u = ((i / PARTICLE_COUNT) * 2 - 1) * 1.15
    const spread = 32 * (0.4 + Math.abs(u) * 0.9)
    const ang = Math.random() * Math.PI * 2
    const rad = Math.sqrt(Math.random()) * spread
    const s1: Vec3 = {
      x: u * 165 + Math.cos(ang) * rad,
      y: branch * u * 155 + Math.sin(ang) * rad * 0.85,
      z: Math.sin(u * 3.1) * 55 + (Math.random() - 0.5) * 48,
    }

    const side = i % 2 === 0 ? -1 : 1
    const tAng = Math.random() * Math.PI * 2
    const tubeR = 115 + (Math.random() - 0.5) * 34
    const s2: Vec3 = {
      x: side * 148 + Math.cos(tAng) * tubeR * 0.82,
      y: Math.sin(tAng) * tubeR * 0.86,
      z: (Math.random() - 0.5) * 70,
    }

    list.push({
      s0,
      s1,
      s2,
      size: 0.9 + Math.random() * 1.7,
      alpha: 0.35 + Math.random() * 0.65,
      bright: Math.random() > 0.76,
    })
  }
  return list
}

const lerp = (a: number, b: number, t: number) => a + (b - a) * t

/**
 * 1,350-particle 3D perspective canvas morphing smoothly across Fibonacci Sphere,
 * Neural Cross-Knot, and Dual Orbital Vortex Rings based on `progressRef`.
 */
export function ParticleCoreCanvas({ progressRef, className }: ParticleCoreCanvasProps) {
  const canvasRef = useRef<HTMLCanvasElement>(null)

  useEffect(() => {
    const canvas = canvasRef.current
    const ctx = canvas?.getContext('2d')
    const parent = canvas?.parentElement
    if (!canvas || !ctx || !parent) return undefined

    const particles = buildParticles()
    const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    let width = 0
    let height = 0
    let mx = 0
    let my = 0
    let rotY = 0
    let inView = true
    let visible = !document.hidden
    let rafId = 0

    const resize = () => {
      const rect = parent.getBoundingClientRect()
      width = rect.width
      height = rect.height
      const dpr = Math.min(window.devicePixelRatio || 1, 2)
      canvas.width = Math.max(1, Math.floor(width * dpr))
      canvas.height = Math.max(1, Math.floor(height * dpr))
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
    }

    const drawFrame = (advanceSpin: boolean) => {
      if (width <= 0 || height <= 0) return
      ctx.clearRect(0, 0, width, height)

      if (advanceSpin) rotY += 0.0045
      const ry = rotY + mx * 0.7
      const rx = my * 0.5
      const cosY = Math.cos(ry)
      const sinY = Math.sin(ry)
      const cosX = Math.cos(rx)
      const sinX = Math.sin(rx)
      const cx = width * 0.5
      const cy = height * 0.46
      const fov = 560

      const p = Math.max(0, Math.min(1, progressRef.current))
      const inFirst = p <= 0.5
      const localT = inFirst ? p * 2 : (p - 0.5) * 2
      const eased = localT * localT * (3 - 2 * localT)

      for (const pt of particles) {
        const from = inFirst ? pt.s0 : pt.s1
        const to = inFirst ? pt.s1 : pt.s2
        const x = lerp(from.x, to.x, eased)
        const y = lerp(from.y, to.y, eased)
        const z = lerp(from.z, to.z, eased)

        const x1 = x * cosY - z * sinY
        const z1 = x * sinY + z * cosY
        const y2 = y * cosX - z1 * sinX
        const z2 = y * sinX + z1 * cosX

        const scale = fov / (fov + z2 + 240)
        if (scale <= 0) continue
        const alpha = Math.max(0.08, Math.min(1, pt.alpha * scale * 1.1))
        ctx.fillStyle = pt.bright
          ? `rgba(167, 243, 208, ${alpha})`
          : `rgba(34, 197, 94, ${alpha * 0.88})`
        ctx.beginPath()
        ctx.arc(cx + x1 * scale, cy + y2 * scale, pt.size * scale, 0, Math.PI * 2)
        ctx.fill()
      }
    }

    const tick = () => {
      rafId = 0
      if (!inView || !visible || reducedMotion) return
      drawFrame(true)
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
      mx = (event.clientX / window.innerWidth - 0.5) * 0.6
      my = (event.clientY / window.innerHeight - 0.5) * 0.4
    }

    const onVisibility = () => {
      visible = !document.hidden
      sync()
    }

    const resizeObserver = new ResizeObserver(() => {
      resize()
      if (reducedMotion) drawFrame(false)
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
    drawFrame(false)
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
  }, [progressRef])

  return (
    <canvas
      ref={canvasRef}
      aria-hidden
      className={cn('pointer-events-none block size-full', className)}
    />
  )
}
