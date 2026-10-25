import { useEffect } from 'react'

/** The page stays light whatever the app theme is; the previous theme returns on leave. */
export function useLightTheme() {
  useEffect(() => {
    const root = document.documentElement
    const wasDark = root.classList.contains('dark')
    root.classList.remove('dark')
    root.classList.add('light')
    root.style.colorScheme = 'light'
    return () => {
      if (!wasDark) return
      root.classList.replace('light', 'dark')
      root.style.colorScheme = 'dark'
    }
  }, [])
}
