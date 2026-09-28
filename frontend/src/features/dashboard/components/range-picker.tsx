import { CalendarDays, ChevronDown } from 'lucide-react'

import { Button } from '@/shared/ui/button'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuTrigger,
} from '@/shared/ui/dropdown-menu'

import { formatRangeDates, RANGE_OPTIONS, useDashboardRange } from '../lib/range'

/** Date range of the dashboard ("Aug 25, 2026 – Sep 24, 2026"), kept in the URL. */
export function RangePicker() {
  const [range, setRange] = useDashboardRange()
  const option = RANGE_OPTIONS.find((item) => item.value === range)
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button variant="secondary" aria-label={`Date range: ${option?.label ?? range}`}>
          <CalendarDays className="text-muted-foreground" aria-hidden />
          <span className="tabular-nums">{formatRangeDates(range)}</span>
          <ChevronDown className="text-tertiary" aria-hidden />
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" sideOffset={6} className="w-44">
        <DropdownMenuRadioGroup
          value={range}
          onValueChange={(value) => {
            const next = RANGE_OPTIONS.find((item) => item.value === value)
            if (next) setRange(next.value)
          }}
        >
          {RANGE_OPTIONS.map((item) => (
            <DropdownMenuRadioItem key={item.value} value={item.value}>
              {item.label}
            </DropdownMenuRadioItem>
          ))}
        </DropdownMenuRadioGroup>
      </DropdownMenuContent>
    </DropdownMenu>
  )
}
