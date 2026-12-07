import { ArrowLeft } from 'lucide-react'
import type { ReactNode } from 'react'
import { Link } from 'react-router'

import { EmeraldRibbonShader } from '@/components/visuals/EmeraldRibbonShader'

interface AuthLayoutProps {
  title: string
  description: string
  routeLabel?: string
  children: ReactNode
  /** Link row under the form, e.g. "Don't have an account? Signup". */
  footer: ReactNode
}

/**
 * Dedicated Neon-Emerald Optical Ribbon Auth layout (`/sign-in` and `/sign-up`):
 * full-viewport WebGL EmeraldRibbonShader, top-left return pill to `/`, and centered
 * translucent `.prism-glass-card`.
 */
export function AuthLayout({
  title,
  description,
  routeLabel = 'ENCRYPTED SESSION',
  children,
  footer,
}: AuthLayoutProps) {
  return (
    <div className="relative min-h-svh overflow-y-auto bg-[#020503] text-white">
      <EmeraldRibbonShader />

      <header className="fixed top-6 right-6 left-6 z-20 flex items-center justify-between sm:top-8 sm:right-10 sm:left-10">
        <Link
          to="/"
          className="nav-pill-btn inline-flex items-center gap-2 rounded-full px-4 py-2 text-xs font-medium text-white/90"
        >
          <ArrowLeft className="h-3.5 w-3.5" aria-hidden />
          <span>Back to VajraNex</span>
        </Link>

        <span className="hidden font-mono text-[11px] tracking-[0.2em] text-emerald-300/70 uppercase sm:inline">
          {routeLabel}
        </span>
      </header>

      <main
        id="main"
        className="relative z-10 flex min-h-svh items-center justify-center px-5 py-24"
      >
        <div className="prism-glass-card w-full max-w-[420px] px-8 py-11 sm:px-10 sm:py-12">
          <div className="mb-9">
            <h1 className="text-[38px] leading-[1.05] font-semibold tracking-[-0.03em] text-white sm:text-[42px]">
              {title}
            </h1>
            <p className="mt-2 text-[14px] font-normal text-emerald-100/75">{description}</p>
          </div>

          <div>{children}</div>

          <div className="mt-6 text-[13px] text-emerald-50/75">{footer}</div>
        </div>
      </main>
    </div>
  )
}
