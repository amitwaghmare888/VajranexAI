import { useEffect, useRef, useState } from 'react'

import { cn } from '@/shared/lib/utils'

interface EmeraldRibbonShaderProps {
  className?: string
}

const VERTEX_SHADER = `
  attribute vec2 a_pos;
  void main() {
    gl_Position = vec4(a_pos, 0.0, 1.0);
  }
`

const FRAGMENT_SHADER = `
  precision highp float;
  uniform vec2 u_res;
  uniform float u_time;
  uniform vec2 u_mouse;

  mat2 rot(float a) {
    float s = sin(a);
    float c = cos(a);
    return mat2(c, -s, s, c);
  }

  vec3 ribbon(vec2 p, float t, float freq, float amp, float phase, float width, vec3 col) {
    float y = sin(p.x * freq + t + phase) * amp + cos(p.x * freq * 0.55 - t * 0.6 + phase) * (amp * 0.45);
    float d = abs(p.y - y);
    float core = (width * 0.13) / (d + width * 0.11);
    float glow = width / (d + width * 0.9);
    return col * pow(glow, 1.48) * 0.68 + vec3(0.86, 1.0, 0.92) * pow(core, 2.2) * 0.34;
  }

  void main() {
    vec2 uv = (gl_FragCoord.xy * 2.0 - u_res.xy) / min(u_res.x, u_res.y);
    vec2 m = (u_mouse - 0.5) * 0.34;
    float t = u_time * 0.42;

    vec3 col = vec3(0.008, 0.020, 0.012);

    vec2 p1 = rot(0.42) * (uv + m * 0.28);
    col += ribbon(p1 + vec2(0.0, 0.30), t * 0.88, 1.45, 0.38, 0.2, 0.056, vec3(0.05, 0.95, 0.45));
    col += ribbon(p1 + vec2(0.2, -0.20), t * 0.70, 1.25, 0.42, 2.1, 0.072, vec3(0.02, 0.76, 0.52));

    vec2 p2 = rot(-0.54) * (uv - m * 0.24);
    col += ribbon(p2 + vec2(-0.1, -0.24), -t * 0.84, 1.35, 0.35, 1.0, 0.050, vec3(0.42, 1.0, 0.22));
    col += ribbon(p2 + vec2(0.15, 0.40), -t * 0.60, 1.65, 0.28, 3.6, 0.044, vec3(0.18, 0.98, 0.58));

    vec2 p3 = rot(0.96) * (uv + m * 0.18);
    col += ribbon(p3 + vec2(0.0, 0.08), t * 0.64, 1.50, 0.44, 4.4, 0.064, vec3(0.03, 0.88, 0.68));
    col += ribbon(p3 + vec2(0.2, -0.50), t * 1.02, 1.80, 0.26, 0.9, 0.042, vec3(0.58, 1.0, 0.36));

    float centerGlow = exp(-length(uv - m * 0.28) * 1.9);
    col += vec3(0.08, 0.46, 0.24) * centerGlow * 0.28;

    col = 1.0 - exp(-col * 1.08);
    col = pow(col, vec3(0.97));
    col *= (1.0 - 0.32 * length(gl_FragCoord.xy / u_res.xy - 0.5));
    gl_FragColor = vec4(col, 1.0);
  }
`

/**
 * 60fps WebGL GLSL shader rendering 3 sweeping diagonal emerald optical ribbon bundles over
 * `#020503` with cursor refraction. Falls back gracefully to a static emerald radial gradient
 * when WebGL is unavailable (e.g. headless/JSDOM) or under `prefers-reduced-motion`.
 */
export function EmeraldRibbonShader({ className }: EmeraldRibbonShaderProps) {
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const [fallback, setFallback] = useState(false)

  useEffect(() => {
    const canvas = canvasRef.current
    if (!canvas) return undefined

    const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    let gl: WebGLRenderingContext | null = null
    try {
      gl = canvas.getContext('webgl', {
        alpha: false,
        antialias: false,
        powerPreference: 'high-performance',
      })
    } catch {
      gl = null
    }

    if (!gl) {
      queueMicrotask(() => {
        setFallback(true)
      })
      return undefined
    }

    const compileShader = (type: number, src: string): WebGLShader | null => {
      const shader = gl.createShader(type)
      if (!shader) return null
      gl.shaderSource(shader, src)
      gl.compileShader(shader)
      if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) {
        gl.deleteShader(shader)
        return null
      }
      return shader
    }

    const vs = compileShader(gl.VERTEX_SHADER, VERTEX_SHADER)
    const fs = compileShader(gl.FRAGMENT_SHADER, FRAGMENT_SHADER)
    if (!vs || !fs) {
      if (vs) gl.deleteShader(vs)
      if (fs) gl.deleteShader(fs)
      queueMicrotask(() => {
        setFallback(true)
      })
      return undefined
    }
    const prog = gl.createProgram()

    gl.attachShader(prog, vs)
    gl.attachShader(prog, fs)
    gl.linkProgram(prog)
    if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) {
      gl.deleteShader(vs)
      gl.deleteShader(fs)
      gl.deleteProgram(prog)
      queueMicrotask(() => {
        setFallback(true)
      })
      return undefined
    }
    gl.useProgram(prog)

    const buf = gl.createBuffer()
    gl.bindBuffer(gl.ARRAY_BUFFER, buf)
    gl.bufferData(
      gl.ARRAY_BUFFER,
      new Float32Array([-1, -1, 1, -1, -1, 1, -1, 1, 1, -1, 1, 1]),
      gl.STATIC_DRAW,
    )

    const pos = gl.getAttribLocation(prog, 'a_pos')
    gl.enableVertexAttribArray(pos)
    gl.vertexAttribPointer(pos, 2, gl.FLOAT, false, 0, 0)

    const uRes = gl.getUniformLocation(prog, 'u_res')
    const uTime = gl.getUniformLocation(prog, 'u_time')
    const uMouse = gl.getUniformLocation(prog, 'u_mouse')

    const targetMouse = { x: 0.5, y: 0.5 }
    const currentMouse = { x: 0.5, y: 0.5 }
    let inView = true
    let visible = !document.hidden
    let rafId = 0

    const resize = () => {
      const dpr = Math.min(window.devicePixelRatio || 1, 2)
      canvas.width = Math.max(1, Math.floor(window.innerWidth * dpr))
      canvas.height = Math.max(1, Math.floor(window.innerHeight * dpr))
      gl.viewport(0, 0, canvas.width, canvas.height)
    }

    const drawFrame = (timeSeconds: number) => {
      currentMouse.x += (targetMouse.x - currentMouse.x) * 0.05
      currentMouse.y += (targetMouse.y - currentMouse.y) * 0.05
      gl.uniform2f(uRes, canvas.width, canvas.height)
      gl.uniform1f(uTime, timeSeconds)
      gl.uniform2f(uMouse, currentMouse.x, currentMouse.y)
      gl.drawArrays(gl.TRIANGLES, 0, 6)
    }

    const t0 = performance.now()
    const tick = (now: number) => {
      rafId = 0
      if (!inView || !visible || reducedMotion) return
      drawFrame((now - t0) * 0.001)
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
      targetMouse.x = event.clientX / Math.max(1, window.innerWidth)
      targetMouse.y = 1 - event.clientY / Math.max(1, window.innerHeight)
    }

    const onVisibility = () => {
      visible = !document.hidden
      sync()
    }

    const intersection =
      typeof IntersectionObserver !== 'undefined'
        ? new IntersectionObserver(([entry]) => {
            inView = entry?.isIntersecting ?? true
            sync()
          })
        : undefined
    intersection?.observe(canvas)

    resize()
    drawFrame(0)
    if (!reducedMotion) sync()

    window.addEventListener('resize', resize)
    window.addEventListener('pointermove', onPointerMove, { passive: true })
    document.addEventListener('visibilitychange', onVisibility)

    return () => {
      cancelAnimationFrame(rafId)
      intersection?.disconnect()
      window.removeEventListener('resize', resize)
      window.removeEventListener('pointermove', onPointerMove)
      document.removeEventListener('visibilitychange', onVisibility)
      gl.deleteBuffer(buf)
      gl.deleteProgram(prog)
      gl.deleteShader(vs)
      gl.deleteShader(fs)
    }
  }, [])

  if (fallback) {
    return (
      <div
        aria-hidden
        className={cn(
          'pointer-events-none fixed inset-0 z-0 bg-[#020503]',
          'bg-[radial-gradient(ellipse_60%_50%_at_30%_35%,rgb(34_197_94_/_0.22),transparent_65%),radial-gradient(ellipse_55%_45%_at_72%_62%,rgb(16_255_136_/_0.14),transparent_65%)]',
          className,
        )}
      />
    )
  }

  return (
    <canvas
      ref={canvasRef}
      aria-hidden
      className={cn('pointer-events-none fixed inset-0 z-0 h-screen w-screen', className)}
    />
  )
}
