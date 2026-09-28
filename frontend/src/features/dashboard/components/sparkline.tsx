import { cn } from '@/shared/lib/utils'

const WIDTH = 80
const HEIGHT = 24
// Room for the end dot (radius 2.5) and the stroke.
const PAD = 3

/** Points of `values` scaled into the viewBox; a flat series sits on the middle line. */
function points(values: number[]): [number, number][] {
  const min = Math.min(...values)
  const span = Math.max(...values) - min
  const step = values.length > 1 ? (WIDTH - 2 * PAD) / (values.length - 1) : 0
  return values.map((value, index) => [
    PAD + index * step,
    span === 0 ? HEIGHT / 2 : HEIGHT - PAD - ((value - min) / span) * (HEIGHT - 2 * PAD),
  ])
}

/** Smooth path: each segment is a cubic curve with horizontal tangents (never overshoots). */
function smoothPath(pts: [number, number][]): string {
  return pts
    .map(([x, y], index) => {
      if (index === 0) return `M${String(x)} ${String(y)}`
      const [px, py] = pts[index - 1] ?? [x, y]
      const mid = (px + x) / 2
      return `C${String(mid)} ${String(py)} ${String(mid)} ${String(y)} ${String(x)} ${String(y)}`
    })
    .join(' ')
}

interface SparklineProps {
  values: number[]
  /** Accessible summary, e.g. "Trend over the last 30 days: from 18 to 24". */
  label: string
  /** Text colour class; the line and dot use `currentColor`. */
  className?: string
}

/** Trend line of a KPI (80x24), with a dot on the latest value. */
export function Sparkline({ values, label, className }: SparklineProps) {
  if (values.length === 0) return null
  const pts = points(values)
  const [lastX, lastY] = pts[pts.length - 1] ?? [0, 0]
  return (
    <svg
      role="img"
      aria-label={label}
      viewBox={`0 0 ${String(WIDTH)} ${String(HEIGHT)}`}
      fill="none"
      className={cn('h-full w-full overflow-visible', className)}
    >
      <path
        d={smoothPath(pts)}
        stroke="currentColor"
        strokeWidth={1.75}
        strokeLinecap="round"
        strokeLinejoin="round"
        vectorEffect="non-scaling-stroke"
      />
      <circle cx={lastX} cy={lastY} r={2.5} fill="currentColor" />
    </svg>
  )
}
