import {
  Activity,
  BarChart3,
  Building2,
  KeyRound,
  Lock,
  User,
  WifiOff,
  type LucideIcon,
} from 'lucide-react'
import { Link, useSearchParams } from 'react-router'

import { useMe, type Role } from '@/features/auth'
import { SystemHealthPanel } from '@/features/system-status'
import { cn } from '@/shared/lib/utils'
import { ComingSoonButton } from '@/shared/ui/coming-soon-button'
import { EmptyState } from '@/shared/ui/empty-state'
import { MonoText } from '@/shared/ui/mono-text'
import { PageHeader } from '@/shared/ui/page-header'
import { Skeleton } from '@/shared/ui/skeleton'

interface Section {
  id: string
  label: string
  icon: LucideIcon
  /** Placeholder copy for sections that are not built yet. */
  pending?: { title: string; description: string; availableIn: string }
}

const SECTIONS: readonly Section[] = [
  { id: 'profile', label: 'Profile', icon: User },
  {
    id: 'workspace',
    label: 'Workspace',
    icon: Building2,
    pending: {
      title: 'Workspace settings are not available yet',
      description: 'Rename the workspace, manage members and roles, and set data retention.',
      availableIn: 'Sprint 4',
    },
  },
  {
    id: 'integrations',
    label: 'Integrations',
    icon: KeyRound,
    pending: {
      title: 'No integrations configured',
      description:
        'AI gateway, decision model and threat-intelligence keys. Keys are set on the server only and shown masked here.',
      availableIn: 'Sprint 2',
    },
  },
  {
    id: 'offline',
    label: 'Offline mode',
    icon: WifiOff,
    pending: {
      title: 'Offline mode is not configurable yet',
      description: 'Run investigations using only local models and cached results.',
      availableIn: 'Sprint 2',
    },
  },
  {
    id: 'usage',
    label: 'Usage',
    icon: BarChart3,
    pending: {
      title: 'No usage recorded yet',
      description: 'LLM and threat-intelligence calls today, quota left and cache hit rate.',
      availableIn: 'Sprint 4',
    },
  },
  { id: 'health', label: 'System health', icon: Activity },
  {
    id: 'security',
    label: 'Security',
    icon: Lock,
    pending: {
      title: 'Security settings are not available yet',
      description: 'Active sessions, password change and the workspace audit log.',
      availableIn: 'Sprint 4',
    },
  },
]
const DEFAULT_SECTION = 'health'
const ROLE_LABEL: Record<Role, string> = {
  admin: 'Admin',
  investigator: 'Investigator',
  viewer: 'Viewer',
}

function ProfileSection() {
  const { data: account, isPending } = useMe()
  const rows: [string, string | undefined][] = [
    ['Name', account?.name],
    ['Email', account?.email],
    ['Role', account ? ROLE_LABEL[account.role] : undefined],
    ['Workspace', account?.workspace.name],
  ]
  return (
    <section aria-labelledby="profile-title" className="rounded-xl border bg-card">
      <h2 id="profile-title" className="border-b px-5 py-4 text-base font-semibold">
        Profile
      </h2>
      <dl className="divide-y">
        {rows.map(([label, value]) => (
          <div key={label} className="grid grid-cols-[160px_1fr] items-center px-5 py-3 text-sm">
            <dt className="text-muted-foreground">{label}</dt>
            <dd>
              {isPending ? (
                <Skeleton className="h-4 w-40" />
              ) : label === 'Email' ? (
                <MonoText>{value}</MonoText>
              ) : (
                value
              )}
            </dd>
          </div>
        ))}
      </dl>
    </section>
  )
}

/** Settings with a section sub-navigation (Stitch settings screen); `?section=` deep-links. */
export function SettingsPage() {
  const [params] = useSearchParams()
  const current =
    SECTIONS.find((s) => s.id === params.get('section')) ??
    SECTIONS.find((s) => s.id === DEFAULT_SECTION)

  return (
    <div className="space-y-6">
      <PageHeader
        title="Settings"
        description="Profile, workspace, integrations and system health."
      />
      <div className="grid gap-6 md:grid-cols-[200px_minmax(0,1fr)]">
        <nav aria-label="Settings sections">
          <ul className="flex gap-1 overflow-x-auto md:flex-col">
            {SECTIONS.map(({ id, label, icon: Icon }) => {
              const active = id === current?.id
              return (
                <li key={id}>
                  <Link
                    to={`?section=${id}`}
                    aria-current={active ? 'page' : undefined}
                    className={cn(
                      'flex h-8 items-center gap-2.5 rounded-lg px-2.5 text-sm whitespace-nowrap text-muted-foreground transition-colors duration-150 hover:bg-surface-2 hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none',
                      active && 'bg-surface-3 font-medium text-foreground [&_svg]:text-primary',
                    )}
                  >
                    <Icon className="size-4 shrink-0" aria-hidden />
                    {label}
                  </Link>
                </li>
              )
            })}
          </ul>
        </nav>
        <div className="min-w-0">
          {current?.id === 'profile' ? (
            <ProfileSection />
          ) : current?.pending ? (
            <EmptyState
              icon={current.icon}
              title={current.pending.title}
              description={current.pending.description}
              actions={
                <ComingSoonButton
                  label={`Configure ${current.label.toLowerCase()}`}
                  availableIn={current.pending.availableIn}
                />
              }
            />
          ) : (
            <SystemHealthPanel />
          )}
        </div>
      </div>
    </div>
  )
}
