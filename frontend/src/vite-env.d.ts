/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** Backend origin. Empty means same-origin (dev proxy or reverse proxy in production). */
  readonly VITE_API_BASE_URL?: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
