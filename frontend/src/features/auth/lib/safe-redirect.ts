const DEFAULT_AFTER_SIGN_IN = '/dashboard'

/**
 * Validate a `?next=` value before navigating to it after sign-in.
 * Only same-app absolute paths are allowed (`/cases/1`), never `//evil.com` or `https://...`,
 * so the sign-in page cannot be used as an open redirect.
 */
export function safeRedirectPath(next: string | null | undefined): string {
  // Browsers treat `/\evil.com` like `//evil.com` (protocol-relative), so reject both.
  if (!next?.startsWith('/') || next.startsWith('//') || next.startsWith('/\\')) {
    return DEFAULT_AFTER_SIGN_IN
  }
  if (next.startsWith('/sign-in') || next.startsWith('/sign-up')) return DEFAULT_AFTER_SIGN_IN
  return next
}

/** `/sign-in?next=<current location>` for the route guard. */
export function signInPathFor(location: { pathname: string; search: string; hash: string }) {
  const next = `${location.pathname}${location.search}${location.hash}`
  return `/sign-in?next=${encodeURIComponent(next)}`
}
