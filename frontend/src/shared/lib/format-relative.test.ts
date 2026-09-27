import { describe, expect, it } from 'vitest'

import { formatRelative } from './format-relative'

const NOW = Date.parse('2026-09-27T12:00:00Z')

describe('formatRelative', () => {
  it.each([
    ['2026-09-27T11:59:50Z', 'just now'],
    ['2026-09-27T11:48:00Z', '12 minutes ago'],
    ['2026-09-27T09:00:00Z', '3 hours ago'],
    ['2026-09-26T12:00:00Z', 'yesterday'],
    ['2026-06-27T12:00:00Z', '3 months ago'],
  ])('formats %s as %s', (iso, expected) => {
    expect(formatRelative(iso, NOW)).toBe(expected)
  })
})
