import { ChevronDown, List, Share2 } from 'lucide-react'
import type { ReactNode } from 'react'

import { cn } from '@/shared/lib/utils'
import { Button } from '@/shared/ui/button'
import {
  DropdownMenu,
  DropdownMenuCheckboxItem,
  DropdownMenuContent,
  DropdownMenuTrigger,
} from '@/shared/ui/dropdown-menu'
import { Switch } from '@/shared/ui/switch'

import { typeLabel } from '../lib/palette'
import type { GraphNode } from '../types'
import { GraphSearch } from './graph-search'

export type GraphScope = 'local' | 'global'
export type GraphMode = 'graph' | 'list'

export interface ToolbarState {
  hiddenTypes: ReadonlySet<string>
  crossCase: boolean
  labels: boolean
  physics: boolean
  mode: GraphMode
}

export interface GraphToolbarProps {
  nodes: readonly GraphNode[]
  shownCount?: number
  linkCount?: number
  types: readonly string[]
  state: ToolbarState
  onChange: (next: Partial<ToolbarState>) => void
  onJump: (key: string) => void
  /** Case graphs only: Local (this case, by depth) or Global (the workspace). */
  scope?: { value: GraphScope; onChange: (scope: GraphScope) => void }
  /** Case graphs in Local scope (1 to 3 case hops) and neighbourhoods (1 to 2 hops). */
  depth?: { value: number; max: number; onChange: (depth: number) => void; hint: string }
}

/** Floating obsidian toolbar over the graph: search, type filter, depth, scope, toggles, telemetry. */
export function GraphToolbar({
  nodes,
  shownCount,
  linkCount,
  types,
  state,
  onChange,
  onJump,
  scope,
  depth,
}: GraphToolbarProps) {
  const shownTypes = types.filter((type) => !state.hiddenTypes.has(type)).length
  return (
    <div
      role="toolbar"
      aria-label="Graph tools"
      className="pointer-events-auto flex w-fit max-w-full flex-wrap items-center gap-2 rounded-xl border border-border material-popover p-2 shadow-lg shadow-black/25"
    >
      <GraphSearch nodes={nodes} onJump={onJump} />
      <DropdownMenu>
        <DropdownMenuTrigger asChild>
          <Button variant="outline" size="sm" className="border-border">
            Types{' '}
            {shownTypes < types.length ? (
              <span className="font-mono text-[11px] tabular-nums">
                {String(shownTypes)}/{String(types.length)}
              </span>
            ) : (
              ''
            )}
            <ChevronDown aria-hidden />
          </Button>
        </DropdownMenuTrigger>
        <DropdownMenuContent className="w-48">
          {types.map((type) => (
            <DropdownMenuCheckboxItem
              key={type}
              checked={!state.hiddenTypes.has(type)}
              onSelect={(event) => {
                event.preventDefault() // keep the menu open while toggling several types
              }}
              onCheckedChange={(checked) => {
                const hidden = new Set(state.hiddenTypes)
                if (checked) hidden.delete(type)
                else hidden.add(type)
                onChange({ hiddenTypes: hidden })
              }}
            >
              {typeLabel(type)}
            </DropdownMenuCheckboxItem>
          ))}
        </DropdownMenuContent>
      </DropdownMenu>
      {scope && (
        <Segmented
          label="Graph scope"
          value={scope.value}
          options={[
            ['local', 'Local'],
            ['global', 'Global'],
          ]}
          onChange={scope.onChange}
        />
      )}
      {depth && (
        <label className="flex items-center gap-2 px-1 text-xs text-muted-foreground">
          Depth
          <input
            type="range"
            min={1}
            max={depth.max}
            step={1}
            value={depth.value}
            onChange={(event) => {
              depth.onChange(Number(event.target.value))
            }}
            aria-valuetext={`${String(depth.value)} (${depth.hint})`}
            className="w-16 accent-foreground"
          />
          <span className="w-2 font-mono text-foreground tabular-nums">{depth.value}</span>
        </label>
      )}
      {scope?.value === 'local' && (
        <Toggle
          label="Linked Cases"
          checked={state.crossCase}
          onChange={(crossCase) => {
            onChange({ crossCase })
          }}
        />
      )}
      <Toggle
        label="Labels"
        checked={state.labels}
        onChange={(labels) => {
          onChange({ labels })
        }}
      />
      <Toggle
        label="Physics"
        checked={state.physics}
        onChange={(physics) => {
          onChange({ physics })
        }}
      />
      <Segmented
        label="View"
        value={state.mode}
        options={[
          ['graph', <Icon key="g" icon={<Share2 aria-hidden />} text="Graph" />],
          ['list', <Icon key="l" icon={<List aria-hidden />} text="List" />],
        ]}
        onChange={(mode) => {
          onChange({ mode })
        }}
      />
      {shownCount !== undefined && linkCount !== undefined && (
        <span className="hidden items-center gap-1.5 rounded-md border border-border bg-background px-2 py-1 font-mono text-[11px] text-muted-foreground tabular-nums xl:inline-flex">
          <span className="text-primary">{shownCount}</span>N
          <span aria-hidden className="text-tertiary">
            ·
          </span>
          <span className="text-foreground">{linkCount}</span>E
        </span>
      )}
    </div>
  )
}

function Icon({ icon, text }: { icon: ReactNode; text: string }) {
  return (
    <span className="flex items-center gap-1 [&_svg]:size-3.5">
      {icon}
      {text}
    </span>
  )
}

function Toggle({
  label,
  checked,
  onChange,
}: {
  label: string
  checked: boolean
  onChange: (checked: boolean) => void
}) {
  return (
    <span className="flex items-center gap-1.5 text-xs text-muted-foreground">
      {label}
      <Switch checked={checked} onCheckedChange={onChange} aria-label={label} />
    </span>
  )
}

function Segmented<T extends string>({
  label,
  value,
  options,
  onChange,
}: {
  label: string
  value: T
  options: [T, ReactNode][]
  onChange: (value: T) => void
}) {
  return (
    <div role="radiogroup" aria-label={label} className="flex rounded-lg border bg-surface-3 p-0.5">
      {options.map(([option, text]) => (
        <button
          key={option}
          type="button"
          role="radio"
          aria-checked={value === option}
          onClick={() => {
            onChange(option)
          }}
          className={cn(
            'rounded-md px-2 py-0.5 text-xs text-muted-foreground focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none',
            value === option && 'bg-surface-1 text-foreground shadow-sm',
          )}
        >
          {text}
        </button>
      ))}
    </div>
  )
}
