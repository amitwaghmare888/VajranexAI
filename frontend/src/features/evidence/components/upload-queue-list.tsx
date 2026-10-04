import {
  CircleAlert,
  CircleCheck,
  FileAudio,
  FileImage,
  FileText,
  LoaderCircle,
  MessagesSquare,
  X,
} from 'lucide-react'

import { formatBytes } from '@/shared/lib/format-bytes'
import { Button } from '@/shared/ui/button'
import { MonoText } from '@/shared/ui/mono-text'
import { plural } from '@/shared/lib/plural'

import type { QueueItem } from '../types'

const ICON = {
  pdf: FileText,
  image: FileImage,
  audio: FileAudio,
  text: FileText,
  chat: MessagesSquare,
}

const STATE_LABEL: Record<QueueItem['state'], string> = {
  hashing: 'Hashing…',
  hashed: 'Hashed',
  uploading: 'Uploading',
  processing: 'Processing…',
  ready: 'Ready',
  rejected: 'Rejected',
}

/** Files waiting for upload with type chip, SHA-256, progress and state (DESIGN.md 9.5). */
export function UploadQueueList({
  items,
  onRemove,
}: {
  items: QueueItem[]
  onRemove?: (id: string) => void
}) {
  return (
    <ul className="divide-y" aria-label="Files">
      {items.map((item) => {
        const Icon = item.sniff ? ICON[item.sniff.kind] : CircleAlert
        const rejected = item.state === 'rejected'
        const percent = Math.round(item.progress * 100)
        return (
          <li key={item.id} className="flex items-start gap-3 py-3">
            <span className="flex size-8 shrink-0 items-center justify-center rounded-lg border bg-surface-2">
              <Icon
                className={rejected ? 'size-4 text-destructive' : 'size-4 text-muted-foreground'}
                aria-hidden
              />
            </span>
            <div className="min-w-0 flex-1">
              <div className="flex items-start justify-between gap-2">
                <p className="truncate text-sm font-medium" title={item.file.name}>
                  {item.file.name}
                </p>
                <StateBadge item={item} />
              </div>
              <p className="mt-0.5 flex flex-wrap items-center gap-1.5 text-xs text-muted-foreground">
                <span className="font-mono">{formatBytes(item.file.size)}</span>
                {item.sniff && (
                  <span className="rounded-md border bg-surface-2 px-1.5 py-px">
                    {item.sniff.label}
                  </span>
                )}
                {item.result?.duplicate && <span>Already in the case</span>}
                {item.result && item.result.derived_count > 0 && (
                  <span>
                    {item.sniff?.kind === 'chat'
                      ? plural(item.result.derived_count, 'message')
                      : plural(item.result.derived_count, 'derived item')}
                  </span>
                )}
              </p>
              {item.sha256 && (
                <MonoText
                  className="mt-0.5 block text-xs text-muted-foreground"
                  title={item.sha256}
                >
                  SHA-256 {item.sha256.slice(0, 4)}…{item.sha256.slice(-4)}
                </MonoText>
              )}
              {rejected && item.reason && (
                <p className="mt-0.5 text-xs text-destructive">{item.reason}</p>
              )}
              {item.state === 'uploading' && (
                <div
                  role="progressbar"
                  aria-label={`Uploading ${item.file.name}`}
                  aria-valuemin={0}
                  aria-valuemax={100}
                  aria-valuenow={percent}
                  className="mt-1.5 h-1 overflow-hidden rounded-full bg-surface-3"
                >
                  <div
                    className="h-full rounded-full bg-primary"
                    style={{ width: `${String(percent)}%` }}
                  />
                </div>
              )}
            </div>
            {onRemove && (item.state === 'hashed' || rejected) && (
              <Button
                variant="ghost"
                size="icon-sm"
                aria-label={`Remove ${item.file.name}`}
                onClick={() => {
                  onRemove(item.id)
                }}
              >
                <X aria-hidden />
              </Button>
            )}
          </li>
        )
      })}
    </ul>
  )
}

function StateBadge({ item }: { item: QueueItem }) {
  const busy = item.state === 'hashing' || item.state === 'uploading' || item.state === 'processing'
  const tone =
    item.state === 'rejected'
      ? 'text-destructive'
      : item.state === 'hashed' || item.state === 'ready'
        ? 'text-status-online'
        : 'text-muted-foreground'
  return (
    <span className={`flex shrink-0 items-center gap-1 text-xs ${tone}`}>
      {busy ? (
        <LoaderCircle className="size-3.5 animate-spin" aria-hidden />
      ) : item.state === 'rejected' ? (
        <CircleAlert className="size-3.5" aria-hidden />
      ) : (
        <CircleCheck className="size-3.5" aria-hidden />
      )}
      {STATE_LABEL[item.state]}
    </span>
  )
}
