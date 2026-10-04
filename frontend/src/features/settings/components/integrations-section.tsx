import { Lock, RefreshCw } from 'lucide-react'

import { cn } from '@/shared/lib/utils'
import { Button } from '@/shared/ui/button'
import { MonoText } from '@/shared/ui/mono-text'

import { useIntegrations } from '../api'
import { sourceStatus, usageText, type Tone } from '../source-status'
import type { Integrations } from '../types'
import { IntegrationsLoader } from './integrations-loader'
import { OfflineModeCard } from './offline-mode-card'
import { StatusText } from './status-text'

const CARD = 'rounded-xl border bg-card p-5'
const UNAVAILABLE = { label: 'Unavailable', tone: 'degraded' } as const
const CHECK: Record<string, { label: string; tone: Tone }> = {
  ok: { label: 'Connected', tone: 'online' },
  disabled: { label: 'Off', tone: 'muted' },
  unavailable: UNAVAILABLE,
  fail: { label: 'Failing', tone: 'degraded' },
}
// The decision model runs in the backend: "ok" means it is the one answering.
const DECISION_CHECK: Record<string, { label: string; tone: Tone }> = {
  ...CHECK,
  ok: { label: 'Active', tone: 'online' },
}
const BACKEND: Record<string, string> = {
  rules: 'Rules backend',
  laya: 'Laya multilingual',
  llm: 'LLM via the gateway',
}

/** Settings > Integrations (Stitch settings screen): gateway, decision model, sources. */
export function IntegrationsSection() {
  return <IntegrationsLoader>{(data) => <IntegrationsCards data={data} />}</IntegrationsLoader>
}

function IntegrationsCards({ data }: { data: Integrations }) {
  const { refetch, isFetching } = useIntegrations()
  return (
    <div className="space-y-4">
      <section className={CARD} aria-labelledby="gateway-title">
        <h2 id="gateway-title" className="text-base font-semibold">
          AI gateway
        </h2>
        <div className="mt-3 flex flex-wrap items-center gap-3 text-sm">
          <span className="font-medium">OmniRoute</span>
          <StatusText {...(CHECK[data.ai_gateway.status] ?? UNAVAILABLE)} />
          <MonoText className="text-xs text-muted-foreground">{data.ai_gateway_endpoint}</MonoText>
          <Button
            variant="outline"
            size="sm"
            className="ml-auto"
            disabled={isFetching}
            onClick={() => void refetch()}
          >
            <RefreshCw className={cn(isFetching && 'animate-spin')} aria-hidden />
            Test connection
          </Button>
        </div>
        {data.ai_gateway.detail && (
          <p className="mt-1 text-xs text-muted-foreground">{data.ai_gateway.detail}</p>
        )}
      </section>
      <section className={CARD} aria-labelledby="decision-title">
        <h2 id="decision-title" className="text-base font-semibold">
          Decision model
        </h2>
        <div className="mt-3 flex flex-wrap items-center gap-3 text-sm">
          <span className="font-medium">
            {BACKEND[data.decision_backend_active] ?? data.decision_backend_active}
          </span>
          <StatusText {...(DECISION_CHECK[data.decision_model.status] ?? UNAVAILABLE)} />
          {data.decision_backend_active !== 'llm' && (
            <span className="text-xs text-muted-foreground">Runs locally</span>
          )}
        </div>
        {data.decision_model.detail && (
          <p className="mt-1 text-xs text-muted-foreground">{data.decision_model.detail}</p>
        )}
      </section>
      <section className={CARD} aria-labelledby="ti-title">
        <h2 id="ti-title" className="text-base font-semibold">
          Threat intelligence sources
        </h2>
        <ul className="mt-2 divide-y" aria-label="Threat intelligence sources">
          {data.threat_intel.map((source) => (
            <li key={source.source} className="flex flex-wrap items-center gap-3 py-2.5 text-sm">
              <span className="font-medium">{source.label}</span>
              <span className="text-xs text-muted-foreground">
                {source.configured ? 'Key configured' : 'No key'}
              </span>
              <StatusText {...sourceStatus(source)} />
              <MonoText className="ml-auto text-xs text-muted-foreground">
                {usageText(source)}
              </MonoText>
            </li>
          ))}
        </ul>
        <p className="mt-2 flex items-center gap-2 border-t pt-3 text-xs text-muted-foreground">
          <Lock className="size-3.5 shrink-0" aria-hidden />
          API keys are set on the server only and are never shown here.
        </p>
      </section>
      <OfflineModeCard enabled={data.offline_mode} />
    </div>
  )
}
