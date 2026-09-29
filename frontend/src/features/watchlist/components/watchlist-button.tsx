import { Eye, Pencil } from 'lucide-react'
import { useState } from 'react'

import { useMe } from '@/features/auth'
import { Button } from '@/shared/ui/button'

import { IDENTIFIER_TYPES, type IdentifierType, type WatchlistStatus } from '../types'
import { WatchlistDialog } from './watchlist-dialog'
import { WatchlistStatusChip } from './watchlist-status-chip'

export interface WatchlistSubject {
  type: string
  value: string
  label: string
  watchlist: { entry_id: string; status: string; note: string } | null
}

function isIdentifierType(type: string): type is IdentifierType {
  return (IDENTIFIER_TYPES as readonly string[]).includes(type)
}

/**
 * "Add to watchlist" for an identifier, or its status with "Edit watchlist entry" when it is
 * already watched. Viewers see the status only. Nothing for non-identifiers (organisations).
 */
export function WatchlistButton({ subject }: { subject: WatchlistSubject }) {
  const [open, setOpen] = useState(false)
  const { data: account } = useMe()
  const canEdit = account?.role !== 'viewer'
  const { type, watchlist } = subject
  if (!isIdentifierType(type)) return null
  if (!canEdit) {
    return watchlist ? (
      <WatchlistStatusChip status={watchlist.status} className="self-start" />
    ) : null
  }
  return (
    <>
      <Button
        variant="outline"
        onClick={() => {
          setOpen(true)
        }}
      >
        {watchlist ? <Pencil aria-hidden /> : <Eye aria-hidden />}
        {watchlist ? 'Edit watchlist entry' : 'Add to watchlist'}
      </Button>
      <WatchlistDialog
        open={open}
        onOpenChange={setOpen}
        target={{ type, value: subject.value, label: subject.label }}
        entry={
          watchlist
            ? {
                id: watchlist.entry_id,
                status: watchlist.status as WatchlistStatus,
                note: watchlist.note,
              }
            : undefined
        }
      />
    </>
  )
}
