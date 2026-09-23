import { useCallback, useMemo, useState, type ReactNode } from 'react'

import { CommandPaletteContext } from '../hooks/command-palette-context'
import { useCommandPaletteHotkey } from '../hooks/use-command-palette-hotkey'
import { CommandPalette } from './command-palette'

/** Owns palette open state, registers the hotkey and renders the dialog once for the app. */
export function CommandPaletteProvider({ children }: { children: ReactNode }) {
  const [open, setOpen] = useState(false)
  const toggle = useCallback(() => {
    setOpen((current) => !current)
  }, [])
  useCommandPaletteHotkey(toggle)

  const value = useMemo(() => ({ open, setOpen }), [open])

  return (
    <CommandPaletteContext value={value}>
      {children}
      <CommandPalette open={open} onOpenChange={setOpen} />
    </CommandPaletteContext>
  )
}
