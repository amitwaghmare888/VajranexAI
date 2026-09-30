import { Moon, Sun } from 'lucide-react'
import type { ReactNode } from 'react'

import { useTheme } from '@/shared/lib/theme'
import { Button } from '@/shared/ui/button'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/shared/ui/tooltip'

import { BrandMark } from './brand-mark'
import { StoryPanel } from './story-panel'

interface AuthLayoutProps {
  title: string
  description: string
  children: ReactNode
  /** Link row under the form, e.g. "New to VAJRANEX? Create an account". */
  footer: ReactNode
}

/**
 * Sign in and Sign up: the story panel (headline, Evidence Trace, interactive globe) on the
 * left from lg up, the form on the right. Both halves follow the theme. The theme toggle comes
 * last in the DOM so the keyboard reaches the form first; it is placed top right visually.
 */
export function AuthLayout({ title, description, children, footer }: AuthLayoutProps) {
  const { theme, toggleTheme } = useTheme()
  const nextTheme = theme === 'dark' ? 'light' : 'dark'

  return (
    <div className="grid min-h-svh bg-background lg:grid-cols-[minmax(0,55fr)_minmax(0,45fr)]">
      <StoryPanel />

      <main id="main" className="relative flex flex-col bg-card px-6 py-6 sm:px-10">
        <div className="flex h-8 items-center">
          <BrandMark className="lg:hidden" />
        </div>
        <div className="flex flex-1 items-center justify-center py-10">
          <div className="w-full max-w-[400px]">
            <div className="space-y-2">
              <h1 className="text-[28px] leading-tight font-semibold tracking-[-0.02em]">
                {title}
              </h1>
              <p className="text-sm text-muted-foreground">{description}</p>
            </div>
            <div className="mt-8">{children}</div>
            <div className="mt-8 border-t pt-6 text-center text-sm text-muted-foreground">
              {footer}
            </div>
          </div>
        </div>
        <Tooltip>
          <TooltipTrigger asChild>
            <Button
              variant="ghost"
              size="icon-sm"
              onClick={toggleTheme}
              aria-label={`Switch to ${nextTheme} theme`}
              className="absolute top-6 right-6 sm:right-10"
            >
              {theme === 'dark' ? <Sun aria-hidden /> : <Moon aria-hidden />}
            </Button>
          </TooltipTrigger>
          <TooltipContent>Switch to {nextTheme} theme</TooltipContent>
        </Tooltip>
      </main>
    </div>
  )
}
