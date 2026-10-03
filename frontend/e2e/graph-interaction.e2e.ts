import { expect, type Page, test } from '@playwright/test'

import {
  graphCanvas,
  graphNodes,
  graphProbe,
  type ProbeNode,
  seedInteractionCases,
  signIn,
  waitSettled,
} from './support.js'

/**
 * Graph interaction over time (docs/SESSION_LOG_GRAPH_INTERACTION.md): 90 s of idle with no
 * remount, no new graph data, at most one fit and no jumps; clicks on every node select it
 * (with 2 px of pointer movement, as a hand makes); dragging leaves after a long idle pulls
 * their neighbours; hover after idle; the ambient drift and its end; a background tab. Runs
 * against a test build (`VITE_GRAPH_PROBE=1`) and a scratch database (see playwright.config.ts);
 * the six synthetic cases are investigated first when missing. E2E_VIDEO_DIR records the case
 * test. All data is synthetic.
 */
const IDLE_S = 90
const DRAG_PX = 150
const videoDir = process.env.E2E_VIDEO_DIR

test.use({ viewport: { width: 1440, height: 900 } })
if (videoDir) test.use({ video: { mode: 'on', size: { width: 1440, height: 900 } } })

interface Box {
  x: number
  y: number
  width: number
  height: number
}

async function canvasBox(page: Page): Promise<Box> {
  const canvas = graphCanvas(page)
  await expect(canvas).toBeVisible()
  const box = await canvas.boundingBox()
  if (!box) throw new Error('no canvas')
  return box
}

const inside = (box: Box, n: ProbeNode) =>
  n.x > 4 && n.y > 4 && n.x < box.width - 4 && n.y < box.height - 4

/** The node keys the inspector shows, after a click at the node's centre. */
async function selectedKey(page: Page) {
  const aside = page.getByRole('complementary', { name: 'Node details' })
  return aside.getAttribute('data-node-key', { timeout: 200 }).catch(() => null)
}

/**
 * Click every visible node not under a toolbar or control (up to 40) at its centre, moving the
 * pointer 2 px between press and release. Returns the keys that were not selected.
 */
async function clickEveryNode(page: Page): Promise<string[]> {
  const box = await canvasBox(page)
  const missed: string[] = []
  const nodes = (await graphNodes(page)).filter((n) => inside(box, n)).slice(0, 40)
  for (const { id } of nodes) {
    const node = (await graphNodes(page)).find((n) => n.id === id)
    if (!node) continue
    const x = box.x + node.x
    const y = box.y + node.y
    const onCanvas = await page.evaluate(
      ([px, py]) =>
        (
          globalThis as unknown as {
            document: { elementFromPoint(x: number, y: number): { tagName: string } | null }
          }
        ).document.elementFromPoint(px ?? 0, py ?? 0)?.tagName === 'CANVAS',
      [x, y],
    )
    if (!onCanvas) continue // under a visible control (toolbar, zoom buttons, mini-map)
    await page.mouse.move(x, y)
    await page.mouse.down()
    await page.mouse.move(x + 2, y, { steps: 2 })
    await page.mouse.up()
    await expect
      .poll(() => selectedKey(page), { timeout: 2000 })
      .toBe(id)
      .catch(() => undefined)
    if ((await selectedKey(page)) !== id) missed.push(id)
  }
  expect(nodes.length).toBeGreaterThan(5)
  return missed
}

// The layout's rest energy (PHYSICS.restEnergy): below it the engine stops.
const REST_ENERGY = 0.001

/**
 * Sample every node each second for `seconds` with the pointer off the canvas. Jumps are
 * counted once the layout is at rest (after the ambient drift ended, 10 s after the pointer left).
 */
async function idle(page: Page, seconds: number) {
  await page.mouse.move(5, 5) // over the page header, not the canvas
  const start = await graphProbe(page)
  let settledAt: number | undefined
  let largestJump = 0
  let last = start?.nodes ?? []
  for (let s = 1; s <= seconds; s++) {
    await page.waitForTimeout(1000)
    const probe = await graphProbe(page)
    const now = probe?.nodes ?? []
    if (settledAt === undefined && (probe?.energy ?? 1) <= REST_ENERGY) settledAt = s
    else if (settledAt !== undefined) {
      for (const node of now) {
        const before = last.find((n) => n.id === node.id)
        if (before)
          largestJump = Math.max(largestJump, Math.hypot(node.x - before.x, node.y - before.y))
      }
    }
    last = now
  }
  const end = await graphProbe(page)
  return { start, end, settledAt, largestJump }
}

/** Drag `count` different leaf nodes ~150 px each, away from their one neighbour. */
async function dragLeaves(page: Page, edges: [string, string][], count: number) {
  const degree = new Map<string, string[]>()
  for (const [a, b] of edges) {
    degree.set(a, [...(degree.get(a) ?? []), b])
    degree.set(b, [...(degree.get(b) ?? []), a])
  }
  const box = await canvasBox(page)
  const leaves = (await graphNodes(page))
    .filter((n) => degree.get(n.id)?.length === 1 && inside(box, n))
    .map((n) => n.id)
    .slice(0, count)
  expect(leaves.length).toBe(count)
  const results = []
  for (const id of leaves) {
    const before = await graphNodes(page)
    const leaf = before.find((n) => n.id === id)
    const partner = degree.get(id)?.[0]
    const neighbour = before.find((n) => n.id === partner)
    if (!leaf || !neighbour) throw new Error(`no ${id} or its neighbour`)
    // The full 150 px, in the direction most away from the neighbour that stays on the canvas
    // (clear of the toolbar at the top and the legend at the bottom).
    const away = Math.atan2(leaf.y - neighbour.y, leaf.x - neighbour.x)
    const fits = (p: { x: number; y: number }) =>
      p.x > 20 && p.x < box.width - 20 && p.y > 100 && p.y < box.height - 100
    const to = Array.from(
      { length: 16 },
      (_, i) => away + Math.ceil(i / 2) * (i % 2 ? 1 : -1) * (Math.PI / 8),
    )
      .map((a) => ({ x: leaf.x + Math.cos(a) * DRAG_PX, y: leaf.y + Math.sin(a) * DRAG_PX }))
      .find(fits) ?? { x: box.width / 2, y: box.height / 2 }
    await page.mouse.move(box.x + leaf.x, box.y + leaf.y)
    await page.mouse.down()
    await page.mouse.move(box.x + to.x, box.y + to.y, { steps: 30 })
    await page.waitForTimeout(1000) // held: the neighbours catch up
    const held = await graphNodes(page)
    const pulled = held.find((n) => n.id === partner)
    const draggedTo = held.find((n) => n.id === id)
    await page.mouse.up()
    const released = (await graphNodes(page)).find((n) => n.id === id)
    results.push({
      id,
      dragged: Math.hypot((draggedTo?.x ?? 0) - leaf.x, (draggedTo?.y ?? 0) - leaf.y),
      neighbourMoved: Math.hypot((pulled?.x ?? 0) - neighbour.x, (pulled?.y ?? 0) - neighbour.y),
      pinned: released?.pinned ?? true,
    })
    await page.waitForTimeout(500)
  }
  return results
}

async function edgesOf(page: Page, url: string): Promise<[string, string][]> {
  return page.evaluate(async (path) => {
    const response = await fetch(path, { credentials: 'include' })
    const graph = (await response.json()) as { edges: { source: string; target: string }[] }
    return graph.edges.map((e) => [e.source, e.target] as [string, string])
  }, url)
}

async function canvasShot(page: Page): Promise<Buffer> {
  return graphCanvas(page).screenshot()
}

for (const where of ['case', 'global'] as const) {
  test(`${where} graph: no reset in 90 s of idle; clicks, hover and drags work after it`, async ({
    page,
  }) => {
    test.setTimeout(600_000)
    const errors: string[] = []
    page.on('console', (entry) => {
      if (entry.type() === 'error') errors.push(entry.text())
    })
    await signIn(page)
    const urls = await seedInteractionCases(page)
    const caseUrl = urls.get('TechNova joining fee') ?? ''
    await page.goto(where === 'case' ? `${caseUrl}?tab=graph` : '/graph')
    await canvasBox(page)
    await expect.poll(async () => (await graphProbe(page))?.fits).toBe(1)

    const t0 = Date.now()
    const phase = (label: string) => {
      console.log(`${where}: ${label} at ${((Date.now() - t0) / 1000).toFixed(0)} s`)
    }

    // Clicks while the layout is still settling.
    const missedEarly = await clickEveryNode(page)
    phase('first clicks done')

    const run = await idle(page, IDLE_S)
    const { start, end } = run
    console.log(
      `${where}: idle ${String(IDLE_S)} s, settled after ${String(run.settledAt)} s, largest ` +
        `jump after that ${run.largestJump.toFixed(2)} px; mounts ${String(start?.mounts)} -> ` +
        `${String(end?.mounts)}, data ${String(start?.dataChanges)} -> ${String(end?.dataChanges)}, ` +
        `fits ${String(end?.fits)}`,
    )
    expect(end?.mounts).toBe(start?.mounts)
    expect(end?.dataChanges).toBe(start?.dataChanges)
    expect(end?.fits).toBeLessThanOrEqual(1)
    expect(run.settledAt).toBeDefined()
    expect(run.largestJump).toBeLessThanOrEqual(2)

    // Hover after a long idle lights the node and dims the rest.
    const box = await canvasBox(page)
    const target = (await graphNodes(page)).find((n) => inside(box, n) && n.type !== 'Case')
    if (!target) throw new Error('no node to hover')
    const before = await canvasShot(page)
    await page.mouse.move(box.x + target.x, box.y + target.y)
    await expect
      .poll(() =>
        graphCanvas(page).evaluate(
          (c) => (globalThis as unknown as PageGlobals).getComputedStyle(c).cursor,
        ),
      )
      .toBe('pointer')
    expect((await canvasShot(page)).equals(before)).toBe(false)

    const missedAfterIdle = await clickEveryNode(page)
    const graphPath =
      where === 'case'
        ? `/api/v1/cases/${caseUrl.split('/').pop() ?? ''}/graph?depth=2`
        : '/api/v1/graph'
    const drags = await dragLeaves(page, await edgesOf(page, graphPath), 5)
    for (const d of drags)
      console.log(
        `${where}: dragged ${d.id} ${d.dragged.toFixed(0)} px, neighbour moved ` +
          `${d.neighbourMoved.toFixed(1)} px, pinned after release: ${String(d.pinned)}`,
      )
    await waitSettled(page, 20_000)
    const missedAfterDrag = await clickEveryNode(page)
    console.log(
      `${where}: missed clicks while settling ${String(missedEarly.length)}, after idle ` +
        `${String(missedAfterIdle.length)}, after drags ${String(missedAfterDrag.length)}`,
    )

    for (const d of drags) {
      expect(d.neighbourMoved, d.id).toBeGreaterThan(20)
      expect(d.pinned, d.id).toBe(false)
    }
    expect(missedEarly).toEqual([])
    expect(missedAfterIdle).toEqual([])
    expect(missedAfterDrag).toEqual([])
    expect((await graphProbe(page))?.mounts).toBe(start?.mounts)
    expect(errors).toEqual([])
  })
}

test('a long task while the layout cools does not freeze it half-way', async ({ page }) => {
  await signIn(page)
  const urls = await seedInteractionCases(page)
  await page.goto(`${urls.get('TechNova joining fee') ?? ''}?tab=graph`)
  await canvasBox(page)
  await page.mouse.move(5, 5)
  await page.waitForTimeout(2000) // still cooling
  await page.evaluate(() => {
    const end = performance.now() + 500 // a 500 ms long task (a GC pause, a heavy render)
    while (performance.now() < end) {
      // busy
    }
  })
  const after = (await graphProbe(page))?.energy ?? 0
  expect(after).toBeGreaterThan(REST_ENERGY) // the stall hit a moving layout
  await expect
    .poll(async () => (await graphProbe(page))?.energy ?? 1, { timeout: 20_000 })
    .toBeLessThanOrEqual(REST_ENERGY)
})

test('ambient drift while the pointer rests; still after it leaves; a background tab', async ({
  page,
}) => {
  test.setTimeout(240_000)
  await signIn(page)
  const urls = await seedInteractionCases(page)
  await page.goto(`${urls.get('TechNova joining fee') ?? ''}?tab=graph`)
  const box = await canvasBox(page)
  await page.mouse.move(5, 5)
  await expect
    .poll(async () => (await graphProbe(page))?.energy ?? 1, { timeout: 30_000 })
    .toBeLessThanOrEqual(REST_ENERGY) // at rest, so what moves next is the drift alone

  // Rest the pointer on an empty spot of the canvas (middle of the left edge).
  await page.mouse.move(box.x + 12, box.y + box.height / 2)
  const first = await graphNodes(page)
  await page.waitForTimeout(13_000)
  const perFrame = await fastestPerFrame(page, 2000)
  const after = await graphNodes(page)
  const drift = Math.max(
    ...after.map((n) => {
      const b = first.find((m) => m.id === n.id)
      return b ? Math.hypot(n.x - b.x, n.y - b.y) : 0
    }),
  )
  console.log(
    `ambient: largest drift over 15 s ${drift.toFixed(2)} px, fastest ${perFrame.toFixed(3)} px/frame`,
  )
  expect(drift).toBeGreaterThan(0.5)
  expect(perFrame).toBeLessThan(1)

  // 12 s after the pointer leaves, nothing moves.
  await page.mouse.move(5, 5)
  await page.waitForTimeout(12_000)
  const still = await fastestPerFrame(page, 2000)
  console.log(`ambient: 12 s after leaving, fastest ${still.toFixed(4)} px/frame`)
  expect(still).toBeLessThan(0.01)

  // A background tab for 10 s, then back: a click selects at once.
  await setVisibility(page, 'hidden')
  await page.waitForTimeout(10_000)
  await setVisibility(page, 'visible')
  const node = (await graphNodes(page)).find((n) => n.type === 'Phone')
  if (!node) throw new Error('no phone')
  await page.mouse.click(box.x + node.x, box.y + node.y)
  await expect.poll(() => selectedKey(page), { timeout: 1000 }).toBe(node.id)
})

// The e2e tsconfig has no DOM lib; these run in the page.
interface PageGlobals {
  document: { dispatchEvent(event: unknown): boolean }
  Event: new (type: string) => unknown
  getComputedStyle(element: unknown): { cursor: string }
}

/** What a hidden tab looks like to the page (headless browsers never hide one). */
async function setVisibility(page: Page, state: 'hidden' | 'visible') {
  await page.evaluate((value) => {
    const host = globalThis as unknown as PageGlobals
    Object.defineProperty(host.document, 'visibilityState', { value, configurable: true })
    host.document.dispatchEvent(new host.Event('visibilitychange'))
  }, state)
}

/** The largest distance any node moves between two animation frames during `ms`. */
async function fastestPerFrame(page: Page, ms: number): Promise<number> {
  return page.evaluate(
    (duration) =>
      new Promise<number>((resolve) => {
        const host = globalThis as unknown as {
          requestAnimationFrame: (callback: (now: number) => void) => number
          __graphProbe: () => { nodes: { id: string; x: number; y: number }[] }
        }
        let last = host.__graphProbe().nodes
        let fastest = 0
        const start = performance.now()
        const frame = (now: number) => {
          const nodes = host.__graphProbe().nodes
          for (const [i, n] of nodes.entries()) {
            const b = last[i]
            if (b) fastest = Math.max(fastest, Math.hypot(n.x - b.x, n.y - b.y))
          }
          last = nodes
          if (now - start < duration) host.requestAnimationFrame(frame)
          else resolve(fastest)
        }
        host.requestAnimationFrame(frame)
      }),
    ms,
  )
}
