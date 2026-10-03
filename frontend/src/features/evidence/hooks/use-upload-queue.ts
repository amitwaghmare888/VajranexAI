import { useCallback, useRef, useState } from 'react'

import { ApiError } from '@/shared/api/problem'
import { sha256Hex, sniffFile } from '@/shared/lib/sniff-file'

import { uploadEvidenceFile } from '../api'
import type { QueueItem } from '../types'

/** Mirrors backend MAX_UPLOAD_MB (per file). */
export const MAX_FILE_BYTES = 20 * 1024 * 1024

let nextId = 0

/**
 * Files waiting to be uploaded: each is sniffed and hashed in the browser first ("hashed", or
 * "rejected" with a reason), then uploaded one at a time with progress ("uploading", then
 * "processing" while the server parses it) and checked against the server's SHA-256 ("ready").
 */
export function useUploadQueue() {
  // The ref is the source of truth (async uploads read it); state mirrors it for rendering.
  const itemsRef = useRef<QueueItem[]>([])
  const [items, setItems] = useState<QueueItem[]>([])
  const commit = useCallback((next: QueueItem[]) => {
    itemsRef.current = next
    setItems(next)
  }, [])

  const patch = useCallback(
    (id: string, update: Partial<QueueItem>) => {
      commit(itemsRef.current.map((item) => (item.id === id ? { ...item, ...update } : item)))
    },
    [commit],
  )

  const add = useCallback(
    (files: Iterable<File>) => {
      for (const file of files) {
        const id = `file-${String(++nextId)}`
        const item: QueueItem = {
          id,
          file,
          sniff: null,
          sha256: undefined,
          state: 'hashing',
          progress: 0,
          reason: undefined,
          result: undefined,
        }
        commit([...itemsRef.current, item])
        void inspect(file).then((update) => {
          const duplicate = itemsRef.current.some(
            (other) => other.id !== id && other.sha256 && other.sha256 === update.sha256,
          )
          patch(id, duplicate ? { ...update, state: 'rejected', reason: 'Already added' } : update)
        })
      }
    },
    [commit, patch],
  )

  const remove = useCallback(
    (id: string) => {
      commit(itemsRef.current.filter((item) => item.id !== id))
    },
    [commit],
  )

  /** Upload every hashed file to `caseId`; returns how many are ready afterwards. */
  const uploadAll = useCallback(
    async (caseId: string): Promise<number> => {
      for (const item of itemsRef.current.filter((i) => i.state === 'hashed')) {
        patch(item.id, { state: 'uploading', progress: 0 })
        try {
          const result = await uploadEvidenceFile(caseId, item.file, (share) => {
            patch(item.id, share < 1 ? { progress: share } : { progress: 1, state: 'processing' })
          })
          const matches = result.sha256 === item.sha256
          patch(item.id, {
            result,
            state: matches ? 'ready' : 'rejected',
            reason: matches ? undefined : 'The server hash differs from the local one',
          })
        } catch (error) {
          const reason = error instanceof ApiError ? error.message : 'Upload failed'
          patch(item.id, { state: 'rejected', reason })
        }
      }
      return itemsRef.current.filter((i) => i.state === 'ready').length
    },
    [patch],
  )

  const clearDone = useCallback(() => {
    commit(itemsRef.current.filter((item) => item.state !== 'ready'))
  }, [commit])

  const valid = items.filter((i) => i.state !== 'rejected')
  return {
    items,
    add,
    remove,
    uploadAll,
    clearDone,
    validCount: valid.length,
    validBytes: valid.reduce((sum, i) => sum + i.file.size, 0),
    busy: items.some((i) => ['hashing', 'uploading', 'processing'].includes(i.state)),
  }
}

async function inspect(file: File): Promise<Partial<QueueItem>> {
  if (file.size === 0) return { state: 'rejected', reason: 'The file is empty' }
  if (file.size > MAX_FILE_BYTES) return { state: 'rejected', reason: 'Larger than 20 MB' }
  const sniff = await sniffFile(file)
  if (!sniff) return { state: 'rejected', reason: 'Unsupported file type' }
  return { sniff, sha256: await sha256Hex(file), state: 'hashed' }
}
