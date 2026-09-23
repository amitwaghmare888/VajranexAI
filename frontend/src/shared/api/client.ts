import createClient from 'openapi-fetch'

import { env } from '@/shared/config/env'

import type { paths } from './schema'

/**
 * Typed client for `/api/v1`, generated from the backend OpenAPI schema (`just gen-api`).
 * Health probes are outside the schema on purpose; see `features/system-status`.
 */
export const apiClient = createClient<paths>({ baseUrl: env.apiBaseUrl })
