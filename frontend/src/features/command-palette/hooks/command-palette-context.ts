import { createContext, useContext } from 'react'

export interface CommandPaletteState {
  open: boolean
  setOpen: (open: boolean) => void
}

export const CommandPaletteContext = createContext<CommandPaletteState | null>(null)

/** Open/close the global command palette. Must be used inside `CommandPaletteProvider`. */
export function useCommandPalette(): CommandPaletteState {
  const context = useContext(CommandPaletteContext)
  if (!context) {
    throw new Error('useCommandPalette must be used within a CommandPaletteProvider.')
  }
  return context
}
