import { readFileSync } from 'node:fs'

import { expect, test, type Page } from '@playwright/test'

const message = readFileSync(
  new URL('../../backend/tests/golden/fake_job_hinglish/message.txt', import.meta.url),
  'utf-8',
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

async function setTheme(page: Page, theme: (typeof themes)[number]) {
  await page.evaluate((value) => {
    localStorage.setItem('vajranex-theme', value)
  }, theme)
  await page.reload()
}

async function shot(page: Page, name: string) {
  if (shotDir) await page.screenshot({ path: `${shotDir}/${name}.png` })
}

test('golden case: create, investigate live, see claims, stage and report', async ({ page }) => {
  const errors: string[] = []
  page.on('console', (entry) => {
    if (entry.type() === 'error') errors.push(entry.text())
  })

  await signIn(page)
  await page.goto('/cases/new')
  await page.getByLabel('Case title').fill('Golden: fake job offer via WhatsApp (Hinglish)')
  await page.getByLabel('Evidence text').fill(message)
  for (const theme of themes) {
    await setTheme(page, theme)
    await page.getByLabel('Case title').fill('Golden: fake job offer via WhatsApp (Hinglish)')
    await page.getByLabel('Evidence text').fill(message)
    await shot(page, `new-case-1280-${theme}`)
  }
  await page.getByRole('button', { name: 'Run investigation' }).click()

  await expect(page).toHaveURL(/\/cases\/[0-9a-f-]{36}$/)
  await expect(page.getByText('Investigation complete')).toBeVisible({ timeout: 90_000 })
  await expect(
    page.getByText('Message shows coordinated scam indicators', { exact: true }),
  ).toBeVisible()
  // Exact stage values are pinned by the offline backend golden test; with a live LLM the
  // extra evidence may move them, so here the UI only has to show a stage and a prediction.
  await expect(page.getByText(/^Current stage: .+ · confidence/)).toBeVisible()
  await expect(page.getByLabel('Predicted next stage')).toContainText('An assessment based on')
  await expect(page.getByText('hr.technova@okaxis')).toBeVisible()
  for (const theme of themes) {
    await setTheme(page, theme)
    await expect(
      page.getByText('Message shows coordinated scam indicators', { exact: true }),
    ).toBeVisible()
    await shot(page, `case-overview-1280-${theme}`)
  }

  await page.getByRole('link', { name: 'Report' }).click()
  await expect(page.getByRole('heading', { name: 'Recommended actions' })).toBeVisible()
  await expect(page.getByText('Lost money? Call 1930 immediately.')).toBeVisible()
  await shot(page, 'case-report-1280-light')

  await page.goto('/cases')
  await expect(page.getByRole('link', { name: /Golden: fake job offer/ }).first()).toBeVisible()
  for (const theme of themes) {
    await setTheme(page, theme)
    await expect(page.getByRole('table')).toBeVisible()
    await shot(page, `cases-list-1280-${theme}`)
  }

  expect(errors).toEqual([])
})
