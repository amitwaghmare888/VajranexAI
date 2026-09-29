/** Extra fields of an investigation event (see backend InvestigationEventOut). */
export interface EventExtras {
  duration_ms?: number
  done?: number
  total?: number
  stage?: { current: string | null; reached: string[] }
}

/**
 * Stand-in for the browser `EventSource`: records the latest instance so a test can push SSE
 * `progress` events into the page with `emit`.
 */
export class FakeEventSource {
  static last: FakeEventSource | undefined
  listeners: ((event: MessageEvent<string>) => void)[] = []
  closed = false
  readonly url: string
  constructor(url: string) {
    this.url = url
    FakeEventSource.last = this
  }
  addEventListener(_type: string, listener: (event: MessageEvent<string>) => void) {
    this.listeners.push(listener)
  }
  removeEventListener() {
    this.listeners = []
  }
  close() {
    this.closed = true
  }
  emit(seq: number, node: string, status: string, message = '', extras?: number | EventExtras) {
    const more = typeof extras === 'number' ? { duration_ms: extras } : extras
    const data = JSON.stringify({
      seq,
      node,
      status,
      message,
      created_at: new Date().toISOString(), // the event just happened
      ...more,
    })
    for (const listener of this.listeners) listener(new MessageEvent('progress', { data }))
  }
}

/** The latest FakeEventSource, or a failure when the page opened none. */
export function lastEventSource(): FakeEventSource {
  const source = FakeEventSource.last
  if (!source) throw new Error('no event source')
  return source
}
