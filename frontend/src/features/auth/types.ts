import type { components } from '@/shared/api/schema'

/** The signed-in user and their workspace (`GET /api/v1/auth/me`). */
export type Account = components['schemas']['AccountOut']
export type Role = Account['role']
