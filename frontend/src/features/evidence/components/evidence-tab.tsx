import { useQueryClient } from '@tanstack/react-query'
import { FileSearch, LoaderCircle, Plus, RotateCw, ShieldCheck, Upload } from 'lucide-react'
import { useState } from 'react'
import { toast } from 'sonner'

import { cn } from '@/shared/lib/utils'
import { Button } from '@/shared/ui/button'
import { EmptyState } from '@/shared/ui/empty-state'
import { showErrorToast } from '@/shared/ui/error-toast'
import { Label } from '@/shared/ui/label'
import { Skeleton } from '@/shared/ui/skeleton'
import { Textarea } from '@/shared/ui/textarea'

import { urlLines, useAddEvidence, useCaseEvidence } from '../api'
import { useUploadQueue } from '../hooks/use-upload-queue'
import { DropZone } from './drop-zone'
import { EvidenceInputTabs } from './evidence-input-tabs'
import { EvidenceList } from './evidence-list'
import { SimSwapCard } from './sim-swap-card'
import { UploadQueueList } from './upload-queue-list'

const CARD = 'rounded-xl border bg-card p-5'

/** Case Evidence tab: every item with its hash, and (for editors) adding more evidence. */
export function EvidenceTab({ caseId, canEdit }: { caseId: string; canEdit: boolean }) {
  const evidence = useCaseEvidence(caseId)
  const top = evidence.data?.filter((item) => !item.parent_evidence_id) ?? []
  return (
    // Viewers have no add panel: the list takes the full width (QA-22).
    <div className={cn('grid gap-4', canEdit && 'lg:grid-cols-[minmax(0,1fr)_380px]')}>
      <section className={CARD} aria-labelledby="evidence-list-title">
        <h2 id="evidence-list-title" className="text-base font-semibold">
          Evidence · {top.length}
        </h2>
        {evidence.isPending ? (
          <div className="mt-4 space-y-3" aria-busy="true" aria-label="Loading evidence">
            <Skeleton className="h-12 w-full" />
            <Skeleton className="h-12 w-full" />
          </div>
        ) : evidence.isError ? (
          <div role="alert" className="mt-3 text-sm">
            <p>The evidence could not be loaded.</p>
            <Button className="mt-2" variant="outline" onClick={() => void evidence.refetch()}>
              <RotateCw aria-hidden />
              Retry
            </Button>
          </div>
        ) : top.length === 0 ? (
          <EmptyState
            icon={FileSearch}
            title="No evidence yet"
            description="Add a chat export, screenshot, PDF, voice note or URL list."
          />
        ) : (
          <EvidenceList items={evidence.data} />
        )}
        <p className="mt-3 flex gap-2 border-t pt-3 text-xs text-muted-foreground">
          <ShieldCheck className="size-4 shrink-0" aria-hidden />
          Files are hashed on upload. Originals are never modified.
        </p>
      </section>
      {canEdit && (
        <div className="space-y-4">
          <AddEvidence caseId={caseId} />
          <SimSwapCard caseId={caseId} />
        </div>
      )}
    </div>
  )
}

function AddEvidence({ caseId }: { caseId: string }) {
  const queue = useUploadQueue()
  const queryClient = useQueryClient()
  const add = useAddEvidence(caseId)
  const [text, setText] = useState('')
  const [urls, setUrls] = useState('')
  const pending = queue.items.filter((item) => item.state === 'hashed').length

  async function upload() {
    const ready = await queue.uploadAll(caseId)
    await queryClient.invalidateQueries({ queryKey: ['cases'] })
    if (ready) toast.success('Evidence added. Run the investigation again to include it.')
  }

  function addTyped() {
    add.mutate(
      { text: text.trim() || undefined, urls: urlLines(urls) },
      {
        onSuccess: () => {
          setText('')
          setUrls('')
          toast.success('Evidence added. Run the investigation again to include it.')
        },
        onError: (error) => {
          showErrorToast('Could not add the evidence', error)
        },
      },
    )
  }

  return (
    <section className={CARD} aria-labelledby="add-evidence-title">
      <h2 id="add-evidence-title" className="text-base font-semibold">
        Add evidence
      </h2>
      <div className="mt-4 space-y-3">
        <DropZone onFiles={queue.add} disabled={queue.busy} />
        {queue.items.length > 0 && <UploadQueueList items={queue.items} onRemove={queue.remove} />}
        {pending > 0 && (
          <Button className="w-full" onClick={() => void upload()} disabled={queue.busy}>
            {queue.busy ? (
              <LoaderCircle className="animate-spin" aria-hidden />
            ) : (
              <Upload aria-hidden />
            )}
            Upload {pending} file{pending === 1 ? '' : 's'}
          </Button>
        )}
        <EvidenceInputTabs
          text={
            <div className="grid gap-1.5">
              <Label htmlFor="add-text">Message or chat text</Label>
              <Textarea
                id="add-text"
                rows={5}
                className="font-mono text-[13px]"
                value={text}
                onChange={(event) => {
                  setText(event.target.value)
                }}
              />
            </div>
          }
          urls={
            <div className="grid gap-1.5">
              <Label htmlFor="add-urls">URLs, one per line</Label>
              <Textarea
                id="add-urls"
                rows={5}
                className="font-mono text-[13px]"
                placeholder="hxxp://example[.]in/login"
                value={urls}
                onChange={(event) => {
                  setUrls(event.target.value)
                }}
              />
            </div>
          }
        />
        <Button
          variant="outline"
          className="w-full"
          disabled={add.isPending || (!text.trim() && urlLines(urls).length === 0)}
          onClick={addTyped}
        >
          <Plus aria-hidden />
          Add text or URLs
        </Button>
      </div>
    </section>
  )
}
