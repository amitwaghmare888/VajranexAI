import { Copy, Globe, Link2, Mail, Phone, Server, Wallet, type LucideIcon } from 'lucide-react'
import { Link } from 'react-router'
import { toast } from 'sonner'

import { MonoText } from '@/shared/ui/mono-text'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/shared/ui/tooltip'

import type { ReusedIdentifier } from '../types'

const ICON: Partial<Record<string, LucideIcon>> = {
  Phone,
  Email: Mail,
  URL: Link2,
  Domain: Globe,
  Account: Wallet,
  IP: Server,
}

function copy(item: ReusedIdentifier) {
  navigator.clipboard.writeText(item.value).then(
    () => toast.success('Copied'),
    () => toast.error('Could not copy to the clipboard'),
  )
}

/** Identifiers shared by two or more cases active in the period (phones masked, links
 * defanged by the backend; the copy button copies the full value). */
export function ReusedIdentifiers({ items }: { items: ReusedIdentifier[] }) {
  return (
    <section aria-labelledby="reused-title" className="flex flex-col rounded-xl border bg-card p-4">
      <div className="mb-3 flex items-baseline justify-between">
        <h2 id="reused-title" className="text-base font-semibold">
          Most reused identifiers
        </h2>
        {items.length > 0 && <span className="font-mono text-[11px] text-tertiary">Top 4</span>}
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
        <ul className="divide-y border-y">
          {items.map((item) => (
            <IdentifierRow key={item.key} item={item} />
          ))}
        </ul>
      )}
    </section>
  )
}

function IdentifierRow({ item }: { item: ReusedIdentifier }) {
  const Icon = ICON[item.type] ?? Link2
  const name = `${item.type} ${item.safe_value}`
  return (
    <li className="group flex items-center gap-2.5 py-2.5">
      <span className="flex size-6 shrink-0 items-center justify-center rounded border bg-surface-3 text-muted-foreground">
        <Icon className="size-3.5" aria-label={item.type} />
      </span>
      <MonoText className="min-w-0 flex-1 truncate text-xs text-foreground" title={item.safe_value}>
        {item.safe_value}
      </MonoText>
      <Tooltip>
        <TooltipTrigger asChild>
          <button
            type="button"
            onClick={() => {
              copy(item)
            }}
            aria-label={`Copy ${item.type}`}
            className="rounded p-0.5 text-tertiary opacity-0 transition-opacity group-hover:opacity-100 hover:text-foreground focus-visible:opacity-100 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none pointer-coarse:opacity-100"
          >
            <Copy className="size-3.5" aria-hidden />
          </button>
        </TooltipTrigger>
        <TooltipContent>Copy full value</TooltipContent>
      </Tooltip>
      <span className="rounded border bg-surface-3 px-1.5 py-0.5 font-mono text-[11px] whitespace-nowrap text-muted-foreground tabular-nums">
        {item.case_count} cases
      </span>
      <Link
        to={`/cases?entity=${encodeURIComponent(item.key)}`}
        className="rounded text-xs font-medium text-primary hover:underline focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
        aria-label={`View cases with ${name}`}
      >
        View
      </Link>
    </li>
  )
}
