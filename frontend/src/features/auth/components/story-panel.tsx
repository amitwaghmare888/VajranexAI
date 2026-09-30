import { lazy, Suspense, useCallback, useRef, useState } from 'react'

import { BrandMark } from './brand-mark'
import { EvidenceTrace } from './evidence-trace'

// Decorative, so it loads in its own chunk after the form.
const GraphGlobe = lazy(() => import('./graph-globe').then((m) => ({ default: m.GraphGlobe })))

/** Fine grain (SVG turbulence) for depth; drawn at 2.5 percent opacity. */
const GRAIN =
  "url(\"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='160' height='160'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.9' numOctaves='2' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E\")"

/**
 * Left half of Sign in and Sign up: headline, the live Evidence Trace and the interactive globe,
 * which lights a trail each time the trace starts a scenario. Everything visual is aria-hidden;
 * one sr-only sentence says what the product does.
 */
export function StoryPanel() {
  const copyRef = useRef<HTMLDivElement>(null)
  const [trail, setTrail] = useState(0)
  const onScenarioStart = useCallback(() => {
    setTrail((count) => count + 1)
  }, [])

  return (
    <aside className="relative hidden overflow-hidden bg-background lg:flex lg:flex-col lg:justify-between lg:p-12">
      <div
        aria-hidden
        className="pointer-events-none absolute inset-0 bg-[radial-gradient(ellipse_55%_60%_at_80%_50%,var(--primary-subtle),transparent_70%)]"
      />
      <Suspense fallback={null}>
        <GraphGlobe clearOf={copyRef} trail={trail} className="absolute inset-0 size-full" />
      </Suspense>
      <div
        aria-hidden
        className="pointer-events-none absolute inset-0 opacity-[0.025] mix-blend-overlay dark:mix-blend-soft-light"
        style={{ backgroundImage: GRAIN }}
      />
      {/* Hairline divider: fades in from the top and out at the bottom, faintly accent-tinted. */}
      <div
        aria-hidden
        className="pointer-events-none absolute inset-y-0 right-0 w-px bg-[linear-gradient(to_bottom,transparent,var(--border-strong)_18%,color-mix(in_srgb,var(--primary)_40%,var(--border-strong))_50%,var(--border-strong)_82%,transparent)]"
      />

      <BrandMark className="pointer-events-none relative" />
      <div className="pointer-events-none flex flex-1 items-center py-10">
        <div ref={copyRef} className="relative w-full max-w-[480px]">
          <h2 className="animate-in text-[44px] leading-[1.1] font-semibold tracking-[-0.02em] text-balance duration-300 ease-out fill-mode-both fade-in slide-in-from-bottom-2">
            Every scam leaves a trail.
          </h2>
          <p className="mt-4 max-w-[420px] animate-in text-base leading-relaxed text-muted-foreground duration-300 ease-out fill-mode-both fade-in slide-in-from-bottom-2">
            Follow it across chats, numbers and links, and see the next move before it lands.
          </p>
          <p className="sr-only">
            VAJRANEX AI links evidence from chats, phone numbers and links across cases, explains
            every claim with its sources and predicts the next stage of a fraud.
          </p>
          <EvidenceTrace onScenarioStart={onScenarioStart} className="mt-10" />
        </div>
      </div>
      <p className="pointer-events-none relative font-mono text-xs text-muted-foreground">
        Major project · Saraswati College of Engineering, Kharghar
      </p>
    </aside>
  )
}
