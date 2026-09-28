import { toast } from 'sonner'

import { useMe } from '@/features/auth'
import { cn } from '@/shared/lib/utils'
import { showErrorToast } from '@/shared/ui/error-toast'

import { useSetOfflineMode } from '../api'

/** Offline mode switch: admins change it; everyone sees its state. */
export function OfflineModeCard({ enabled }: { enabled: boolean }) {
  const { data: account } = useMe()
  const setOffline = useSetOfflineMode()
  const isAdmin = account?.role === 'admin'

  function toggle() {
    setOffline.mutate(!enabled, {
      onSuccess: (result) => {
        toast.success(
          result.offline_mode
            ? 'Offline mode is on. New runs make no external calls.'
            : 'Offline mode is off. New runs may use threat intelligence and the LLM.',
        )
      },
      onError: (error) => {
        showErrorToast('Could not change offline mode', error)
      },
    })
  }

  return (
    <section
      className="flex items-start justify-between gap-6 rounded-xl border bg-card p-5"
      aria-labelledby="offline-title"
    >
      <div>
        <h2 id="offline-title" className="text-base font-semibold">
          Offline mode
        </h2>
        <p id="offline-description" className="mt-1 text-sm text-muted-foreground">
          Run investigations using only local models and cached results: no threat-intelligence
          lookups and no LLM calls.
        </p>
        {!isAdmin && (
          <p className="mt-1 text-xs text-muted-foreground">Only admins can change this.</p>
        )}
      </div>
      <button
        type="button"
        role="switch"
        aria-checked={enabled}
        aria-labelledby="offline-title"
        aria-describedby="offline-description"
        disabled={!isAdmin || setOffline.isPending}
        onClick={toggle}
        className={cn(
          'relative mt-1 inline-flex h-5 w-9 shrink-0 items-center rounded-full border transition-colors duration-150 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none disabled:cursor-not-allowed disabled:opacity-60',
          enabled ? 'bg-primary' : 'bg-surface-3',
        )}
      >
        <span
          aria-hidden
          className={cn(
            'size-3.5 rounded-full bg-background shadow transition-transform duration-150',
            enabled ? 'translate-x-4' : 'translate-x-0.5',
          )}
        />
      </button>
    </section>
  )
}
