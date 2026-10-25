import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { describe, expect, it } from 'vitest'

import type { components } from '@/shared/api/schema'
import { demoAccount, problem, readyBody, sessionOf, stubApi } from '@/test/fake-api'

import { AppProviders } from './providers'
import { createQueryClient } from './query-client'
import { routes } from './routes'

type Member = components['schemas']['MemberOut']
type AuditEntry = components['schemas']['AuditEntryOut']
type Role = 'admin' | 'investigator' | 'viewer'

const MEMBERS: Member[] = [
  {
    id: 'user-1',
    name: 'Asha Rao',
    email: 'asha@example.com',
    role: 'admin',
    is_active: true,
    joined_at: '2026-09-01T10:00:00Z',
    last_active_at: new Date().toISOString(),
  },
  {
    id: 'user-2',
    name: 'Ravi Kumar',
    email: 'ravi@example.com',
    role: 'investigator',
    is_active: true,
    joined_at: '2026-09-02T10:00:00Z',
    last_active_at: null,
  },
]

function entry(id: string, action: string, actor: string | null = 'Asha Rao'): AuditEntry {
  return {
    id,
    action,
    target_type: 'user',
    target_id: 'user-2-aaaaaaaa',
    actor_user_id: actor ? 'user-1' : null,
    actor_name: actor,
    actor_email: actor ? 'asha@example.com' : null,
    ip: '127.0.0.1',
    created_at: '2026-10-25T09:00:00Z',
  }
}

function renderAt(path: string, role: Role = 'admin', options: { failMembers?: boolean } = {}) {
  const members = MEMBERS.map((m) => ({ ...m }))
  const api = stubApi({
    'GET /api/v1/auth/session': sessionOf({ ...demoAccount, role }),
    'GET /health/ready': () => Response.json(readyBody),
    'GET /api/v1/auth/csrf': () => Response.json({ csrf_token: 'tok' }),
    'GET /api/v1/workspace/members': () =>
      options.failMembers ? problem(500, 'internal', 'Boom') : Response.json(members),
    'PATCH /api/v1/workspace': async (request) =>
      Response.json({ id: 'ws-1', name: ((await request.json()) as { name: string }).name }),
    'PATCH /api/v1/workspace/members/user-2': async (request) => {
      const body = (await request.json()) as { role: Role | null; is_active: boolean | null }
      const member = members[1] as Member
      if (body.role) member.role = body.role
      if (body.is_active !== null) member.is_active = body.is_active
      return Response.json(member)
    },
    'GET /api/v1/workspace/audit-log': (request) => {
      const url = new URL(request.url)
      if (url.searchParams.get('action') === 'export') {
        return Response.json({ items: [], next_cursor: null })
      }
      if (url.searchParams.get('cursor') === 'e2') {
        return Response.json({ items: [entry('e3', 'login_failed', null)], next_cursor: null })
      }
      return Response.json({
        items: [entry('e1', 'role_change'), entry('e2', 'login')],
        next_cursor: 'e2',
      })
    },
    'POST /api/v1/auth/password': async (request) => {
      const body = (await request.json()) as { current_password: string }
      return body.current_password === 'wrong password'
        ? problem(422, 'validation_failed', 'The current password is not correct.')
        : Response.json({ ...demoAccount, role })
    },
  })
  render(
    <AppProviders queryClient={createQueryClient()}>
      <RouterProvider router={createMemoryRouter(routes, { initialEntries: [path] })} />
    </AppProviders>,
  )
  return api
}

describe('Settings > Workspace', () => {
  it('lets an admin rename the workspace and manage members, never themselves', async () => {
    const { requests } = renderAt('/settings?section=workspace')
    const user = userEvent.setup()

    const name = await screen.findByLabelText('Name')
    expect(name).toHaveValue('Cyber Cell Navi Mumbai')
    await user.clear(name)
    await user.type(name, 'Cyber Cell Thane')
    await user.click(screen.getByRole('button', { name: 'Save' }))
    await waitFor(() => {
      expect(requests.some((r) => r.method === 'PATCH' && r.url.endsWith('/workspace'))).toBe(true)
    })

    const table = within(await screen.findByRole('table'))
    expect(table.getByText('ravi@example.com')).toBeInTheDocument()
    expect(table.getByText('Never')).toBeInTheDocument()
    expect(table.getByText('(you)')).toBeInTheDocument()
    expect(table.getByLabelText('Role of Asha Rao')).toBeDisabled()
    expect(table.queryAllByRole('button', { name: 'Deactivate' })).toHaveLength(1)
    await user.selectOptions(table.getByLabelText('Role of Ravi Kumar'), 'viewer')
    expect(await screen.findByText('Ravi Kumar is now viewer.')).toBeInTheDocument()
    await user.click(table.getByRole('button', { name: 'Deactivate' }))
    expect(await table.findByRole('button', { name: 'Reactivate' })).toBeInTheDocument()
    expect(table.getByText('Deactivated')).toBeInTheDocument()
    expect(screen.getByText(/Email invitations are future scope/)).toBeInTheDocument()
  })

  it('shows members read-only to an investigator', async () => {
    renderAt('/settings?section=workspace', 'investigator')

    const table = within(await screen.findByRole('table'))
    expect(table.getByText('Investigator')).toBeInTheDocument()
    expect(table.queryByRole('combobox')).not.toBeInTheDocument()
    expect(table.queryByRole('button')).not.toBeInTheDocument()
    expect(screen.getByText('Only admins can rename it.')).toBeInTheDocument()
  })

  it('offers a retry when the members cannot be loaded', async () => {
    renderAt('/settings?section=workspace', 'admin', { failMembers: true })

    expect(await screen.findByText('The members could not be loaded.')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Retry' })).toBeInTheDocument()
  })
})

describe('Settings > Security', () => {
  it('changes the password after checking the confirmation and the current one', async () => {
    const { requests } = renderAt('/settings?section=security', 'investigator')
    const user = userEvent.setup()

    await user.type(await screen.findByLabelText('Current password'), 'wrong password')
    await user.type(screen.getByLabelText('New password'), 'a long new passphrase')
    await user.type(screen.getByLabelText('Confirm new password'), 'a different one!!')
    await user.click(screen.getByRole('button', { name: 'Change password' }))
    expect(await screen.findByText('The passwords do not match.')).toBeInTheDocument()
    expect(requests.some((r) => r.url.endsWith('/auth/password'))).toBe(false)

    await user.clear(screen.getByLabelText('Confirm new password'))
    await user.type(screen.getByLabelText('Confirm new password'), 'a long new passphrase')
    await user.click(screen.getByRole('button', { name: 'Change password' }))
    expect(await screen.findByText('The current password is not correct.')).toBeInTheDocument()

    await user.clear(screen.getByLabelText('Current password'))
    await user.type(screen.getByLabelText('Current password'), 'correct horse battery')
    await user.click(screen.getByRole('button', { name: 'Change password' }))
    expect(
      await screen.findByText('Password changed. Your other sessions were signed out.'),
    ).toBeInTheDocument()
    expect(
      screen.getByText('The workspace audit log is visible to admins only.'),
    ).toBeInTheDocument()
  })

  it('shows admins the audit log with filters and older pages', async () => {
    const { requests } = renderAt('/settings?section=security')
    const user = userEvent.setup()

    const log = within(await screen.findByRole('region', { name: 'Audit log' }))
    expect(await log.findByRole('cell', { name: 'Changed role' })).toBeInTheDocument()
    expect(log.getAllByText('Asha Rao')).not.toHaveLength(0)
    await user.click(log.getByRole('button', { name: 'Load older entries' }))
    expect(await log.findByRole('cell', { name: 'Sign-in failed' })).toBeInTheDocument()
    expect(log.getByText('System')).toBeInTheDocument()

    await user.selectOptions(log.getByLabelText('Filter by member'), 'user-1')
    await user.selectOptions(log.getByLabelText('Filter by action'), 'export')
    expect(await log.findByText('No matching entries')).toBeInTheDocument()
    const last = requests.filter((r) => r.url.includes('/audit-log')).at(-1)
    expect(new URL(last?.url ?? '').searchParams.get('actor')).toBe('user-1')
    await user.click(log.getByRole('button', { name: 'Clear filters' }))
    expect(await log.findByRole('cell', { name: 'Changed role' })).toBeInTheDocument()
  })
})
