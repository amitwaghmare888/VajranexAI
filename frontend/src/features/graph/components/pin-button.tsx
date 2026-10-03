import { Pin, PinOff } from 'lucide-react'

import { Button } from '@/shared/ui/button'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/shared/ui/tooltip'

import type { Pins } from '../lib/use-pins'

/** Pin or Unpin the inspected node: a pinned node stays put while the rest of the graph moves. */
export function PinButton({ nodeKey, pins }: { nodeKey: string; pins: Pins }) {
  const pinned = pins.pinned.has(nodeKey)
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <Button
          variant="outline"
          size="sm"
          className="ml-auto"
          onClick={() => {
            pins.setPin(nodeKey, !pinned)
          }}
        >
          {pinned ? <PinOff aria-hidden /> : <Pin aria-hidden />}
          {pinned ? 'Unpin' : 'Pin'}
        </Button>
      </TooltipTrigger>
      <TooltipContent className="max-w-56">
        {pinned
          ? 'Release the node into the layout. Double-clicking it on the canvas does the same.'
          : 'Keep the node where it is while the rest moves. Shift+drag on the canvas pins too.'}
      </TooltipContent>
    </Tooltip>
  )
}
