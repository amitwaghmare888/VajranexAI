import { useCallback, useMemo, useState } from 'react'

/** The nodes the user pinned, shared by the canvas (Shift+drag, double-click) and the inspector. */
export interface Pins {
  pinned: ReadonlySet<string>
  setPin: (key: string, pinned: boolean) => void
}

export function usePins(): Pins {
  const [pinned, setPinned] = useState<ReadonlySet<string>>(() => new Set())
  const setPin = useCallback((key: string, on: boolean) => {
    setPinned((current) => {
      if (current.has(key) === on) return current
      const next = new Set(current)
      if (on) next.add(key)
      else next.delete(key)
      return next
    })
  }, [])
  return useMemo(() => ({ pinned, setPin }), [pinned, setPin])
}
