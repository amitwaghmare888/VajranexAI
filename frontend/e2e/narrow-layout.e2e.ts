import { expect, test } from '@playwright/test'

import { signIn } from './support.js'

/** QA-09: in a narrow window (sidebar open) wide tables scroll inside their card; the page never
 * scrolls sideways. */
test('no page-wide horizontal scroll at 900 px', async ({ page }) => {
  await page.setViewportSize({ width: 900, height: 800 })
  await signIn(page)
  for (const path of ['/dashboard', '/cases', '/watchlist', '/campaigns', '/settings']) {
    await page.goto(path)
    await page.waitForLoadState('networkidle')
    // The e2e tsconfig has no DOM lib; this runs in the page.
    const overflow = await page.evaluate(() => {
      const { document } = globalThis as unknown as {
        document: { documentElement: { scrollWidth: number; clientWidth: number } }
      }
      return document.documentElement.scrollWidth - document.documentElement.clientWidth
    })
    expect(overflow, path).toBeLessThanOrEqual(0)
  }
})
