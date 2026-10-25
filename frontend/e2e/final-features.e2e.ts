import { expect, test, type Browser, type Page } from '@playwright/test'

import { investigate, signIn, signInAs } from './support.js'

/**
 * The final features against a production build on a scratch database: Quick Check on a phone,
 * Settings > Workspace and Security as an admin, and the printable report as a PDF.
 *   E2E_EMAIL / E2E_PASSWORD               an investigator
 *   E2E_ADMIN_EMAIL / E2E_ADMIN_PASSWORD   an admin of the same workspace
 * All messages are synthetic.
 */
const adminEmail = process.env.E2E_ADMIN_EMAIL ?? 'admin@vajranex.example'
const adminPassword = process.env.E2E_ADMIN_PASSWORD ?? ''
const JOB_SCAM =
  'Congratulations! Aapka selection ho gaya hai TechNova Solutions Pvt Ltd mein. Registration ' +
  'fee Rs 1,999 turant bhejo UPI hr.technova@okaxis pe aur WhatsApp karo +91 98765 43210.'

async function caseCount(page: Page): Promise<number> {
  return page.evaluate(async () => {
    const response = await fetch('/api/v1/cases?limit=200', { credentials: 'include' })
    return ((await response.json()) as { items: unknown[] }).items.length
  })
}

async function horizontalOverflow(page: Page): Promise<number> {
  // The e2e tsconfig has no DOM lib; this runs in the page.
  return page.evaluate(() => {
    const { document } = globalThis as unknown as {
      document: { documentElement: { scrollWidth: number; clientWidth: number } }
    }
    return document.documentElement.scrollWidth - document.documentElement.clientWidth
  })
}

test('Quick Check on a phone: an answer without a case, then Open as a case', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await signIn(page)
  const before = await caseCount(page)
  await page.goto('/quick-check')

  await page.getByRole('button', { name: 'Job offer (Hinglish)' }).click()
  const started = Date.now()
  await page.getByRole('button', { name: 'Check', exact: true }).click()
  const verdict = page.getByRole('region', { name: 'Verdict' })
  await expect(verdict).toBeVisible({ timeout: 30_000 })
  const seconds = (Date.now() - started) / 1000

  await expect(verdict).toContainText(/scam|Suspicious/)
  await expect(page.getByRole('region', { name: 'Why' })).toContainText('payment or fee')
  await expect(page.getByText('+91 98••• ••210')).toBeVisible()
  expect(await horizontalOverflow(page)).toBeLessThanOrEqual(0)
  expect(await caseCount(page)).toBe(before) // nothing was stored
  test.info().annotations.push({ type: 'quick-check-seconds', description: seconds.toFixed(1) })

  await page.getByRole('button', { name: 'Open as a case' }).click()
  await expect(page).toHaveURL(/\/cases\/[0-9a-f-]{36}$/)
  await expect(page.getByText(/^Investigation complete/)).toBeVisible({ timeout: 90_000 })
  expect(await caseCount(page)).toBe(before + 1)
})

async function adminPage(browser: Browser): Promise<Page> {
  const page = await (await browser.newContext()).newPage()
  await signInAs(page, adminEmail, adminPassword)
  return page
}

test('Settings: rename, members, audit log and a password change that signs out other sessions', async ({
  browser,
}) => {
  const page = await adminPage(browser)
  const other = await adminPage(browser)
  await page.goto('/settings?section=workspace')
  const members = page.getByRole('region', { name: 'Members' })
  await expect(members.getByRole('table')).toBeVisible()
  await expect(members).toContainText('(you)')
  await expect(page.getByText(/Email invitations are future scope/)).toBeVisible()

  const name = page.getByLabel('Name')
  const original = await name.inputValue()
  for (const next of [`${original} (e2e)`, original]) {
    await name.fill(next)
    await page.getByRole('button', { name: 'Save' }).click()
    await expect(page.getByText(`Workspace renamed to ${next}.`)).toBeVisible()
  }

  await page.goto('/settings?section=security')
  const log = page.getByRole('region', { name: 'Audit log' })
  await log.getByLabel('Filter by action').selectOption('update')
  await expect(log.getByRole('cell', { name: 'Updated' }).first()).toBeVisible()

  const temporary = `${adminPassword}-e2e-temp`
  for (const [current, next] of [
    [adminPassword, temporary],
    [temporary, adminPassword],
  ] as const) {
    await page.getByLabel('Current password').fill(current)
    await page.getByLabel('New password', { exact: true }).fill(next)
    await page.getByLabel('Confirm new password').fill(next)
    await page.getByRole('button', { name: 'Change password' }).click()
    await expect(
      page.getByText('Password changed. Your other sessions were signed out.'),
    ).toBeVisible()
    await page
      .getByText('Password changed. Your other sessions were signed out.')
      .waitFor({ state: 'hidden' })
  }
  const otherSession = await other.evaluate(async () => (await fetch('/api/v1/auth/me')).status)
  expect(otherSession).toBe(401) // the session opened before the change ended at once
  expect(await horizontalOverflow(page)).toBeLessThanOrEqual(0)
})

test('printable report: every section, A4 pages, nothing cut off', async ({ page }) => {
  await signIn(page)
  const caseUrl = await investigate(page, 'Print check: TechNova job offer', JOB_SCAM)
  await page.goto(`${caseUrl}?tab=report`)
  const download = page.getByRole('link', { name: 'Download PDF' })
  await expect(download).toHaveAttribute('href', /\/report\/print\?print=1$/)

  await page.emulateMedia({ media: 'print', colorScheme: 'light' })
  await page.goto(`${new URL(caseUrl).pathname}/report/print`)
  for (const title of [
    'Case summary and risk',
    'Narrative',
    'Fraud lifecycle',
    'Claims and evidence chains',
    'Identifiers',
    'Recommended actions',
    'Evidence',
    'Limitations',
  ]) {
    await expect(page.getByRole('heading', { level: 2, name: title, exact: true })).toBeVisible()
  }
  await expect(page.getByRole('button', { name: 'Print or save as PDF' })).toBeHidden()
  const cutOff = await page.evaluate(() => {
    const { document } = globalThis as unknown as {
      document: { querySelectorAll: (s: string) => { scrollWidth: number; clientWidth: number }[] }
    }
    return [...document.querySelectorAll('main, main table, main td')].filter(
      (el) => el.scrollWidth > el.clientWidth + 1,
    ).length
  })
  expect(cutOff).toBe(0)

  const pdf = await page.pdf({
    format: 'A4',
    path: '../.playwright-mcp/final-features/case-report.pdf',
  })
  const pages = pdf.toString('latin1').match(/\/Type\s*\/Page(?!s)/g) ?? []
  expect(pages.length).toBeGreaterThanOrEqual(2)
})
