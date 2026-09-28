import { Link2, TextCursorInput } from 'lucide-react'
import { useId, useState, type ReactNode } from 'react'

import { cn } from '@/shared/lib/utils'

const TABS = [
  { id: 'text', label: 'Paste text', icon: TextCursorInput },
  { id: 'urls', label: 'Add URLs', icon: Link2 },
] as const

/**
 * "Paste text" / "Add URLs" tabs (DESIGN.md 9.5). Both panels stay mounted, so form fields
 * keep their values when switching.
 */
export function EvidenceInputTabs({ text, urls }: { text: ReactNode; urls: ReactNode }) {
  const [tab, setTab] = useState<(typeof TABS)[number]['id']>('text')
  const base = useId()
  return (
    <div>
      <div role="tablist" aria-label="Evidence input" className="flex gap-1">
        {TABS.map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            type="button"
            role="tab"
            id={`${base}-${id}-tab`}
            aria-selected={tab === id}
            aria-controls={`${base}-${id}`}
            onClick={() => {
              setTab(id)
            }}
            className={cn(
              'flex h-8 items-center gap-2 rounded-lg px-3 text-sm transition-colors duration-150 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none',
              tab === id
                ? 'bg-surface-3 font-medium text-foreground'
                : 'text-muted-foreground hover:bg-surface-2 hover:text-foreground',
            )}
          >
            <Icon className="size-4" aria-hidden />
            {label}
          </button>
        ))}
      </div>
      {TABS.map(({ id }) => (
        <div
          key={id}
          role="tabpanel"
          id={`${base}-${id}`}
          aria-labelledby={`${base}-${id}-tab`}
          hidden={tab !== id}
          className="mt-3"
        >
          {id === 'text' ? text : urls}
        </div>
      ))}
    </div>
  )
}
