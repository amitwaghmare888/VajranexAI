import { RotateCw, Users } from 'lucide-react'
import { toast } from 'sonner'

import { useMe, type Role } from '@/features/auth'
import { formatDate } from '@/shared/lib/format-date'
import { formatRelative } from '@/shared/lib/format-relative'
import { Button } from '@/shared/ui/button'
import { showErrorToast } from '@/shared/ui/error-toast'
import { MonoText } from '@/shared/ui/mono-text'
import { Skeleton } from '@/shared/ui/skeleton'

import { useMembers, useUpdateMember } from '../api'
import type { Member } from '../types'

const ROLES: readonly { id: Role; label: string }[] = [
  { id: 'admin', label: 'Admin' },
  { id: 'investigator', label: 'Investigator' },
  { id: 'viewer', label: 'Viewer' },
]
const TH = 'px-3 py-2 font-medium whitespace-nowrap'
const OWN_ACCOUNT = 'You cannot change your own role or deactivate yourself.'

/** Members (name, email, role, joined, last active). Admins change roles and deactivate or
 * reactivate members, never themselves; the server also keeps one active admin. */
export function MembersTable() {
  const members = useMembers()
  const { data: account } = useMe()
  const update = useUpdateMember()
  const isAdmin = account?.role === 'admin'

  function change(member: Member, input: { role?: Role; isActive?: boolean }, done: string) {
    update.mutate(
      { userId: member.id, ...input },
      {
        onSuccess: () => toast.success(done),
        onError: (error) => {
          showErrorToast(`Could not update ${member.name}`, error)
        },
      },
    )
  }

  return (
    <section aria-labelledby="members-title" className="rounded-xl border bg-card">
      <div className="border-b px-5 py-4">
        <h2 id="members-title" className="flex items-center gap-2 text-base font-semibold">
          <Users className="size-4 text-muted-foreground" aria-hidden />
          Members
        </h2>
        <p className="mt-1 text-[13px] text-muted-foreground">
          Email invitations are future scope. For now members are added on the server (just seed);
          admins manage their roles and access here.
        </p>
      </div>
      {members.isPending ? (
        <div className="space-y-2 p-5" aria-busy="true" aria-label="Loading members">
          <Skeleton className="h-8 w-full" />
          <Skeleton className="h-8 w-full" />
        </div>
      ) : members.isError ? (
        <div role="alert" className="px-5 py-4 text-sm">
          <p className="font-medium">The members could not be loaded.</p>
          <Button className="mt-3" variant="outline" onClick={() => void members.refetch()}>
            <RotateCw aria-hidden />
            Retry
          </Button>
        </div>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="text-left text-xs text-muted-foreground">
              <tr className="border-b">
                <th scope="col" className={`${TH} pl-5`}>
                  Name
                </th>
                <th scope="col" className={TH}>
                  Email
                </th>
                <th scope="col" className={TH}>
                  Role
                </th>
                <th scope="col" className={TH}>
                  Joined
                </th>
                <th scope="col" className={TH}>
                  Last active
                </th>
                <th scope="col" className={`${TH} pr-5`}>
                  Access
                </th>
              </tr>
            </thead>
            <tbody className="divide-y">
              {members.data.map((member) => {
                const self = member.id === account?.id
                const locked = !isAdmin || self || update.isPending
                return (
                  <tr key={member.id} className="hover:bg-surface-2">
                    <th
                      scope="row"
                      className="px-3 py-2.5 pl-5 text-left font-medium whitespace-nowrap"
                    >
                      {member.name}
                      {self && <span className="ml-2 text-xs text-muted-foreground">(you)</span>}
                    </th>
                    <td className="px-3 py-2.5">
                      <MonoText className="text-xs">{member.email}</MonoText>
                    </td>
                    <td className="px-3 py-2.5">
                      {isAdmin ? (
                        <select
                          aria-label={`Role of ${member.name}`}
                          value={member.role}
                          disabled={locked}
                          title={self ? OWN_ACCOUNT : undefined}
                          onChange={(event) => {
                            const role = event.target.value as Role
                            change(member, { role }, `${member.name} is now ${role}.`)
                          }}
                          className="h-8 rounded-md border border-input bg-surface-3 px-2 text-sm focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none disabled:opacity-60"
                        >
                          {ROLES.map((role) => (
                            <option key={role.id} value={role.id}>
                              {role.label}
                            </option>
                          ))}
                        </select>
                      ) : (
                        ROLES.find((role) => role.id === member.role)?.label
                      )}
                    </td>
                    <td className="px-3 py-2.5 whitespace-nowrap">
                      {formatDate(member.joined_at)}
                    </td>
                    <td className="px-3 py-2.5 whitespace-nowrap text-muted-foreground">
                      {member.last_active_at ? formatRelative(member.last_active_at) : 'Never'}
                    </td>
                    <td className="px-3 py-2.5 pr-5 whitespace-nowrap">
                      <span className={member.is_active ? '' : 'text-muted-foreground'}>
                        {member.is_active ? 'Active' : 'Deactivated'}
                      </span>
                      {isAdmin && !self && (
                        <Button
                          size="sm"
                          variant="outline"
                          className="ml-3"
                          disabled={locked}
                          onClick={() => {
                            change(
                              member,
                              { isActive: !member.is_active },
                              member.is_active
                                ? `${member.name} was deactivated and signed out.`
                                : `${member.name} was reactivated.`,
                            )
                          }}
                        >
                          {member.is_active ? 'Deactivate' : 'Reactivate'}
                        </Button>
                      )}
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}
