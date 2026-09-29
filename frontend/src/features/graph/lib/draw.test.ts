import { describe, expect, it } from 'vitest'

import { labelAlpha, withAlpha } from './draw'

describe('graph drawing helpers', () => {
  it('fades labels in between zoom 1.2 and 2, later for dense graphs', () => {
    expect(labelAlpha(1, false)).toBe(0)
    expect(labelAlpha(1.6, false)).toBeCloseTo(0.5)
    expect(labelAlpha(3, false)).toBe(1)
    expect(labelAlpha(1.6, true)).toBe(0)
    expect(labelAlpha(3, true)).toBe(1)
    expect(labelAlpha(0.4, false, true)).toBe(1) // a small graph always shows its labels
  })

  it('adds alpha to hex colours and leaves other forms alone', () => {
    expect(withAlpha('#6366f1', 0.5)).toBe('rgba(99, 102, 241, 0.5)')
    expect(withAlpha('rgb(1 2 3)', 0.5)).toBe('rgb(1 2 3)')
  })
})
