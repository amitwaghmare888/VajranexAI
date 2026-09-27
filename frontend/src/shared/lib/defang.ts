/** Defang links so they never render as clickable in evidence views (technova[.]in). */
export function defang(value: string): string {
  return value.replace(/^http/i, 'hxxp').replace(/\.(?=[^./]+(?:\/|$))/g, '[.]')
}
