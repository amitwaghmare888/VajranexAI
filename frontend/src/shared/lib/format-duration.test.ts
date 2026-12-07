import { describe, expect, it } from 'vitest'

import { formatDuration } from './format-duration'

describe('formatDuration', () => {
  it.each([
    [0, '0 ms'],
    [850, '850 ms'],
    [999, '999 ms'],
    [1000, '1.0 s'],
    [19_812, '19.8 s'],
    [59_999, '59.9 s'],
    [60_000, '1 m'],
    [72_000, '1 m 12 s'],
    [-1, 'Unknown'],
  ])('formats %d ms as %s', (ms, expected) => {
    expect(formatDuration(ms)).toBe(expected)
  })
})
