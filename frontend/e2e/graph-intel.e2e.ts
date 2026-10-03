import { expect, test, type Page } from '@playwright/test'

import { bigGraph, framesPerSecond, investigate, signIn } from './support.js'

/**
 * Sprint 3A flow: two cases sharing a phone and a domain, the case Graph tab (drag a node, hover
 * highlight, search and jump, Local/Global, List view), the entity profile, Add to watchlist, a
 * third case with that phone (watchlist claim and notification) and the campaign. A second test
 * measures the graph's frame rate on a generated 2,000-node workspace graph. Needs a running app
 * against a scratch database (see playwright.config.ts); E2E_SCREENSHOTS saves 1280px dark and
 * light screenshots of the new screens. All messages and identifiers are synthetic.
 */
const shotDir = process.env.E2E_SCREENSHOTS
const themes = ['dark', 'light'] as const
const GRAPH_SETTLE_MS = 16_000 // cooldown (15 s) plus the fit animation

const MESSAGES = [
  'Congratulations! You are selected for Data Entry Executive at TechNova Solutions Pvt Ltd. ' +
    'Pay the registration fee Rs 1999 today to confirm joining. Call HR on +91 98765 43210 ' +
    'or apply at technova-careers.in',
  'TechNova Solutions Pvt Ltd HR: your joining is pending. Transfer the refundable ' +
    'registration fee of Rs 1999 now. WhatsApp +91 98765 43210 and fill the form on ' +
    'technova-careers.in',
  'Urgent from TechNova HR: send the security deposit Rs 2500 before 6 pm to receive your ' +
    'joining kit. Confirm on WhatsApp +91 98765 43210.',
]

async function shots(page: Page, name: string, settle = 0) {
  if (!shotDir) return
  for (const theme of themes) {
    await page.evaluate((value) => {
      localStorage.setItem('vajranex-theme', value)
    }, theme)
    await page.reload()
    await page.waitForLoadState('networkidle')
    if (settle) await page.waitForTimeout(settle)
    await page.screenshot({ path: `${shotDir}/${name}-1280-${theme}.png`, fullPage: true })
  }
}

async function canvasShot(page: Page): Promise<Buffer> {
  return page.locator('canvas').first().screenshot()
}

test('graph, entity profile, watchlist, notification and campaign', async ({ page }) => {
  test.setTimeout(300_000)
  const errors: string[] = []
  page.on('console', (entry) => {
    if (entry.type() === 'error') errors.push(entry.text())
  })
  await signIn(page)

  await investigate(page, 'TechNova data entry offer', MESSAGES[0] ?? '')
  const second = await investigate(page, 'TechNova joining fee', MESSAGES[1] ?? '')

  // Case Graph tab: search and jump centres the phone node and selects it.
  await page.goto(`${second}?tab=graph`)
  const canvas = page.locator('canvas').first()
  await expect(canvas).toBeVisible()
  await page.getByRole('combobox', { name: 'Search nodes' }).fill('98')
  await page.keyboard.press('Enter')
  const inspector = page.getByRole('complementary', { name: 'Node details' })
  await expect(inspector.getByText('Appears in 2 cases')).toBeVisible()
  await expect(inspector.getByText(/SHA-256 [0-9a-f]{8}…[0-9a-f]{8}/).first()).toBeVisible()
  await page.waitForTimeout(600) // the jump animation (400 ms)

  // Hover highlight changes what is drawn; dragging the node moves it and the rest reacts.
  const box = await canvas.boundingBox()
  if (!box) throw new Error('no canvas')
  const centre = { x: box.x + box.width / 2, y: box.y + box.height / 2 }
  await page.mouse.move(box.x + 5, box.y + box.height - 5)
  await page.waitForTimeout(300)
  const idle = await canvasShot(page)
  await page.mouse.move(centre.x, centre.y)
  await page.waitForTimeout(300)
  expect((await canvasShot(page)).equals(idle)).toBe(false)
  await page.mouse.down()
  await page.mouse.move(centre.x + 90, centre.y + 40, { steps: 12 })
  await page.mouse.up()
  await page.waitForTimeout(500)
  await expect(inspector.getByText('Appears in 2 cases')).toBeVisible()

  // Local/Global and the List view.
  await page.getByRole('radio', { name: 'Global' }).click()
  await expect(page.getByRole('switch', { name: 'Cross-case links' })).toHaveCount(0)
  await page.getByRole('radio', { name: 'Local' }).click()
  await expect(page.getByRole('switch', { name: 'Cross-case links' })).toBeVisible()
  await page.getByRole('radio', { name: 'List' }).click()
  await expect(page.getByRole('table', { name: /^Nodes · \d+/ })).toBeVisible()
  await page.getByRole('radio', { name: 'Graph' }).click()
  await expect(canvas).toBeVisible()
  await shots(page, 'case-graph', GRAPH_SETTLE_MS)

  // Global Graph page.
  await page.goto('/graph')
  await expect(page.getByRole('heading', { level: 1, name: 'Graph' })).toBeVisible()
  await expect(page.locator('canvas').first()).toBeVisible()
  await shots(page, 'global-graph', GRAPH_SETTLE_MS)

  // Entity profile, then Add to watchlist.
  await page.goto(`${second}?tab=graph`)
  await page.getByRole('combobox', { name: 'Search nodes' }).fill('98')
  await page.keyboard.press('Enter')
  await page.getByRole('link', { name: 'Open entity profile' }).click()
  await expect(page).toHaveURL(/\/entities\/Phone/)
  await expect(page.getByRole('heading', { level: 1, name: '+91 98••• ••210' })).toBeVisible()
  await expect(page.getByRole('region', { name: 'Cases · 2' })).toBeVisible()
  await page.getByRole('button', { name: 'Add to watchlist' }).click()
  const dialog = page.getByRole('dialog', { name: 'Add to watchlist' })
  await dialog.getByLabel('Note').fill('TechNova fake HR number')
  await dialog.getByRole('button', { name: 'Add to watchlist' }).click()
  await expect(page.getByRole('button', { name: 'Edit watchlist entry' })).toBeVisible()
  await shots(page, 'entity-profile', GRAPH_SETTLE_MS)

  // A third case with the watchlisted phone: watchlist claim and a notification.
  const third = await investigate(page, 'TechNova security deposit', MESSAGES[2] ?? '')
  await page.goto(`${third}?tab=claims`)
  await expect(page.getByText(/is on the watchlist as malicious/).first()).toBeVisible()
  const bell = page.getByRole('button', { name: /Notifications, \d+ unread/ })
  await expect(bell).toBeVisible()
  await bell.click()
  await expect(page.getByRole('menuitem', { name: /Watchlist match: Phone/ })).toBeVisible()
  await page.keyboard.press('Escape')

  await page.goto('/watchlist')
  await expect(page.getByText('TechNova fake HR number')).toBeVisible()
  await shots(page, 'watchlist')

  // The campaign: the three cases share the phone.
  await page.goto('/campaigns')
  const campaign = page.getByRole('article').filter({ hasText: /3 cases/ })
  await expect(campaign).toBeVisible()
  await expect(campaign.getByRole('heading', { name: /TechNova/ })).toBeVisible()
  await shots(page, 'campaigns', GRAPH_SETTLE_MS)

  expect(errors).toEqual([])
})

test('graph frame rate with 2,000 nodes', async ({ page }) => {
  const graph = bigGraph(2000)
  await page.route('**/api/v1/graph', (route) => route.fulfill({ json: graph }))
  await signIn(page)
  await page.goto('/graph')
  const canvas = page.locator('canvas').first()
  await expect(canvas).toBeVisible()

  const settling = await framesPerSecond(page, 4000)
  await page.waitForTimeout(6000) // the simulation cools and stops
  const idle = await framesPerSecond(page, 2000)
  const box = await canvas.boundingBox()
  if (!box) throw new Error('no canvas')
  await page.mouse.move(box.x + 20, box.y + box.height - 20)
  await page.mouse.down()
  const panning = framesPerSecond(page, 3000)
  for (let i = 0; i < 30; i++)
    await page.mouse.move(box.x + 20 + i * 8, box.y + box.height - 20 - i * 4)
  await page.mouse.up()
  const pan = await panning

  console.log(
    `FPS with 2,000 nodes and ${String(graph.edges.length)} edges: settling ${settling.toFixed(1)}, ` +
      `idle ${idle.toFixed(1)}, panning ${pan.toFixed(1)}`,
  )
  expect(settling).toBeGreaterThan(20)
})
