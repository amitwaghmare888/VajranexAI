import { expect, type Page } from '@playwright/test'

/** Helpers shared by the graph end-to-end tests. All messages and identifiers are synthetic. */
const email = process.env.E2E_EMAIL ?? 'investigator@vajranex.example'
const password = process.env.E2E_PASSWORD ?? ''

export async function signIn(page: Page) {
  await page.goto('/sign-in')
  await page.getByLabel('Email').fill(email)
  await page.getByLabel('Password', { exact: true }).fill(password)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page).toHaveURL(/\/dashboard/)
}

/** Create a case from pasted text, run it and return the case URL. */
export async function investigate(page: Page, title: string, text: string): Promise<string> {
  await page.goto('/cases/new')
  await page.getByLabel('Case title').fill(title)
  await page.getByLabel('Evidence text').fill(text)
  await page.getByRole('button', { name: 'Run investigation' }).click()
  await expect(page).toHaveURL(/\/cases\/[0-9a-f-]{36}$/)
  await expect(page.getByText(/^Investigation complete/)).toBeVisible({ timeout: 90_000 })
  return page.url()
}

/** A drawn node: position in canvas pixels and whether it is fixed (see `useProbe`). */
export interface ProbeNode {
  id: string
  type: string
  x: number
  y: number
  pinned: boolean
}

export async function graphNodes(page: Page): Promise<ProbeNode[]> {
  return page.evaluate(
    () => (globalThis as unknown as { __graphProbe?: () => ProbeNode[] }).__graphProbe?.() ?? [],
  )
}

/**
 * Wait until no node moved more than half a pixel in 500 ms (the simulation has stopped) and
 * return how long that took. Throws after `timeoutMs`.
 */
export async function waitSettled(page: Page, timeoutMs: number): Promise<number> {
  const start = Date.now()
  let last = await graphNodes(page)
  while (Date.now() - start < timeoutMs) {
    await page.waitForTimeout(500)
    const now = await graphNodes(page)
    const moved = now.some((node, i) => {
      const before = last[i]
      return !before || Math.hypot(node.x - before.x, node.y - before.y) > 0.5
    })
    if (now.length > 0 && !moved) return Date.now() - start
    last = now
  }
  throw new Error(`the graph did not settle within ${String(timeoutMs)} ms`)
}

/** A deterministic workspace graph: `n` nodes in rings of evidence around cases. */
export function bigGraph(n: number) {
  const types = ['Phone', 'Domain', 'URL', 'Account', 'Email', 'Organization']
  const nodes = Array.from({ length: n }, (_, i) => {
    const type =
      i % 20 === 0 ? 'Case' : i % 5 === 1 ? 'Evidence' : (types[i % types.length] ?? 'Phone')
    return {
      key: `${type}:n${String(i)}`,
      type,
      label: `${type.toLowerCase()}-${String(i)}`,
      value: `n${String(i)}`,
      degree: 2,
      risk: null,
      case_count: 1,
      cross_case: i % 17 === 0,
      threat_intel: [],
      case_id: type === 'Case' ? `n${String(i)}` : null,
      watchlist: null,
    }
  })
  const edges = []
  for (let i = 1; i < n; i++) {
    const parent = i % 20 === 0 ? Math.max(0, i - 20) : i - (i % 20)
    edges.push({
      id: `e${String(i)}`,
      source: nodes[i]?.key ?? '',
      target: nodes[parent]?.key ?? '',
      type: 'MENTIONS',
      artifact_id: null,
      case_ids: ['c'],
    })
    if (i % 3 === 0) {
      const other = (i * 7919) % n
      edges.push({
        id: `x${String(i)}`,
        source: nodes[i]?.key ?? '',
        target: nodes[other]?.key ?? '',
        type: 'MENTIONS',
        artifact_id: null,
        case_ids: ['c'],
      })
    }
  }
  return { nodes, edges, truncated: false, total_nodes: n }
}

export async function framesPerSecond(page: Page, ms: number): Promise<number> {
  return page.evaluate(
    (duration) =>
      new Promise<number>((resolve) => {
        // The e2e tsconfig has no DOM lib; this runs in the page.
        const { requestAnimationFrame } = globalThis as unknown as {
          requestAnimationFrame: (callback: (now: number) => void) => number
        }
        let frames = 0
        const start = performance.now()
        const tick = (now: number) => {
          frames += 1
          if (now - start < duration) requestAnimationFrame(tick)
          else resolve((frames * 1000) / (now - start))
        }
        requestAnimationFrame(tick)
      }),
    ms,
  )
}
