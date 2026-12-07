import { readFileSync } from 'node:fs'

import { expect, test, type Locator, type Page } from '@playwright/test'

/**
 * The backup demo video (`just demo-video`): docs/DEMO_SCRIPT.md walked at a human pace, 1440x900,
 * dark theme, with a visible cursor. DEMO_VIDEO_CUT=short keeps the highlights (about 2 minutes).
 * Runs against `just demo`; the live SBI step adds one case to the demo database.
 */
const email = process.env.E2E_EMAIL ?? 'investigator@vajranex.example'
const password = process.env.E2E_PASSWORD ?? ''
const short = process.env.DEMO_VIDEO_CUT === 'short'
const SIZE = { width: 1440, height: 900 }
const SBI_SMS = readFileSync(
  new URL('../../../backend/tests/golden/phishing_link_case/message.txt', import.meta.url),
  'utf-8',
).trim()
const messages = JSON.parse(
  readFileSync(new URL('../../../backend/eval/data/messages.json', import.meta.url), 'utf-8'),
) as { id: string; text: string }[]
const HINDI_SMS = messages.find((m) => m.id === 's-ele-05')?.text ?? ''

test.use({ viewport: SIZE, colorScheme: 'dark', video: { mode: 'on', size: SIZE } })

/** A dot that follows the mouse: headless video has no cursor of its own. */
const CURSOR = `
  addEventListener('DOMContentLoaded', () => {
    const dot = document.createElement('div')
    dot.style.cssText = 'position:fixed;z-index:2147483647;pointer-events:none;width:18px;' +
      'height:18px;margin:-9px 0 0 -9px;border-radius:50%;background:rgba(255,255,255,.85);' +
      'box-shadow:0 0 0 2px rgba(0,0,0,.55);transition:transform .12s;left:-40px;top:-40px'
    document.body.appendChild(dot)
    addEventListener('mousemove', (e) => { dot.style.left = e.clientX + 'px'; dot.style.top = e.clientY + 'px' }, true)
    addEventListener('mousedown', () => { dot.style.transform = 'scale(.7)' }, true)
    addEventListener('mouseup', () => { dot.style.transform = 'scale(1)' }, true)
  })
  localStorage.setItem('vajranex-theme', 'dark')
`

/** Seconds on a screen; the short cut halves every pause. */
async function pause(page: Page, seconds: number) {
  await page.waitForTimeout(seconds * (short ? 500 : 1000))
}

async function moveTo(page: Page, target: Locator) {
  await target.scrollIntoViewIfNeeded()
  const box = await target.boundingBox()
  if (!box) throw new Error('target not visible')
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2, { steps: 25 })
  await page.waitForTimeout(300)
}

async function click(page: Page, target: Locator) {
  await moveTo(page, target)
  await target.click()
}

/** Scroll the page (or the main scroll area) down by `pixels` and back, smoothly. */
async function scrollThrough(page: Page, pixels: number, seconds = 4) {
  const steps = 40
  for (const direction of [1, -1]) {
    for (let i = 0; i < steps; i++) {
      await page.mouse.wheel(0, (direction * pixels) / steps)
      await page.waitForTimeout((seconds * (short ? 500 : 1000)) / 2 / steps)
    }
    if (direction === 1) await pause(page, 1.5)
  }
}

async function nav(page: Page, name: string) {
  await click(page, page.getByRole('navigation').getByRole('link', { name, exact: true }).first())
  await pause(page, 1)
}

async function openCase(page: Page, title: string) {
  await nav(page, 'Cases')
  await click(page, page.getByRole('link', { name: title }).first())
  await expect(page).toHaveURL(/\/cases\/[0-9a-f-]{36}/)
}

async function tab(page: Page, name: string) {
  await click(page, page.getByRole('link', { name, exact: true }).first())
  await pause(page, 2)
}

test('demo walkthrough', async ({ page }) => {
  await page.addInitScript(CURSOR)

  // 1. Sign-in with the evidence globe.
  await page.goto('/sign-in')
  await pause(page, short ? 4 : 8)
  await click(page, page.getByLabel('Email'))
  await page.keyboard.type(email, { delay: short ? 20 : 45 })
  await click(page, page.getByLabel('Password', { exact: true }))
  await page.keyboard.type(password, { delay: short ? 20 : 45 })
  await click(page, page.getByRole('button', { name: 'Sign in' }))
  await expect(page).toHaveURL(/\/dashboard/)

  // 2. Dashboard: three weeks of cases, risk and stage, reused identifiers.
  await pause(page, 4)
  await scrollThrough(page, 900, 8)

  // 3. Quick Check on a Hindi SMS.
  if (!short) {
    await nav(page, 'Quick Check')
    await click(page, page.getByLabel('Message or link'))
    await page.getByLabel('Message or link').fill(HINDI_SMS)
    await pause(page, 2)
    await click(page, page.getByRole('button', { name: 'Check', exact: true }))
    await expect(page.getByRole('region', { name: 'Verdict' })).toBeVisible({ timeout: 30_000 })
    await pause(page, 4)
    await scrollThrough(page, 700, 6)
  }

  // 4. The SBI case live: the pipeline runs step by step.
  await nav(page, 'Cases')
  await click(page, page.getByRole('link', { name: 'New case' }).first())
  await click(page, page.getByLabel('Case title'))
  await page.keyboard.type('SBI YONO KYC SMS (live)', { delay: short ? 15 : 35 })
  await click(page, page.getByLabel('Evidence text'))
  await page.getByLabel('Evidence text').fill(SBI_SMS)
  await pause(page, 2)
  await click(page, page.getByRole('button', { name: 'Run investigation' }))
  await expect(page.getByText(/^Investigation complete/)).toBeVisible({ timeout: 90_000 })
  await pause(page, 4)
  await scrollThrough(page, 800, 8)

  // 5. Claims and the evidence chain down to the SHA-256.
  await tab(page, 'Claims')
  const firstClaim = page
    .getByRole('list', { name: /claims$/ })
    .first()
    .getByRole('button')
    .first()
  await click(page, firstClaim)
  await expect(page.getByRole('region', { name: 'Claim detail' })).toBeVisible()
  await moveTo(page, page.getByText(/^SHA-256 /).first())
  await pause(page, 4)
  if (!short) {
    await tab(page, 'Evidence')
    await moveTo(page, page.getByText(/^SHA-256 /).first())
    await pause(page, 3)
  }

  // 6. The TechNova graph and campaign.
  await openCase(page, 'TechNova security deposit')
  await tab(page, 'Graph')
  await pause(page, 5)
  if (!short) {
    await click(page, page.getByRole('combobox', { name: 'Search nodes' }))
    await page.keyboard.type('98', { delay: 120 })
    await page.keyboard.press('Enter')
    await expect(page.getByRole('complementary', { name: 'Node details' })).toBeVisible()
    await pause(page, 5)
  }
  await nav(page, 'Campaigns')
  const campaign = page
    .getByRole('article')
    .filter({ hasText: /TechNova/ })
    .first()
  await moveTo(page, campaign)
  await pause(page, 3)
  await click(page, campaign.getByRole('heading').first())
  await pause(page, 6)

  // 7. The watchlist and the bell.
  await nav(page, 'Watchlist')
  await pause(page, 4)
  await click(page, page.getByRole('button', { name: /Notifications, \d+ unread/ }))
  await expect(page.getByRole('menuitem', { name: /Watchlist match/ }).first()).toBeVisible()
  await pause(page, 4)
  await page.keyboard.press('Escape')

  // 8. A genuine interview invite stays Low.
  if (!short) {
    await openCase(page, 'Infoplus interview invite')
    await pause(page, 6)
  }

  // 9. Evaluation results.
  await nav(page, 'Settings')
  await click(page, page.getByRole('link', { name: 'Evaluation', exact: true }))
  await pause(page, 3)
  await scrollThrough(page, 1400, 10)

  // 10. The printable report of the SBI case.
  await openCase(page, 'SBI YONO KYC SMS with lookalike link')
  await page.goto(`${new URL(page.url()).pathname}/report/print`)
  await expect(page.getByRole('heading', { level: 2, name: 'Fraud lifecycle' })).toBeVisible()
  await pause(page, 3)
  await scrollThrough(page, 2400, 12)
  await pause(page, 2)
})
