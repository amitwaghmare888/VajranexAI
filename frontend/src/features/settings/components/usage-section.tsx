import { MonoText } from '@/shared/ui/mono-text'

import { sourceStatus, usageText } from '../source-status'
import { IntegrationsLoader } from './integrations-loader'
import { StatusText } from './status-text'

const TH = 'px-2 py-2 font-medium'

/** Settings > Usage: calls against each source's free budget, cache hits and failures. */
export function UsageSection() {
  return (
    <IntegrationsLoader>
      {(data) => (
        <section className="rounded-xl border bg-card" aria-labelledby="usage-title">
          <div className="border-b px-5 py-4">
            <h2 id="usage-title" className="text-base font-semibold">
              Threat-intelligence usage
            </h2>
            <p className="text-[13px] text-muted-foreground">
              Live calls in the current budget period. Lookups stop at 90% of a budget; answers
              cached in the last 24 hours cost nothing.
            </p>
          </div>
          <table className="w-full text-sm">
            <thead className="text-left text-xs text-muted-foreground">
              <tr className="border-b">
                <th scope="col" className={`${TH} pl-5`}>
                  Source
                </th>
                <th scope="col" className={TH}>
                  Used
                </th>
                <th scope="col" className={`${TH} text-right`}>
                  Cache hits
                </th>
                <th scope="col" className={`${TH} text-right`}>
                  Failures
                </th>
                <th scope="col" className={`${TH} pr-5`}>
                  Status
                </th>
              </tr>
            </thead>
            <tbody className="divide-y">
              {data.threat_intel.map((source) => (
                <tr key={source.source}>
                  <th scope="row" className="px-5 py-2.5 text-left font-medium">
                    {source.label}
                  </th>
                  <td className="px-2 py-2.5">
                    <MonoText className="text-xs">{usageText(source)}</MonoText>
                  </td>
                  <td className="px-2 py-2.5 text-right font-mono text-xs tabular-nums">
                    {source.cache_hits}
                  </td>
                  <td className="px-2 py-2.5 text-right font-mono text-xs tabular-nums">
                    {source.failures}
                  </td>
                  <td className="px-2 py-2.5 pr-5">
                    <StatusText {...sourceStatus(source)} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      )}
    </IntegrationsLoader>
  )
}
