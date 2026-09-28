import { IntegrationsLoader } from './integrations-loader'
import { OfflineModeCard } from './offline-mode-card'

/** Settings > Offline mode: the same switch as on the Integrations section. */
export function OfflineModeSection() {
  return (
    <IntegrationsLoader>
      {(data) => <OfflineModeCard enabled={data.offline_mode} />}
    </IntegrationsLoader>
  )
}
