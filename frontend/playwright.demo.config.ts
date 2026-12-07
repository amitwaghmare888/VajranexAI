import { defineConfig } from '@playwright/test'

/**
 * Browser runs against the demo (`just demo`, demo database), kept apart from `pnpm e2e`:
 *   print.demo.ts        the printable report check, run by `just demo-check`
 *   walkthrough.demo.ts  the backup demo videos, run by `just demo-video`
 * Variables: E2E_BASE_URL (default http://localhost:5173), E2E_EMAIL and E2E_PASSWORD (the demo
 * investigator), E2E_CASE_ID (print check), DEMO_VIDEO_CUT (walkthrough: full or short).
 */
export default defineConfig({
  testDir: './e2e/demo',
  testMatch: '*.demo.ts',
  timeout: 20 * 60_000,
  expect: { timeout: 20_000 },
  workers: 1,
  reporter: 'list',
  outputDir: 'test-results/demo',
  use: {
    baseURL: process.env.E2E_BASE_URL ?? 'http://localhost:5173',
    channel: 'msedge',
    headless: true,
    viewport: { width: 1280, height: 800 },
  },
})
