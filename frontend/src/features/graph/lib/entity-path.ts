/** `/entities/<key>`: the entity profile route for a node key ("Phone:+919876543210"). */
export function entityPath(key: string): string {
  return `/entities/${encodeURIComponent(key)}`
}
