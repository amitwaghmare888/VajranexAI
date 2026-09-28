import { FileText, Link2, ShieldCheck } from 'lucide-react'

import { UploadQueueList, type useUploadQueue } from '@/features/evidence'
import { formatBytes } from '@/shared/lib/format-bytes'

/** Right column of New case: files, pasted text and URLs waiting to be added (Stitch queue). */
export function NewCaseQueue({
  queue,
  textBytes,
  urlCount,
}: {
  queue: ReturnType<typeof useUploadQueue>
  textBytes: number
  urlCount: number
}) {
  const total = queue.items.length + (textBytes ? 1 : 0) + (urlCount ? 1 : 0)
  return (
    <aside className="rounded-xl border bg-card p-5 lg:self-start" aria-labelledby="queue-title">
      <div className="flex items-baseline justify-between">
        <h2 id="queue-title" className="text-base font-semibold">
          Evidence · {queue.validCount + (textBytes ? 1 : 0) + urlCount}
        </h2>
        <span className="text-xs text-muted-foreground">Ingestion queue</span>
      </div>
      {total === 0 ? (
        <p className="mt-2 text-[13px] text-muted-foreground">Nothing added yet.</p>
      ) : (
        <div className="mt-2">
          <UploadQueueList items={queue.items} onRemove={queue.remove} />
          {textBytes > 0 && (
            <QueueRow
              icon={FileText}
              title="Pasted text"
              detail={`${formatBytes(textBytes)} · text`}
            />
          )}
          {urlCount > 0 && (
            <QueueRow
              icon={Link2}
              title="URL list"
              detail={`${String(urlCount)} URL${urlCount === 1 ? '' : 's'} · checked, never visited`}
            />
          )}
        </div>
      )}
      <p className="mt-4 flex gap-2 border-t pt-3 text-xs text-muted-foreground">
        <ShieldCheck className="size-4 shrink-0" aria-hidden />
        Files are hashed on upload. Originals are never modified.
      </p>
    </aside>
  )
}

function QueueRow({
  icon: Icon,
  title,
  detail,
}: {
  icon: typeof FileText
  title: string
  detail: string
}) {
  return (
    <div className="flex items-start gap-3 border-t py-3 first:border-t-0">
      <span className="flex size-8 shrink-0 items-center justify-center rounded-lg border bg-surface-2">
        <Icon className="size-4 text-muted-foreground" aria-hidden />
      </span>
      <div>
        <p className="text-sm font-medium">{title}</p>
        <p className="font-mono text-xs text-muted-foreground">{detail}</p>
      </div>
    </div>
  )
}
