/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** Backend origin. Empty means same-origin (dev proxy or reverse proxy in production). */
  readonly VITE_API_BASE_URL?: string
  /** '1' in test builds: exposes `window.__graphProbe()` for the end-to-end tests. */
  readonly VITE_GRAPH_PROBE?: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
