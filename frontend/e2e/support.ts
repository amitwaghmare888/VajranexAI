import { expect, type Page } from '@playwright/test'

/** Helpers shared by the graph end-to-end tests. All messages and identifiers are synthetic. */
const email = process.env.E2E_EMAIL ?? 'investigator@vajranex.example'
const password = process.env.E2E_PASSWORD ?? ''

export async function signIn(page: Page) {
  await signInAs(page, email, password)
}

/** Sign in with explicit credentials (E2E_ADMIN_* for the admin-only checks). */
export async function signInAs(page: Page, account: string, secret: string) {
  await page.goto('/sign-in')
  await page.getByLabel('Email').fill(account)
  await page.getByLabel('Password', { exact: true }).fill(secret)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page).toHaveURL(/\/dashboard/)
}

/** The force graph's canvas (the mini-map is a canvas too, and can render first). */
export function graphCanvas(page: Page) {
  return page.locator('.force-graph-container canvas')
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

/**
 * The graph-interaction cases: two TechNova job scams sharing a phone, UPI ID and domain, a third
 * case with the same phone, an SBI KYC phish, a Hindi digital arrest and a genuine interview
 * invite. All synthetic.
 */
export const INTERACTION_CASES: readonly (readonly [string, string])[] = [
  [
    'TechNova WFH job offer',
    'Hello dear, aapka resume humari HR team ne shortlist kiya hai for TechNova Solutions Pvt ' +
      'Ltd. Part-time work from home job hai. Aage ki process ke liye HR Priya se WhatsApp pe ' +
      'baat karo: +91 98765 43210. Company verification ke liye technova-careers.in/apply kholo. ' +
      'Registration fee Rs 1999 isi UPI pe bhejo: hr.technova@okaxis',
  ],
  [
    'TechNova joining fee',
    'TechNova Solutions Pvt Ltd HR: your joining is pending. Transfer the refundable ' +
      'registration fee of Rs 1999 to UPI hr.technova@okaxis now. WhatsApp +91 98765 43210 and ' +
      'fill the form on technova-careers.in',
  ],
  [
    'TechNova security deposit',
    'Urgent from TechNova HR: send the security deposit Rs 2500 before 6 pm to receive your ' +
      'joining kit. Confirm on WhatsApp +91 98765 43210.',
  ],
  [
    'SBI KYC update SMS',
    'Dear SBI customer, your YONO account will be blocked today because your KYC is pending. ' +
      'Turant apna KYC update karo: http://sbi-kyc-update.in/login Share the OTP you receive to ' +
      'complete verification. Helpline: +91 90000 12345',
  ],
  [
    'Digital arrest call (Hindi)',
    'मैं मुंबई साइबर क्राइम ब्रांच से इंस्पेक्टर राठौर बोल रहा हूँ। आपके आधार से जुड़े पार्सल में ' +
      'ड्रग्स मिले हैं, आप डिजिटल अरेस्ट में हैं। वीडियो कॉल से बाहर मत जाइए और किसी को मत ' +
      'बताइए। जाँच के लिए 50000 रुपये UPI verify.cbi@ybl पर भेजिए। संपर्क +91 87654 32109',
  ],
  [
    'Interview invite (genuine)',
    'Hi Amit, thanks for applying to the Junior Developer role at Infoplus Systems via Naukri. ' +
      'We would like to invite you for a technical interview on Thursday, 2 October at 11:00 AM ' +
      'at our Pune office. There is no fee at any stage of our hiring process. Please reply to ' +
      'confirm your slot. Regards, Priya Menon, Talent Acquisition',
  ],
]

/** Investigate every `INTERACTION_CASES` case not in the workspace yet; returns case URLs by title. */
export async function seedInteractionCases(page: Page): Promise<Map<string, string>> {
  const existing = await page.evaluate(async () => {
    const response = await fetch('/api/v1/cases?limit=100', { credentials: 'include' })
    const body = (await response.json()) as { items?: { id: string; title: string }[] }
    return body.items ?? []
  })
  const urls = new Map(existing.map((c) => [c.title, `/cases/${c.id}`]))
  for (const [title, text] of INTERACTION_CASES) {
    if (!urls.has(title)) urls.set(title, await investigate(page, title, text))
  }
  return urls
}

/** A drawn node: position and hit radius in canvas pixels, and whether it is fixed. */
export interface ProbeNode {
  id: string
  type: string
  x: number
  y: number
  hit: number
  pinned: boolean
}

/** What `window.__graphProbe()` reports (features/graph/lib/probe.ts; dev and test builds). */
export interface Probe {
  nodes: ProbeNode[]
  /** Canvas mounts, new graph data objects and automatic fits to view since the page loaded. */
  mounts: number
  dataChanges: number
  fits: number
  /** The layout's energy (d3's alpha): 0.01 while the ambient drift runs. */
  energy: number
}

export async function graphProbe(page: Page): Promise<Probe | undefined> {
  return page.evaluate(() =>
    (globalThis as unknown as { __graphProbe?: () => Probe }).__graphProbe?.(),
  )
}

export async function graphNodes(page: Page): Promise<ProbeNode[]> {
  return (await graphProbe(page))?.nodes ?? []
}

// Above the ambient energy (0.01): the layout is at rest apart from the drift.
const SETTLED_ENERGY = 0.02

/**
 * Wait until the layout has cooled to rest (energy below `SETTLED_ENERGY`, or no node moved
 * more than half a pixel in 500 ms) and return how long that took. Throws after `timeoutMs`.
 */
export async function waitSettled(page: Page, timeoutMs: number): Promise<number> {
  const start = Date.now()
  let last = await graphNodes(page)
  while (Date.now() - start < timeoutMs) {
    await page.waitForTimeout(500)
    const probe = await graphProbe(page)
    const now = probe?.nodes ?? []
    const moved = now.some((node, i) => {
      const before = last[i]
      return !before || Math.hypot(node.x - before.x, node.y - before.y) > 0.5
    })
    if (now.length > 0 && (!moved || (probe?.energy ?? 1) < SETTLED_ENERGY))
      return Date.now() - start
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
