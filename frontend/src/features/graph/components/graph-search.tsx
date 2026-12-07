import { Search } from 'lucide-react'
import { useId, useState } from 'react'

import { cn } from '@/shared/lib/utils'
import { MonoText } from '@/shared/ui/mono-text'

import { searchNodes } from '../lib/graph-model'
import { typeLabel } from '../lib/palette'
import type { GraphNode } from '../types'

/**
 * Node search (combobox): type to list matching nodes, arrow keys to move, Enter or click to
 * jump to one. Escape clears.
 */
export function GraphSearch({
  nodes,
  onJump,
}: {
  nodes: readonly GraphNode[]
  onJump: (key: string) => void
}) {
  const id = useId()
  const [query, setQuery] = useState('')
  const [active, setActive] = useState(0)
  const results = searchNodes(nodes, query)
  const open = results.length > 0
  const jump = (node: GraphNode | undefined) => {
    if (!node) return
    onJump(node.key)
    setQuery('')
  }
  return (
    <div className="relative w-56">
      <Search
        className="pointer-events-none absolute top-1/2 left-2.5 size-3.5 -translate-y-1/2 text-muted-foreground"
        aria-hidden
      />
      <input
        role="combobox"
        aria-label="Search nodes"
        aria-expanded={open}
        aria-controls={`${id}-results`}
        aria-activedescendant={open ? `${id}-${String(active)}` : undefined}
        aria-autocomplete="list"
        placeholder="Search nodes…"
        value={query}
        onChange={(event) => {
          setQuery(event.target.value)
          setActive(0)
        }}
        onKeyDown={(event) => {
          if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
            event.preventDefault()
            const step = event.key === 'ArrowDown' ? 1 : -1
            setActive((current) => (current + step + results.length) % Math.max(results.length, 1))
          } else if (event.key === 'Enter') {
            event.preventDefault()
            jump(results[active])
          } else if (event.key === 'Escape') {
            setQuery('')
          }
        }}
        className="h-8 w-full rounded-lg border border-border bg-background pr-2 pl-8 font-mono text-xs placeholder:font-sans placeholder:text-tertiary focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
      />
      {open && (
        <ul
          id={`${id}-results`}
          role="listbox"
          aria-label="Matching nodes"
          className="absolute top-9 left-0 z-20 w-80 overflow-hidden rounded-lg border border-border material-popover p-1 shadow-lg shadow-black/25"
        >
          {results.map((node, index) => (
            <li
              key={node.key}
              id={`${id}-${String(index)}`}
              role="option"
              aria-selected={index === active}
              onMouseDown={(event) => {
                event.preventDefault() // keep focus in the input
                jump(node)
              }}
              onMouseEnter={() => {
                setActive(index)
              }}
              className={cn(
                'flex cursor-pointer items-center justify-between gap-3 rounded-md px-2 py-1.5 text-sm',
                index === active && 'bg-surface-3',
              )}
            >
              <MonoText truncate className="min-w-0">
                {node.label}
              </MonoText>
              <span className="shrink-0 text-xs text-muted-foreground">{typeLabel(node.type)}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
