/** Static metadata attached to each route (`handle`), read by the top bar breadcrumb. */
export interface RouteHandle {
  title: string
}

export function isRouteHandle(value: unknown): value is RouteHandle {
  return (
    typeof value === 'object' &&
    value !== null &&
    'title' in value &&
    typeof value.title === 'string'
  )
}
