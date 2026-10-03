import { expect, test, type Page } from '@playwright/test'

import {
  bigGraph,
  framesPerSecond,
  graphNodes,
  investigate,
  type ProbeNode,
  signIn,
  waitSettled,
} from './support.js'

/**
 * Graph physics: after the simulation has cooled, dragging a selected leaf node (the phone, then
 * the domain) pulls its Evidence hub along, and the released node is not pinned and settles. A
 * second test measures the frame rate while dragging a node of a generated 2,000-node graph.
 * Needs a running app against a scratch database (see playwright.config.ts); E2E_SCREENSHOTS
 * saves before, during and after screenshots of each drag. The message is synthetic.
 */
const shotDir = process.env.E2E_SCREENSHOTS
const DRAG_PX = 150
const SETTLE_MS = 15_000

const MESSAGE =
  'Congratulations! You are selected for Data Entry Executive at TechNova Solutions Pvt Ltd. ' +
  'Pay the registration fee Rs 1999 today to confirm joining. Call HR on +91 98765 43210 ' +
  'or apply at technova-careers.in'

async function shot(page: Page, name: string) {
  if (shotDir)
    await page
      .locator('canvas')
      .first()
      .screenshot({ path: `${shotDir}/${name}.png` })
}

/** Click a node once force-graph's hit-test canvas (redrawn at most every 800 ms) has caught up. */
async function selectNode(page: Page, x: number, y: number) {
  await page.mouse.move(x, y)
  await page.waitForTimeout(1000)
  await page.mouse.click(x, y)
  await expect(page.getByRole('complementary', { name: 'Node details' })).toBeVisible()
}

function nodeOf(nodes: ProbeNode[], type: string): ProbeNode {
  const node = nodes.find((n) => n.type === type)
  if (!node) throw new Error(`no ${type} node in the graph`)
  return node
}

test('dragging a leaf node pulls its hub; the released node rejoins the layout', async ({
  page,
}) => {
  test.setTimeout(240_000)
  const errors: string[] = []
  page.on('console', (entry) => {
    if (entry.type() === 'error') errors.push(entry.text())
  })
  await signIn(page)
  const url = await investigate(page, 'TechNova data entry offer', MESSAGE)
  await page.goto(`${url}?tab=graph`)
  const canvas = page.locator('canvas').first()
  await expect(canvas).toBeVisible()
  const box = await canvas.boundingBox()
  if (!box) throw new Error('no canvas')
  await waitSettled(page, 30_000) // the simulation has cooled and stopped

  for (const type of ['Phone', 'Domain']) {
    const name = type.toLowerCase()
    const before = await graphNodes(page)
    const leaf = nodeOf(before, type)
    const hub = nodeOf(before, 'Evidence')

    // Select the leaf: selection must not stop the physics.
    await selectNode(page, box.x + leaf.x, box.y + leaf.y)
    await shot(page, `${name}-1-before-drag`)

    // Drag it away from the hub, staying inside the canvas.
    const away = leaf.x >= hub.x ? 1 : -1
    const toX = Math.max(10, Math.min(box.width - 10, leaf.x + away * DRAG_PX))
    await page.mouse.move(box.x + leaf.x, box.y + leaf.y)
    await page.mouse.down()
    await page.mouse.move(box.x + toX, box.y + leaf.y, { steps: 30 })
    await page.waitForTimeout(1000) // held: the neighbours catch up
    await shot(page, `${name}-2-during-drag`)
    const during = await graphNodes(page)
    const pulled = nodeOf(during, 'Evidence')
    const hubMoved = Math.hypot(pulled.x - hub.x, pulled.y - hub.y)
    await page.mouse.up()

    const released = nodeOf(await graphNodes(page), type)
    const settledIn = await waitSettled(page, SETTLE_MS)
    await shot(page, `${name}-3-after-settle`)
    console.log(
      `${type}: dragged ${Math.abs(toX - leaf.x).toFixed(0)} px, Evidence moved ` +
        `${hubMoved.toFixed(1)} px, pinned after release: ${String(released.pinned)}, ` +
        `settled in ${(settledIn / 1000).toFixed(1)} s`,
    )
    expect(hubMoved).toBeGreaterThan(20)
    expect(released.pinned).toBe(false)
  }

  // Shift+drag pins the phone where it is dropped (pin marker); the inspector's Unpin releases it.
  for (const theme of ['dark', 'light'] as const) {
    await page.evaluate((value) => {
      localStorage.setItem('vajranex-theme', value)
    }, theme)
    await page.reload()
    await expect(canvas).toBeVisible()
    await waitSettled(page, 30_000)
    const phone = nodeOf(await graphNodes(page), 'Phone')
    await selectNode(page, box.x + phone.x, box.y + phone.y)
    await page.keyboard.down('Shift')
    await page.mouse.down()
    await page.mouse.move(box.x + phone.x, box.y + phone.y + 60, { steps: 10 })
    await page.mouse.up()
    await page.keyboard.up('Shift')
    expect(nodeOf(await graphNodes(page), 'Phone').pinned).toBe(true)
    const unpin = page
      .getByRole('complementary', { name: 'Node details' })
      .getByRole('button', { name: 'Unpin' })
    await expect(unpin).toBeVisible()
    await waitSettled(page, SETTLE_MS)
    if (shotDir) await page.screenshot({ path: `${shotDir}/pinned-${theme}.png` })
    await unpin.click()
    await expect.poll(async () => nodeOf(await graphNodes(page), 'Phone').pinned).toBe(false)
  }

  expect(errors).toEqual([])
})

test('under reduced motion a drag moves the neighbours and nothing animates after release', async ({
  page,
}) => {
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await signIn(page)
  await page.goto('/graph') // the workspace graph holds the case from the first test
  const canvas = page.locator('canvas').first()
  await expect(canvas).toBeVisible()
  const box = await canvas.boundingBox()
  if (!box) throw new Error('no canvas')
  const staticMs = await waitSettled(page, 5_000)

  const before = await graphNodes(page)
  const leaf = nodeOf(before, 'Phone')
  const hub = nodeOf(before, 'Evidence')
  await page.mouse.move(box.x + leaf.x, box.y + leaf.y)
  await page.mouse.down()
  await page.mouse.move(box.x + leaf.x + DRAG_PX / 2, box.y + leaf.y + DRAG_PX / 2, { steps: 20 })
  await page.waitForTimeout(1000)
  await page.mouse.up()
  const atRelease = await graphNodes(page)
  await page.waitForTimeout(1000)
  const after = await graphNodes(page)
  const pulled = nodeOf(atRelease, 'Evidence')
  const hubMoved = Math.hypot(pulled.x - hub.x, pulled.y - hub.y)
  const drift = Math.max(
    ...after.map((n, i) =>
      Math.hypot(n.x - (atRelease[i]?.x ?? n.x), n.y - (atRelease[i]?.y ?? n.y)),
    ),
  )
  console.log(
    `Reduced motion: static after ${String(staticMs)} ms, Evidence moved ${hubMoved.toFixed(1)} px ` +
      `while dragging, largest move in the second after release ${drift.toFixed(2)} px`,
  )
  expect(hubMoved).toBeGreaterThan(5)
  expect(drift).toBeLessThan(3)
})

test('frame rate while dragging a node of a 2,000-node graph', async ({ page }) => {
  // The browser's own frame cap (60 on mains power; Edge drops to 30 on battery saver).
  const cap = await framesPerSecond(page, 2000)
  const graph = bigGraph(2000)
  await page.route('**/api/v1/graph', (route) => route.fulfill({ json: graph }))
  await signIn(page)
  await page.goto('/graph')
  const canvas = page.locator('canvas').first()
  await expect(canvas).toBeVisible()
  const box = await canvas.boundingBox()
  if (!box) throw new Error('no canvas')
  await waitSettled(page, 60_000)
  const settled = await framesPerSecond(page, 2000)

  // The node nearest the middle of the canvas, dragged back and forth for three seconds.
  const nodes = await graphNodes(page)
  const centre = { x: box.width / 2, y: box.height / 2 }
  const distance = (n: ProbeNode) => Math.hypot(n.x - centre.x, n.y - centre.y)
  const node = nodes.reduce((best, n) => (distance(n) < distance(best) ? n : best))
  await page.mouse.move(box.x + node.x, box.y + node.y)
  await page.mouse.down()
  const measuring = framesPerSecond(page, 3000)
  for (let i = 1; i <= 60; i++) {
    const offset = 120 * Math.sin((i / 60) * 2 * Math.PI)
    await page.mouse.move(box.x + node.x + offset, box.y + node.y + offset / 2)
    await page.waitForTimeout(40)
  }
  const dragging = await measuring
  await page.mouse.up()
  const moved = nodes.length - (await graphNodes(page)).filter((n, i) => n.x === nodes[i]?.x).length

  console.log(
    `FPS with 2,000 nodes and ${String(graph.edges.length)} edges: blank page ${cap.toFixed(1)}, ` +
      `settled ${settled.toFixed(1)}, dragging a node ${dragging.toFixed(1)} ` +
      `(${String(moved)} nodes moved)`,
  )
  // 30 FPS, or within 10 percent of the browser's cap when the cap itself is that low.
  expect(dragging).toBeGreaterThanOrEqual(Math.min(30, cap * 0.9))
})
