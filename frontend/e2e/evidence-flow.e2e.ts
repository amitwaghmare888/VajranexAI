import { expect, test, type Page } from '@playwright/test'

/**
 * Sprint 2 flow on the golden WhatsApp job scam: three files (chat export, offer-letter PDF,
 * payment screenshot) uploaded on New case, the investigation, then the Overview, Evidence,
 * Timeline, Claims and Report tabs, a simulated SIM swap, Settings > Integrations and the
 * Dashboard with data. Needs a running app against a scratch database (see
 * playwright.config.ts). E2E_SCREENSHOTS saves 1280px dark and light screenshots.
 */
const golden = new URL('../../backend/tests/golden/whatsapp_job_scam/', import.meta.url)
const files = ['chat.txt', 'offer_letter.pdf', 'payment_screenshot.png'].map((name) =>
  new URL(name, golden).pathname.replace(/^\/([A-Za-z]:)/, '$1'),
)
const email = process.env.E2E_EMAIL ?? 'admin@vajranex.example'
const password = process.env.E2E_PASSWORD ?? ''
const shotDir = process.env.E2E_SCREENSHOTS
const themes = ['dark', 'light'] as const

async function signIn(page: Page) {
  await page.goto('/sign-in')
  await page.getByLabel('Email').fill(email)
  await page.getByLabel('Password', { exact: true }).fill(password)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page).toHaveURL(/\/dashboard/)
}

async function shots(page: Page, name: string) {
  if (!shotDir) return
  for (const theme of themes) {
    await page.evaluate((value) => {
      localStorage.setItem('vajranex-theme', value)
    }, theme)
    await page.reload()
    await page.waitForLoadState('networkidle')
    await page.screenshot({ path: `${shotDir}/${name}-1280-${theme}.png`, fullPage: true })
  }
}

test('evidence files: upload, investigate, claims, SIM swap and settings', async ({ page }) => {
  const errors: string[] = []
  page.on('console', (entry) => {
    if (entry.type() === 'error') errors.push(entry.text())
  })

  await signIn(page)
  await expect(page.getByRole('region', { name: 'Open cases' })).toBeVisible()

  // The queue lives in the page, so each theme gets its own filled form (last one is used).
  for (const theme of shotDir ? themes : (['dark'] as const)) {
    await page.evaluate((value) => {
      localStorage.setItem('vajranex-theme', value)
    }, theme)
    await page.goto('/cases/new')
    await page.getByLabel('Case title').fill('WhatsApp job scam: TechNova offer and fee')
    await page.getByLabel('Choose evidence files').setInputFiles(files)
    const queue = page.getByRole('list', { name: 'Files' })
    await expect(queue.getByText('Hashed')).toHaveCount(3)
    await expect(queue.getByText('WhatsApp export')).toBeVisible()
    if (shotDir) {
      await page.screenshot({ path: `${shotDir}/new-case-1280-${theme}.png`, fullPage: true })
    }
  }
  await page.getByRole('button', { name: 'Run investigation' }).click()

  await expect(page).toHaveURL(/\/cases\/[0-9a-f-]{36}$/)
  await expect(page.getByText(/^Investigation complete/)).toBeVisible({ timeout: 90_000 })
  await expect(page.getByText('Message requests a payment or fee').first()).toBeVisible()
  await expect(page.getByText(/^Current stage: .+ · confidence/)).toBeVisible()
  await shots(page, 'case-overview')

  await page.getByRole('link', { name: /^Evidence/ }).click()
  const evidence = page.getByRole('list', { name: 'Evidence items' })
  await expect(evidence.getByRole('listitem')).toHaveCount(3)
  await expect(evidence.getByText(/messages/)).toBeVisible()

  await page.getByRole('link', { name: 'Timeline' }).click()
  await expect(page.getByText(/registration fee Rs 1999 turant bhejo/).first()).toBeVisible()
  await shots(page, 'timeline')

  await page.getByRole('link', { name: /^Claims/ }).click()
  const chain = page.getByRole('list', { name: 'Corroboration chain' })
  await expect(chain.getByRole('listitem').first()).toBeVisible()
  await expect(chain.locator('mark').first()).toBeVisible()
  await expect(chain.getByText(/^SHA-256 /).first()).toBeVisible()
  await shots(page, 'claims')

  await page.getByRole('link', { name: 'Report' }).click()
  await expect(page.getByRole('heading', { name: 'Summary' })).toBeVisible()

  await page.getByRole('link', { name: /^Evidence/ }).click()
  await page.getByLabel("Victim's phone number").fill('+91 98123 45678')
  await page.getByRole('button', { name: 'Simulate SIM swap events' }).click()
  await expect(evidence.getByText('Simulated', { exact: true })).toHaveCount(4)
  await shots(page, 'evidence')

  await page.goto('/settings?section=integrations')
  const sources = page.getByRole('list', { name: 'Threat intelligence sources' })
  await expect(sources.getByRole('listitem')).toHaveCount(6)
  await expect(page.getByText(/never shown here/)).toBeVisible()
  await shots(page, 'settings-integrations')

  await page.goto('/dashboard')
  await expect(page.getByRole('region', { name: 'Open cases' })).toBeVisible()
  await shots(page, 'dashboard')

  expect(errors).toEqual([])
})
