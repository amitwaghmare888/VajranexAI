import type { LucideIcon } from 'lucide-react'

import { Button } from './button'
import { Tooltip, TooltipContent, TooltipTrigger } from './tooltip'

interface ComingSoonButtonProps {
  label: string
  icon?: LucideIcon
  /** When the action ships, e.g. "Sprint 1". Shown in the tooltip. */
  availableIn: string
}

/**
 * A primary action that is visible but not yet implemented.
 * The disabled button is wrapped in a focusable span so the tooltip still works for
 * keyboard and pointer users.
 */
export function ComingSoonButton({ label, icon: Icon, availableIn }: ComingSoonButtonProps) {
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <span tabIndex={0} className="rounded-lg">
          <Button disabled aria-disabled>
            {Icon ? <Icon aria-hidden /> : null}
            {label}
          </Button>
        </span>
      </TooltipTrigger>
      <TooltipContent>Available in {availableIn}</TooltipContent>
    </Tooltip>
  )
}
