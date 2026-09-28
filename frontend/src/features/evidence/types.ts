import type { components } from '@/shared/api/schema'
import type { SniffResult } from '@/shared/lib/sniff-file'

type Schemas = components['schemas']

export type EvidenceItem = Schemas['EvidenceOut']
export type EvidenceUpload = Schemas['EvidenceUploadOut']
export type TimelineItem = Schemas['TimelineItemOut']

/** Lifecycle of a file in the upload queue (DESIGN.md 9.5). */
export type QueueState = 'hashing' | 'hashed' | 'uploading' | 'processing' | 'ready' | 'rejected'

export interface QueueItem {
  id: string
  file: File
  sniff: SniffResult | null
  sha256: string | undefined
  state: QueueState
  /** Upload progress 0 to 1. */
  progress: number
  reason: string | undefined
  result: EvidenceUpload | undefined
}
