import { toast } from 'sonner'

import { useMe } from '@/features/auth'
import { showErrorToast } from '@/shared/ui/error-toast'
import { Switch } from '@/shared/ui/switch'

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
      <Switch
        checked={enabled}
        onCheckedChange={toggle}
        aria-labelledby="offline-title"
        aria-describedby="offline-description"
        disabled={!isAdmin || setOffline.isPending}
        className="mt-1"
      />
    </section>
  )
}
