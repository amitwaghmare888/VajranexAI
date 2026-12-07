export interface LogoMarkProps {
  size?: number
  label?: string
  decorative?: boolean
  className?: string
}

/**
 * Geometric V brand mark for VajraNex AI.
 */
export function LogoMark({
  size = 24,
  label = 'VajraNex AI',
  decorative = false,
  className,
}: LogoMarkProps) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      role={decorative ? undefined : 'img'}
      aria-label={decorative ? undefined : label}
      aria-hidden={decorative ? true : undefined}
      className={['shrink-0 text-emerald-400', className].filter(Boolean).join(' ')}
    >
      <path d="M3 5L12 20L21 5H16.8L12 13.2L7.2 5H3Z" fill="currentColor" />
    </svg>
  )
}
