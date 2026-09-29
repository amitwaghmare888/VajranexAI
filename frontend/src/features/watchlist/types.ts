import type { components } from '@/shared/api/schema'

type Schemas = components['schemas']

export type Watchlist = Schemas['WatchlistOut']
export type WatchlistItem = Schemas['WatchlistItemOut']
export type WatchlistEntry = Schemas['WatchlistEntryOut']
export type WatchlistCreate = Schemas['WatchlistCreateIn']
export type IdentifierType = WatchlistCreate['type']
export type WatchlistStatus = WatchlistCreate['status']

export const IDENTIFIER_TYPES: readonly IdentifierType[] = [
  'Phone',
  'Email',
  'URL',
  'Domain',
  'Account',
  'IP',
]

export interface WatchlistFilters {
  type?: IdentifierType
  status?: WatchlistStatus
  q?: string
}
