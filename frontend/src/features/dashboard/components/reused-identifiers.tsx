import { Copy, Link2 } from 'lucide-react'
import { Link } from 'react-router'

import { entityPath } from '@/features/graph'
import { copyToClipboard } from '@/shared/lib/copy'
import { MonoText } from '@/shared/ui/mono-text'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/shared/ui/tooltip'

import type { ReusedIdentifier } from '../types'

const BADGE_LABEL: Partial<Record<string, string>> = {
  Account: 'UPI',
  Phone: 'PHONE',
  Domain: 'DOMAIN',
  URL: 'URL',
  Email: 'EMAIL',
  IP: 'IP',
}

/** Identifiers shared by two or more cases active in the period (phones masked, links
 * defanged by the backend; the copy button copies the full value). */
export function ReusedIdentifiers({ items }: { items: ReusedIdentifier[] }) {
  return (
    <section aria-labelledby="reused-title" className="dash-card flex flex-col justify-between p-5">
      <div>
        <div className="mb-3 flex items-baseline justify-between">
          <h2 id="reused-title" className="text-sm font-semibold text-white">
            Most reused identifiers
          </h2>
          {items.length > 0 && (
            <span className="font-mono text-[11px] text-zinc-500 tabular-nums">
              {items.length} shared
            </span>
          )}
        </div>
        {items.length === 0 ? (
          <div className="flex flex-1 flex-col items-center justify-center gap-3 py-8 text-center">
            <div className="flex size-9 items-center justify-center rounded-lg border bg-surface-2 text-muted-foreground">
              <Link2 className="size-4" aria-hidden />
            </div>
            <p className="max-w-60 text-[13px] text-muted-foreground">
              Phones, UPI IDs and domains shared by two or more cases appear here.
            </p>
          </div>
        ) : (
          <ul className="space-y-2.5">
            {items.map((item) => (
              <IdentifierRow key={item.key} item={item} />
            ))}
          </ul>
        )}
      </div>
      {items.length > 0 ? (
        <div className="mt-4 border-t border-white/[0.06] pt-3 text-[11px] text-zinc-500">
          Copy any identifier or open its entity profile.
        </div>
      ) : null}
    </section>
  )
}

function IdentifierRow({ item }: { item: ReusedIdentifier }) {
  const badge = BADGE_LABEL[item.type] ?? item.type.toUpperCase()
  const name = `${item.type} ${item.safe_value}`
  return (
    <li className="group flex items-center justify-between gap-2.5 rounded-lg border border-white/[0.07] bg-[#090C0A] p-2.5 transition hover:bg-white/[0.04]">
      <div className="flex min-w-0 flex-1 items-center gap-2.5">
        <span className="shrink-0 rounded bg-white/[0.06] px-1.5 py-0.5 font-mono text-[10px] text-emerald-400">
          {badge}
        </span>
        <MonoText className="min-w-0 flex-1 truncate text-xs text-zinc-200" title={item.safe_value}>
          {item.safe_value}
        </MonoText>
      </div>
      <Tooltip>
        <TooltipTrigger asChild>
          <button
            type="button"
            onClick={() => {
              copyToClipboard(item.value)
            }}
            aria-label={`Copy ${item.type}`}
            className="rounded p-0.5 text-tertiary opacity-0 transition-opacity group-hover:opacity-100 hover:text-foreground focus-visible:opacity-100 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none pointer-coarse:opacity-100"
          >
            <Copy className="size-3.5" aria-hidden />
          </button>
        </TooltipTrigger>
        <TooltipContent>Copy full value</TooltipContent>
      </Tooltip>
      <span className="shrink-0 font-mono text-[11px] whitespace-nowrap text-zinc-400 tabular-nums">
        {item.case_count} cases
      </span>
      <Link
        to={entityPath(item.key)}
        className="rounded text-xs font-medium text-emerald-400 hover:text-emerald-300 hover:underline focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
        aria-label={`View the profile of ${name}`}
      >
        View
      </Link>
    </li>
  )
}
