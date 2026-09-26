import { describe, expect, it } from 'vitest'

import { safeRedirectPath, signInPathFor } from './safe-redirect'

describe('safeRedirectPath', () => {
  it.each([
    ['/cases/42?tab=graph', '/cases/42?tab=graph'],
    [null, '/dashboard'],
    ['', '/dashboard'],
    ['https://evil.example', '/dashboard'],
    ['//evil.example', '/dashboard'],
    ['/\\evil.example', '/dashboard'],
    ['/sign-in', '/dashboard'],
  ])('%s -> %s', (next, expected) => {
    expect(safeRedirectPath(next)).toBe(expected)
  })

  it('builds the sign-in path with the current location as next', () => {
    expect(signInPathFor({ pathname: '/cases', search: '?q=1', hash: '#top' })).toBe(
      '/sign-in?next=%2Fcases%3Fq%3D1%23top',
    )
  })
})
