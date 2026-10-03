import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'

import type { CaseReport, CaseSummary } from '@/features/cases'
import type { components } from '@/shared/api/schema'
import { demoAccount, problem, readyBody, sessionOf, stubApi } from '@/test/fake-api'

import { AppProviders } from './providers'
import { createQueryClient } from './query-client'
import { routes } from './routes'

type Claim = components['schemas']['ClaimOut']
type Link = components['schemas']['ChainLinkOut']

const CASE = {
  id: 'case-1',
  reference: 'VX-2026-0142',
  title: 'Fake job offer',
  description: null,
  status: 'open',
  created_at: '2026-09-27T10:00:00Z',
  updated_at: '2026-09-27T10:05:00Z',
  risk_level: 'CRITICAL',
  current_stage: null,
  current_stage_confidence: null,
  predicted_next: [],
  linked_case_count: 0,
  evidence_count: 1,
} satisfies CaseSummary

const REPORT = {
  case_id: CASE.id,
  run_id: 'run-1',
  generated_at: '2026-09-27T10:05:00Z',
  risk_level: 'CRITICAL',
  risk_rationale: [],
  current_stage: null,
  reached_stages: [],
  predicted_next: [],
  claims: [],
  identifiers: [
    {
      type: 'URL',
      value: 'http://sbi-kyc-update.in/login',
      label: 'http://sbi-kyc-update.in/login',
      other_case_ids: [],
      threat_intel: { VirusTotal: 'malicious', URLhaus: 'suspicious' },
    },
  ],
  entities_summary: {},
  recommended_actions: [],
  limitations: [],
  narrative: 'Risk is critical.',
  narrative_source: 'template',
  narrative_model: null,
  narrative_pending: false,
} satisfies CaseReport

const RUN = {
  id: 'run-1',
  case_id: CASE.id,
  status: 'succeeded',
  current_node: null,
  error: null,
  created_at: '2026-09-27T10:00:00Z',
  started_at: '2026-09-27T10:00:01Z',
  finished_at: '2026-09-27T10:00:05Z',
}

function link(overrides: Partial<Link>): Link {
  return {
    artifact_id: 'art-7f3a21aa',
    family: 'virustotal',
    weight: 0.9,
    tool: 'threat_intel',
    source: 'VirusTotal',
    verdict: 'Malicious · 0.90',
    ran_at: '2026-09-27T10:00:04Z',
    evidence_id: 'ev-1',
    evidence_name: 'Pasted text',
    evidence_sha256: '9f2c'.padEnd(60, '0') + 'b41e',
    excerpt: {
      text: 'Update KYC at <b>http://sbi-kyc-update.in/login</b> today',
      highlight_start: 17,
      highlight_end: 47,
    },
    ...overrides,
  }
}

function claim(overrides: Partial<Claim>): Claim {
  return {
    id: 'c1',
    template_id: 'malicious_link',
    statement: 'Link is a known malicious or phishing URL: hxxp://sbi-kyc-update[.]in/login',
    status: 'CONFIRMED',
    severity: 'CRITICAL',
    confidence: 0.97,
    stage: 'S3_PHISHING_DELIVERY',
    mitre_ids: ['T1566'],
    families: 2,
    chain: [
      link({}),
      link({
        artifact_id: 'art-heur',
        family: 'url_heuristic',
        source: 'URL heuristics',
        verdict: 'Looks like SBI',
      }),
    ],
    feedback: null,
    ...overrides,
  }
}

const CLAIMS = [
  claim({}),
  claim({
    id: 'c2',
    template_id: 'credential_request',
    statement: 'Message requests credentials, an OTP or KYC details',
    status: 'INFERRED',
    severity: 'HIGH',
    confidence: 0.75,
    mitre_ids: ['T1598'],
    families: 1,
    chain: [link({ source: 'Pattern rules', family: 'lexical', verdict: 'Asks for KYC' })],
  }),
  claim({
    id: 'c3',
    template_id: 'organization_named',
    statement: 'Message names the organisation SBI',
    status: 'CONTEXT',
    severity: 'LOW',
    confidence: 0.5,
    mitre_ids: [],
    families: 1,
    chain: [link({ source: 'Pattern rules', family: 'lexical', verdict: 'Names SBI' })],
  }),
]

function renderClaims(
  options: { role?: 'investigator' | 'viewer'; claims?: () => Response; tab?: string } = {},
) {
  vi.stubGlobal(
    'EventSource',
    class {
      addEventListener() {
        /* no live events in these tests */
      }
      removeEventListener() {
        /* no live events in these tests */
      }
      close() {
        /* no live events in these tests */
      }
    },
  )
  const { requests } = stubApi({
    'GET /api/v1/auth/session': sessionOf({ ...demoAccount, role: options.role ?? 'investigator' }),
    'GET /health/ready': () => Response.json(readyBody),
    'GET /api/v1/auth/csrf': () => Response.json({ csrf_token: 'tok' }),
    [`GET /api/v1/cases/${CASE.id}`]: () => Response.json(CASE),
    [`GET /api/v1/cases/${CASE.id}/investigations`]: () => Response.json([RUN]),
    [`GET /api/v1/cases/${CASE.id}/report`]: () => Response.json(REPORT),
    [`GET /api/v1/cases/${CASE.id}/claims`]: options.claims ?? (() => Response.json(CLAIMS)),
    'POST /api/v1/claims/c1/feedback': () =>
      Response.json({
        verdict: 'confirmed',
        user_name: 'Asha Rao',
        created_at: '2026-09-28T09:00:00Z',
      }),
  })
  render(
    <AppProviders queryClient={createQueryClient()}>
      <RouterProvider
        router={createMemoryRouter(routes, {
          initialEntries: [`/cases/${CASE.id}?tab=${options.tab ?? 'claims'}`],
        })}
      />
    </AppProviders>,
  )
  return requests
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('Claims tab', () => {
  it('groups claims by status and filters them by severity', async () => {
    renderClaims()
    const user = userEvent.setup()

    expect(await screen.findByRole('list', { name: 'confirmed claims' })).toBeInTheDocument()
    expect(screen.getByRole('list', { name: 'inferred claims' })).toBeInTheDocument()
    expect(screen.getByRole('list', { name: 'context claims' })).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'High' }))

    expect(screen.queryByRole('list', { name: 'confirmed claims' })).toBeNull()
    expect(screen.getByRole('list', { name: 'inferred claims' })).toBeInTheDocument()
  })

  it('shows the corroboration chain with the matched span highlighted as text', async () => {
    renderClaims()

    const chain = within(await screen.findByRole('list', { name: 'Corroboration chain' }))
    expect(chain.getByText('VirusTotal')).toBeInTheDocument()
    expect(chain.getByText('Malicious · 0.90')).toBeInTheDocument()
    expect(chain.getAllByText('artifact art-7f3a')).toHaveLength(1)
    const [mark] = chain.getAllByText('http://sbi-kyc-update.in/login')
    expect(mark?.tagName).toBe('MARK')
    expect(chain.getAllByText(/<b>/).length).toBeGreaterThan(0) // markup stays text
    expect(chain.getAllByText('SHA-256 9f2c0000…0000b41e')).toHaveLength(2)
    expect(screen.getByText('Independent sources · 2')).toBeInTheDocument()
  })

  it('sends Confirm feedback for the selected claim', async () => {
    const requests = renderClaims()
    const user = userEvent.setup()

    await user.click(await screen.findByRole('button', { name: 'Confirm' }))

    const post = requests.find((r) => r.method === 'POST')
    expect(new URL(post?.url ?? '').pathname).toBe('/api/v1/claims/c1/feedback')
    expect(await post?.json()).toEqual({ verdict: 'confirmed' })
  })

  it('shows the recorded verdict in the claim list (QA-24)', async () => {
    const feedback = {
      verdict: 'rejected' as const,
      user_name: 'Asha Rao',
      created_at: '2026-09-28T09:00Z',
    }
    renderClaims({
      claims: () => Response.json([CLAIMS[0], claim({ ...CLAIMS[1], feedback })]),
    })

    const inferred = within(await screen.findByRole('list', { name: 'inferred claims' }))
    expect(inferred.getByText('Rejected')).toBeInTheDocument()
    const confirmed = within(screen.getByRole('list', { name: 'confirmed claims' }))
    expect(confirmed.queryByText('Rejected')).not.toBeInTheDocument()
  })

  it('selects another claim and hides feedback buttons from viewers', async () => {
    renderClaims({ role: 'viewer' })
    const user = userEvent.setup()

    await user.click(await screen.findByRole('button', { name: /names the organisation SBI/ }))

    const detail = within(screen.getByRole('region', { name: 'Claim detail' }))
    expect(detail.getByRole('heading', { name: 'Message names the organisation SBI' })).toBeTruthy()
    expect(detail.queryByRole('button', { name: 'Confirm' })).toBeNull()
  })

  it('has empty and error states', async () => {
    renderClaims({ claims: () => Response.json([]) })
    expect(await screen.findByText('No claims')).toBeInTheDocument()
  })

  it('offers a retry when the claims cannot be loaded', async () => {
    renderClaims({ claims: () => problem(500, 'internal', 'Boom') })
    expect(await screen.findByText('The claims could not be loaded.')).toBeInTheDocument()
  })

  it('marks a link flagged by threat intelligence on the overview', async () => {
    renderClaims({ tab: 'overview' })

    const badge = await screen.findByText('Malicious · 2')
    expect(badge).toHaveAttribute('title', 'VirusTotal: malicious, URLhaus: suspicious')
  })
})
