import '@testing-library/jest-dom/vitest'

import { cleanup, configure } from '@testing-library/react'
import { afterEach } from 'vitest'

// Routes are lazy chunks: the first findBy* in a file waits for cold dynamic imports. In the full
// suite on the 8 GB laptop these took up to 5.7 s (the graph route pulls in the graph feature),
// so findBy* waits up to 10 s; a test that really fails still fails, only later.
configure({ asyncUtilTimeout: 10_000 })

afterEach(() => {
  cleanup()
})

// jsdom does not implement ResizeObserver; Radix popper content (tooltips, menus) needs it.
if (typeof globalThis.ResizeObserver !== 'function') {
  globalThis.ResizeObserver = class {
    observe(): void {
      /* no layout in jsdom */
    }
    unobserve(): void {
      /* no layout in jsdom */
    }
    disconnect(): void {
      /* no layout in jsdom */
    }
  }
}

// jsdom has no canvas: return no context (the sign-in globe then skips drawing) instead of
// logging "Not implemented" for every render.
HTMLCanvasElement.prototype.getContext = () => null

// jsdom does not implement scrollIntoView; cmdk scrolls the selected command into view.
if (typeof Element.prototype.scrollIntoView !== 'function') {
  Element.prototype.scrollIntoView = () => undefined
}

// jsdom does not implement matchMedia; the sidebar's mobile breakpoint hook needs it.
if (typeof window.matchMedia !== 'function') {
  Object.defineProperty(window, 'matchMedia', {
    writable: true,
    value: (query: string): MediaQueryList => ({
      matches: false,
      media: query,
      onchange: null,
      addListener: () => undefined,
      removeListener: () => undefined,
      addEventListener: () => undefined,
      removeEventListener: () => undefined,
      dispatchEvent: () => false,
    }),
  })
}
