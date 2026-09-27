import { defineConfig } from '@playwright/test'

/**
 * End-to-end tests against a running app (backend plus Vite). Start both first, against a
 * scratch database, then: `pnpm e2e`. Uses the installed Microsoft Edge (no browser download).
 *   E2E_BASE_URL   default http://localhost:5173
 *   E2E_EMAIL, E2E_PASSWORD   an investigator account in that database
 */
export default defineConfig({
  testDir: './e2e',
  testMatch: '**/*.e2e.ts',
  timeout: 120_000,
  expect: { timeout: 15_000 },
  workers: 1,
  reporter: 'list',
  use: {
    baseURL: process.env.E2E_BASE_URL ?? 'http://localhost:5173',
    channel: 'msedge',
    headless: true,
    viewport: { width: 1280, height: 800 },
  },
})
