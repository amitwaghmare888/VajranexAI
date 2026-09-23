import { createContext, useContext } from 'react'

export type AppTheme = 'dark' | 'light'

export interface ThemeState {
  theme: AppTheme
  setTheme: (theme: AppTheme) => void
  toggleTheme: () => void
}

export const ThemeContext = createContext<ThemeState | null>(null)

/** Current theme and setters. Must be used inside `ThemeProvider`. */
export function useTheme(): ThemeState {
  const context = useContext(ThemeContext)
  if (!context) {
    throw new Error('useTheme must be used within a ThemeProvider.')
  }
  return context
}
