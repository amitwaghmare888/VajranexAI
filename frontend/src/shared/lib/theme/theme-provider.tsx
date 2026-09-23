import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'

import { ThemeContext, type AppTheme } from './theme-context'

const STORAGE_KEY = 'vajranex-theme'

function readStoredTheme(fallback: AppTheme): AppTheme {
  try {
    const stored = window.localStorage.getItem(STORAGE_KEY)
    return stored === 'light' || stored === 'dark' ? stored : fallback
  } catch {
    return fallback // storage blocked (private mode, sandboxed iframe)
  }
}

function persistTheme(theme: AppTheme): void {
  try {
    window.localStorage.setItem(STORAGE_KEY, theme)
  } catch {
    // Non-critical: the theme simply resets to the default next visit.
  }
}

interface ThemeProviderProps {
  children: ReactNode
  defaultTheme?: AppTheme
}

/**
 * Applies the `dark`/`light` class to <html> and remembers the choice per browser.
 * index.html ships with class="dark", so the default theme renders without a flash.
 */
export function ThemeProvider({ children, defaultTheme = 'dark' }: ThemeProviderProps) {
  const [theme, setThemeState] = useState<AppTheme>(() => readStoredTheme(defaultTheme))

  useEffect(() => {
    const root = document.documentElement
    root.classList.toggle('dark', theme === 'dark')
    root.classList.toggle('light', theme === 'light')
    root.style.colorScheme = theme
  }, [theme])

  const setTheme = useCallback((next: AppTheme) => {
    setThemeState(next)
    persistTheme(next)
  }, [])

  const value = useMemo(
    () => ({
      theme,
      setTheme,
      toggleTheme: () => {
        setTheme(theme === 'dark' ? 'light' : 'dark')
      },
    }),
    [theme, setTheme],
  )

  return <ThemeContext value={value}>{children}</ThemeContext>
}
