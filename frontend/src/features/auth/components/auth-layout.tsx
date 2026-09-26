import { Moon, Network, ShieldCheck, Sun, TrendingUp, type LucideIcon } from 'lucide-react'
import { lazy, Suspense, useRef, type ReactNode } from 'react'

import { useTheme } from '@/shared/lib/theme'
import { Button } from '@/shared/ui/button'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/shared/ui/tooltip'

import { BrandMark } from './brand-mark'

// Decorative, so it loads in its own chunk after the form.
const GraphGlobe = lazy(() => import('./graph-globe').then((m) => ({ default: m.GraphGlobe })))

const CAPABILITIES: { icon: LucideIcon; text: string }[] = [
  { icon: Network, text: 'Correlate evidence across cases' },
  { icon: ShieldCheck, text: 'Explain every claim with its evidence' },
  { icon: TrendingUp, text: 'Predict the next fraud stage' },
]

interface AuthLayoutProps {
  title: string
  description: string
  children: ReactNode
  /** Link row under the form, e.g. "New to VAJRANEX? Create an account". */
  footer: ReactNode
}

/**
 * Sign in and Sign up (Stitch sign_in_3d_graph): dark brand panel with the graph globe on the
 * left, form on the right. The brand panel stays dark in both themes; the form follows the theme.
 */
export function AuthLayout({ title, description, children, footer }: AuthLayoutProps) {
  const { theme, toggleTheme } = useTheme()
  const nextTheme = theme === 'dark' ? 'light' : 'dark'
  const copyRef = useRef<HTMLDivElement>(null)

  return (
    <div className="grid min-h-svh bg-background lg:grid-cols-[minmax(0,55fr)_minmax(0,45fr)]">
      <aside className="dark relative hidden overflow-hidden border-r bg-background text-foreground lg:flex lg:flex-col lg:justify-between lg:p-12">
        <Suspense fallback={null}>
          <GraphGlobe clearOf={copyRef} className="absolute inset-0 size-full" />
        </Suspense>
        <BrandMark className="relative" />
        <div ref={copyRef} className="relative isolate max-w-[520px] space-y-8">
          <div
            aria-hidden
            className="pointer-events-none absolute -inset-16 -z-10 bg-[radial-gradient(closest-side,var(--background),transparent)]"
          />
          <h2 className="text-[40px] leading-[1.15] font-semibold tracking-[-0.02em]">
            See the whole fraud chain,
            <br />
            not just the message.
          </h2>
          <ul className="space-y-4">
            {CAPABILITIES.map(({ icon: Icon, text }) => (
              <li key={text} className="flex items-center gap-3 text-[15px]">
                <Icon className="size-4 shrink-0 text-primary" aria-hidden />
                {text}
              </li>
            ))}
          </ul>
        </div>
        <p className="relative font-mono text-xs text-muted-foreground">
          Major project · Saraswati College of Engineering, Kharghar
        </p>
      </aside>

      <main id="main" className="flex flex-col bg-card px-6 py-6 sm:px-10">
        <div className="flex items-center justify-between lg:justify-end">
          <BrandMark className="lg:hidden" />
          <Tooltip>
            <TooltipTrigger asChild>
              <Button
                variant="ghost"
                size="icon-sm"
                onClick={toggleTheme}
                aria-label={`Switch to ${nextTheme} theme`}
              >
                {theme === 'dark' ? <Sun aria-hidden /> : <Moon aria-hidden />}
              </Button>
            </TooltipTrigger>
            <TooltipContent>Switch to {nextTheme} theme</TooltipContent>
          </Tooltip>
        </div>
        <div className="flex flex-1 items-center justify-center py-10">
          <div className="w-full max-w-[400px]">
            <div className="space-y-2">
              <h1 className="text-2xl font-semibold">{title}</h1>
              <p className="text-sm text-muted-foreground">{description}</p>
            </div>
            <div className="mt-8">{children}</div>
            <div className="mt-8 border-t pt-6 text-center text-sm text-muted-foreground">
              {footer}
            </div>
          </div>
        </div>
      </main>
    </div>
  )
}
