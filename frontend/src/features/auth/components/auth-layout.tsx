import { FileCheck2, Moon, Network, Sun, TrendingUp, type LucideIcon } from 'lucide-react'
import type { ReactNode } from 'react'

import { useTheme } from '@/shared/lib/theme'
import { Button } from '@/shared/ui/button'

import { BrandMark } from './brand-mark'

const CAPABILITIES: { icon: LucideIcon; title: string; description: string }[] = [
  {
    icon: Network,
    title: 'Evidence knowledge graph',
    description:
      'Phones, UPI IDs, links and accounts from chats, documents and calls, linked across cases.',
  },
  {
    icon: FileCheck2,
    title: 'Corroborated claims',
    description: 'Every claim cites the tool run and artifact it came from.',
  },
  {
    icon: TrendingUp,
    title: 'Stage and next-step prediction',
    description: 'The current fraud stage and the most likely next move, with reasons.',
  },
]

interface AuthLayoutProps {
  title: string
  description: string
  children: ReactNode
  /** Link row under the form, e.g. "No account? Create one". */
  footer: ReactNode
}

/** Split layout for Sign in and Sign up: product panel left (desktop), form right. */
export function AuthLayout({ title, description, children, footer }: AuthLayoutProps) {
  const { theme, toggleTheme } = useTheme()
  const nextTheme = theme === 'dark' ? 'light' : 'dark'

  return (
    <div className="grid min-h-svh bg-background lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)]">
      <aside className="relative hidden overflow-hidden border-r bg-sidebar lg:flex lg:flex-col lg:justify-between lg:p-10">
        <div
          aria-hidden
          className="pointer-events-none absolute inset-0 bg-[radial-gradient(var(--border)_1px,transparent_1px)] mask-[linear-gradient(to_bottom,black,transparent_80%)] bg-size-[20px_20px]"
        />
        <BrandMark className="relative" />
        <div className="relative max-w-md space-y-8">
          <div className="space-y-3">
            <h2 className="text-[28px] leading-tight font-semibold tracking-tight text-balance">
              Trace multi-stage cyber fraud from the first message to the next move.
            </h2>
            <p className="text-sm text-muted-foreground">
              A multi-agent investigation workspace for cyber-crime cells and fraud analysts.
            </p>
          </div>
          <ul className="space-y-5">
            {CAPABILITIES.map(({ icon: Icon, title: capability, description: text }) => (
              <li key={capability} className="flex gap-3">
                <span className="mt-0.5 flex size-8 shrink-0 items-center justify-center rounded-md border bg-background/60 text-primary">
                  <Icon className="size-4" aria-hidden />
                </span>
                <div>
                  <p className="text-sm font-medium">{capability}</p>
                  <p className="text-sm text-muted-foreground">{text}</p>
                </div>
              </li>
            ))}
          </ul>
        </div>
        <p className="relative text-xs text-muted-foreground">
          Major project · Dept. of Computer Engineering, Saraswati College of Engineering
        </p>
      </aside>

      <main id="main" className="flex flex-col px-6 py-6 sm:px-10">
        <div className="flex items-center justify-between lg:justify-end">
          <BrandMark className="lg:hidden" />
          <Button
            variant="ghost"
            size="icon-sm"
            onClick={toggleTheme}
            aria-label={`Switch to ${nextTheme} theme`}
          >
            {theme === 'dark' ? <Sun aria-hidden /> : <Moon aria-hidden />}
          </Button>
        </div>
        <div className="flex flex-1 items-center justify-center py-10">
          <div className="w-full max-w-sm space-y-6">
            <div className="space-y-1.5">
              <h1 className="text-xl font-semibold tracking-tight">{title}</h1>
              <p className="text-sm text-muted-foreground">{description}</p>
            </div>
            {children}
            <div className="text-sm text-muted-foreground">{footer}</div>
          </div>
        </div>
      </main>
    </div>
  )
}
