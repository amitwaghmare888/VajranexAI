import { AtSign, Globe, Landmark, Link2, Phone, Server, type LucideIcon } from 'lucide-react'
import { Link } from 'react-router'

import { MonoText } from '@/shared/ui/mono-text'

import type { ReusedIdentifier } from '../types'

const ICON: Partial<Record<string, LucideIcon>> = {
  Phone,
  Email: AtSign,
  URL: Link2,
  Domain: Globe,
  Account: Landmark,
  IP: Server,
}

/** Identifiers shared by two or more cases (phones masked, links defanged by the backend). */
export function ReusedIdentifiers({ items }: { items: ReusedIdentifier[] }) {
  return (
    <section aria-labelledby="reused-title" className="flex flex-col rounded-xl border bg-card p-5">
      <div className="flex items-baseline justify-between">
        <h2 id="reused-title" className="text-base font-semibold">
          Most reused identifiers
        </h2>
        {items.length > 0 && (
          <span className="font-mono text-xs text-muted-foreground">Top {items.length}</span>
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
        <ul className="mt-4 divide-y">
          {items.map((item) => {
            const Icon = ICON[item.type] ?? Link2
            const [latest] = item.case_ids
            return (
              <li
                key={`${item.type}:${item.safe_value}`}
                className="flex items-center gap-3 py-2.5"
              >
                <span className="flex size-7 shrink-0 items-center justify-center rounded-md border bg-surface-2 text-muted-foreground">
                  <Icon className="size-3.5" aria-label={item.type} />
                </span>
                <MonoText className="min-w-0 flex-1 truncate text-[13px]" title={item.safe_value}>
                  {item.safe_value}
                </MonoText>
                <span className="font-mono text-xs whitespace-nowrap text-muted-foreground">
                  {item.case_count} cases
                </span>
                {latest && (
                  <Link
                    to={`/cases/${latest}`}
                    className="text-xs text-primary hover:underline"
                    aria-label={`View the latest case with ${item.type} ${item.safe_value}`}
                  >
                    View
                  </Link>
                )}
              </li>
            )
          })}
        </ul>
      )}
    </section>
  )
}
