import { expect, test } from '@playwright/test'

import { signIn } from '../support.js'

/** `just demo-check`: the demo case's printable report renders every section (E2E_CASE_ID). */
const caseId = process.env.E2E_CASE_ID ?? ''

const SECTIONS = [
  'Case summary and risk',
  'Fraud lifecycle',
  'Claims and evidence chains',
  'Identifiers',
  'Recommended actions',
  'Evidence',
  'Limitations',
]

test('printable report renders', async ({ page }) => {
  expect(caseId, 'E2E_CASE_ID').not.toBe('')
  await signIn(page)
  await page.emulateMedia({ media: 'print', colorScheme: 'light' })
  await page.goto(`/cases/${caseId}/report/print`)
  for (const title of SECTIONS) {
    await expect(page.getByRole('heading', { level: 2, name: title, exact: true })).toBeVisible()
  }
})
