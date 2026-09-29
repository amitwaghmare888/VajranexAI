const DATE = new Intl.DateTimeFormat('en-IN', { day: 'numeric', month: 'short', year: 'numeric' })
const DATE_TIME = new Intl.DateTimeFormat('en-IN', {
  day: 'numeric',
  month: 'short',
  hour: '2-digit',
  minute: '2-digit',
})

/** "27 Sept 2026". */
export function formatDate(iso: string): string {
  return DATE.format(new Date(iso))
}

/** "27 Sept, 03:30 pm". */
export function formatDateTime(iso: string): string {
  return DATE_TIME.format(new Date(iso))
}
