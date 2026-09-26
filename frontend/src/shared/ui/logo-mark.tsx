import { useId, type CSSProperties } from 'react'

import { cn } from '@/shared/lib/utils'

/** At or below this size (px) the thin facet lines blur into noise, so they are left out. */
export const LOGO_SIMPLE_MAX_SIZE = 20

interface LogoMarkProps {
  /** Rendered width and height in px. */
  size?: number
  /** Accessible name. Ignored when `decorative` is set. */
  label?: string
  /** Hide from assistive technology when the product name is already next to the mark. */
  decorative?: boolean
  className?: string
}

/**
 * The VAJRANEX vajra mark (brand master: docs/brand/vajra-mark.svg): an indigo rounded square
 * with a white faceted diamond and a cyan core. Gradient ids come from `useId`, so any number of
 * marks can share a page. Size is set inline because some containers (the sidebar menu button)
 * force a size on descendant SVGs.
 */
export function LogoMark({
  size = 32,
  label = 'VAJRANEX AI',
  decorative = false,
  className,
}: LogoMarkProps) {
  const uid = useId().replace(/[^A-Za-z0-9_-]/g, '')
  const bg = `vx-mark-bg-${uid}`
  const sheen = `vx-mark-sheen-${uid}`
  const simple = size <= LOGO_SIMPLE_MAX_SIZE
  const style: CSSProperties = { width: size, height: size }
  const a11y = decorative
    ? { 'aria-hidden': true as const }
    : { role: 'img' as const, 'aria-label': label }

  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      viewBox="0 0 64 64"
      width={size}
      height={size}
      style={style}
      className={cn('shrink-0', className)}
      data-variant={simple ? 'simple' : 'full'}
      focusable="false"
      {...a11y}
    >
      <defs>
        <linearGradient id={bg} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#6D70F5" />
          <stop offset="1" stopColor="#4F46E5" />
        </linearGradient>
        <linearGradient id={sheen} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#FFFFFF" stopOpacity=".18" />
          <stop offset=".5" stopColor="#FFFFFF" stopOpacity="0" />
        </linearGradient>
      </defs>
      <rect width="64" height="64" rx="14" fill={`url(#${bg})`} />
      <rect width="64" height="64" rx="14" fill={`url(#${sheen})`} />
      {!simple && (
        <rect
          data-part="edge"
          x=".5"
          y=".5"
          width="63"
          height="63"
          rx="13.5"
          fill="none"
          stroke="#FFFFFF"
          strokeOpacity=".14"
        />
      )}
      <path d="M32 11 L46 26 L32 53 L18 26 Z" fill="#FFFFFF" />
      <path d="M18 26 H46" stroke="#4F46E5" strokeWidth={simple ? 3 : 2.5} />
      <path d="M25 26 L32 11 L39 26 L32 53 Z" fill="#4F46E5" fillOpacity=".22" />
      {!simple && (
        <>
          <path
            data-part="facet"
            d="M25 26 L32 53"
            stroke="#4F46E5"
            strokeOpacity=".45"
            strokeWidth="1.5"
          />
          <path
            data-part="facet"
            d="M39 26 L32 53"
            stroke="#4F46E5"
            strokeOpacity=".45"
            strokeWidth="1.5"
          />
        </>
      )}
      <circle cx="32" cy="26" r={simple ? 4 : 3.2} fill="#67E8F9" />
    </svg>
  )
}
