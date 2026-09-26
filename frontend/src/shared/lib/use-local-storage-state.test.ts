import { act, renderHook } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { isBoolean, useLocalStorageState } from './use-local-storage-state'

const KEY = 'vajranex-test-flag'

afterEach(() => {
  window.localStorage.clear()
})

describe('useLocalStorageState', () => {
  it('starts from the fallback, then persists updates', () => {
    const { result, unmount } = renderHook(() => useLocalStorageState(KEY, true, isBoolean))
    expect(result.current[0]).toBe(true)

    act(() => {
      result.current[1](false)
    })
    unmount()

    const { result: reloaded } = renderHook(() => useLocalStorageState(KEY, true, isBoolean))
    expect(reloaded.current[0]).toBe(false)
  })

  it('ignores corrupt or wrongly typed values', () => {
    window.localStorage.setItem(KEY, '"yes"')
    expect(renderHook(() => useLocalStorageState(KEY, true, isBoolean)).result.current[0]).toBe(
      true,
    )

    window.localStorage.setItem(KEY, '{not json')
    expect(renderHook(() => useLocalStorageState(KEY, false, isBoolean)).result.current[0]).toBe(
      false,
    )
  })

  it('keeps working when storage throws', () => {
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {
      throw new Error('blocked')
    })
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      throw new Error('blocked')
    })
    const { result } = renderHook(() => useLocalStorageState(KEY, true, isBoolean))

    act(() => {
      result.current[1](false)
    })

    expect(result.current[0]).toBe(false)
  })
})
