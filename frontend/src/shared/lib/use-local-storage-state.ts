import { useCallback, useState } from 'react'

function read<T>(key: string, fallback: T, isValid: (value: unknown) => value is T): T {
  try {
    const raw = window.localStorage.getItem(key)
    if (raw === null) return fallback
    const parsed: unknown = JSON.parse(raw)
    return isValid(parsed) ? parsed : fallback
  } catch {
    return fallback // storage blocked (private mode) or corrupt value
  }
}

/**
 * `useState` that survives reloads, for per-browser UI preferences only (sidebar state,
 * remembered tabs). Never use it for data that must be shared or must persist reliably.
 *
 * @param key localStorage key (prefix with `vajranex-`).
 * @param fallback Value when nothing valid is stored or storage is unavailable.
 * @param isValid Type guard for the stored JSON; invalid values fall back.
 */
export function useLocalStorageState<T>(
  key: string,
  fallback: T,
  isValid: (value: unknown) => value is T,
): [T, (value: T) => void] {
  const [value, setValue] = useState<T>(() => read(key, fallback, isValid))

  const update = useCallback(
    (next: T) => {
      setValue(next)
      try {
        window.localStorage.setItem(key, JSON.stringify(next))
      } catch {
        // Non-critical: the preference simply resets next visit.
      }
    },
    [key],
  )

  return [value, update]
}

export const isBoolean = (value: unknown): value is boolean => typeof value === 'boolean'
