/** Static metadata attached to each route (`handle`), read by the top bar breadcrumb. */
export interface RouteHandle {
  title: string
  /** Section the page belongs to, shown as a link before the title ("Cases / VX-2026-0001"). */
  parent?: { title: string; to: string }
}

export function isRouteHandle(value: unknown): value is RouteHandle {
  return (
    typeof value === 'object' &&
    value !== null &&
    'title' in value &&
    typeof value.title === 'string'
  )
}
