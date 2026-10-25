import { Lock } from 'lucide-react'

import { ChangePasswordForm, useMe } from '@/features/auth'

import { AuditLogSection } from './audit-log-section'

/** Settings > Security: change your own password; the audit log for admins. */
export function SecuritySection() {
  const { data: account } = useMe()
  return (
    <div className="space-y-4">
      <section aria-labelledby="password-title" className="rounded-xl border bg-card p-5">
        <h2 id="password-title" className="text-base font-semibold">
          Password
        </h2>
        <p className="mt-1 mb-4 text-[13px] text-muted-foreground">
          After a change, every other session of your account is signed out at once.
        </p>
        <ChangePasswordForm />
      </section>
      {account?.role === 'admin' ? (
        <AuditLogSection />
      ) : (
        <section className="flex gap-3 rounded-xl border bg-card p-5 text-sm text-muted-foreground">
          <Lock className="mt-0.5 size-4 shrink-0" aria-hidden />
          <p>The workspace audit log is visible to admins only.</p>
        </section>
      )}
    </div>
  )
}
