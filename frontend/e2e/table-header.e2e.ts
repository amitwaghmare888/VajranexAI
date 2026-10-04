import { expect, test, type Page } from '@playwright/test'

import { signIn } from './support.js'

/**
 * Table headers sit at the top of their card with no row above them, at the top of the page
 * and scrolled partway, in a wide and a narrow window (the cases header once sat 48px down inside
 * its card, below the first row). Seeds enough cases and watchlist entries through the API to
 * scroll. All values are synthetic.
 */
const MIN_ROWS = 14

async function api(page: Page, method: string, path: string, body?: unknown) {
  const csrf = await page.request.get('/api/v1/auth/csrf')
  const { csrf_token: token } = (await csrf.json()) as { csrf_token: string }
  return page.request.fetch(path, {
    method,
    headers: { 'X-CSRF-Token': token },
    ...(body === undefined ? {} : { data: body }),
  })
}

async function seed(page: Page) {
  const cases = (await (await page.request.get('/api/v1/cases?limit=100')).json()) as {
    items: unknown[]
  }
  for (let i = cases.items.length; i < MIN_ROWS; i++) {
    await api(page, 'POST', '/api/v1/cases', { title: `Header check case ${String(i + 1)}` })
  }
  const listed = (await (await page.request.get('/api/v1/watchlist')).json()) as {
    items: unknown[]
  }
  for (let i = listed.items.length; i < MIN_ROWS; i++) {
    const value = `+91 9${String(810000000 + i)}`
    await api(page, 'POST', '/api/v1/watchlist', {
      type: 'Phone',
      value,
      status: 'suspicious',
      note: 'Header check',
    })
  }
}

/** Header offset from the card top, and how many rows have text above the header's bottom. */
async function measure(page: Page) {
  return page.evaluate(() => {
    const { document } = globalThis as unknown as {
      document: { querySelector: (s: string) => HeaderTable | null }
    }
    interface Box {
      top: number
      bottom: number
    }
    interface El {
      getBoundingClientRect: () => Box
    }
    interface HeaderTable extends El {
      parentElement: El
      querySelector: (s: string) => El
      querySelectorAll: (s: string) => Iterable<El>
    }
    const table = document.querySelector('main table')
    if (!table) throw new Error('no table')
    const head = table.querySelector('thead').getBoundingClientRect()
    const card = table.parentElement.getBoundingClientRect()
    const above = [...table.querySelectorAll('tbody td')].filter((cell) => {
      const box = cell.getBoundingClientRect()
      return box.top < head.bottom - 0.5 && box.bottom > card.top
    }).length
    return { offset: head.top - card.top, above }
  })
}

for (const width of [1440, 900]) {
  test(`table headers sit at the card top at ${String(width)} px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 800 })
    await signIn(page)
    await seed(page)
    for (const path of ['/cases', '/watchlist']) {
      await page.goto(path)
      await expect(page.locator('main tbody tr').nth(MIN_ROWS - 1)).toBeVisible()
      for (const scroll of [0, 300]) {
        await page.evaluate((y) => {
          ;(globalThis as unknown as { scrollTo: (x: number, y: number) => void }).scrollTo(0, y)
        }, scroll)
        await page.waitForTimeout(200)
        const { offset, above } = await measure(page)
        // The card's 1px border is the only gap allowed.
        expect(offset, `${path} at ${String(scroll)}px`).toBeLessThanOrEqual(1.5)
        expect(above, `${path} at ${String(scroll)}px`).toBe(0)
      }
    }
  })
}
