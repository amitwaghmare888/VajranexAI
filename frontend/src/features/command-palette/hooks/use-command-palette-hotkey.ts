import { useEffect } from 'react'

const HOTKEY = 'k'

/** Toggle the palette with Ctrl+K (Windows/Linux) or Cmd+K (macOS). */
export function useCommandPaletteHotkey(toggle: () => void): void {
  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key.toLowerCase() === HOTKEY && (event.ctrlKey || event.metaKey)) {
        event.preventDefault()
        toggle()
      }
    }
    window.addEventListener('keydown', onKeyDown)
    return () => {
      window.removeEventListener('keydown', onKeyDown)
    }
  }, [toggle])
}
