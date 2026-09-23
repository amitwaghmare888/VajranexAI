/**
 * Typed access to build-time environment variables (only `VITE_*` are exposed to the client).
 * `VITE_API_BASE_URL` is empty by default: requests stay same-origin and the Vite dev server
 * proxies `/api` and `/health` to the backend.
 */
export const env = {
  apiBaseUrl: (import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/+$/, ''),
} as const
