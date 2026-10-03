import { expect, test } from '@playwright/test'

import { signIn } from './support'

/** QA-09: in a narrow window (sidebar open) wide tables scroll inside their card; the page never
 * scrolls sideways. */
test('no page-wide horizontal scroll at 900 px', async ({ page }) => {
  await page.setViewportSize({ width: 900, height: 800 })
  await signIn(page)
  for (const path of ['/dashboard', '/cases', '/watchlist', '/campaigns', '/settings']) {
    await page.goto(path)
    await page.waitForLoadState('networkidle')
    const overflow = await page.evaluate(() => {
      const root = document.documentElement
      return root.scrollWidth - root.clientWidth
    })
    expect(overflow, path).toBeLessThanOrEqual(0)
  }
})
