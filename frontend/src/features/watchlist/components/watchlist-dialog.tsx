import { zodResolver } from '@hookform/resolvers/zod'
import { LoaderCircle } from 'lucide-react'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { toast } from 'sonner'
import { z } from 'zod'

import { ApiError } from '@/shared/api/problem'
import { cn } from '@/shared/lib/utils'
import { Button } from '@/shared/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/shared/ui/dialog'
import { showErrorToast } from '@/shared/ui/error-toast'
import { Input } from '@/shared/ui/input'
import { Label } from '@/shared/ui/label'
import { MonoText } from '@/shared/ui/mono-text'
import { Textarea } from '@/shared/ui/textarea'

import { useAddToWatchlist, useRemoveFromWatchlist, useUpdateWatchlistEntry } from '../api'
import { IDENTIFIER_TYPES, type IdentifierType, type WatchlistStatus } from '../types'

const NOTE_MAX = 1000
const FIELD_ERROR = 'text-xs text-destructive'

const schema = z.object({
  type: z.enum(IDENTIFIER_TYPES as [IdentifierType, ...IdentifierType[]]),
  value: z.string().trim().min(1, 'Enter the identifier').max(512),
  status: z.enum(['malicious', 'suspicious']),
  note: z
    .string()
    .trim()
    .max(NOTE_MAX, `At most ${String(NOTE_MAX)} characters`),
})
type Values = z.infer<typeof schema>

export interface WatchlistTarget {
  type: IdentifierType
  /** The full normalised value (what is stored). */
  value: string
  /** The safe label shown to the user. */
  label: string
}

export interface ExistingEntry {
  id: string
  status: WatchlistStatus
  note: string
}

interface WatchlistDialogProps {
  open: boolean
  onOpenChange: (open: boolean) => void
  /** A known identifier (from the graph or a profile); without it the user types one. */
  target?: WatchlistTarget
  /** Editing an entry instead of adding one. */
  entry?: ExistingEntry
}

/** Add an identifier to the watchlist, or change or remove an entry: status and a note. */
export function WatchlistDialog({ open, onOpenChange, target, entry }: WatchlistDialogProps) {
  const add = useAddToWatchlist()
  const update = useUpdateWatchlistEntry()
  const remove = useRemoveFromWatchlist()
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors },
  } = useForm<Values>({
    resolver: zodResolver(schema),
    values: {
      type: target?.type ?? 'Phone',
      value: target?.value ?? '',
      status: entry?.status ?? 'malicious',
      note: entry?.note ?? '',
    },
  })
  const busy = add.isPending || update.isPending || remove.isPending
  // Removing takes two clicks: the first asks for confirmation (QA-10).
  const [confirmRemove, setConfirmRemove] = useState(false)
  const changeOpen = (next: boolean) => {
    setConfirmRemove(false)
    onOpenChange(next)
  }
  const close = () => {
    changeOpen(false)
  }

  const submit = handleSubmit((values) => {
    if (entry) {
      update.mutate(
        { id: entry.id, status: values.status, note: values.note },
        {
          onSuccess: () => {
            toast.success('Watchlist entry updated')
            close()
          },
          onError: (error) => {
            showErrorToast('Could not update the entry', error)
          },
        },
      )
      return
    }
    add.mutate(values, {
      onSuccess: () => {
        toast.success('Added to the watchlist. New cases containing it will be flagged.')
        close()
      },
      onError: (error) => {
        if (error instanceof ApiError && (error.status === 409 || error.status === 422)) {
          setError('value', { message: error.message })
        } else {
          showErrorToast('Could not add to the watchlist', error)
        }
      },
    })
  })

  return (
    <Dialog open={open} onOpenChange={changeOpen}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>{entry ? 'Edit watchlist entry' : 'Add to watchlist'}</DialogTitle>
          <DialogDescription>
            New evidence containing this identifier is flagged in the investigation and notifies the
            workspace.
          </DialogDescription>
        </DialogHeader>
        <form id="watchlist-form" onSubmit={(event) => void submit(event)} className="grid gap-4">
          {target ? (
            <p className="rounded-lg border bg-surface-2 px-3 py-2 text-sm">
              <span className="mr-2 text-muted-foreground">{target.type}</span>
              <MonoText className="break-all">{target.label}</MonoText>
            </p>
          ) : (
            <div className="grid grid-cols-[120px_1fr] gap-2">
              <div className="grid gap-1.5">
                <Label htmlFor="watchlist-type">Type</Label>
                <select
                  id="watchlist-type"
                  className="h-8 rounded-lg border bg-surface-3 px-2 text-sm"
                  {...register('type')}
                >
                  {IDENTIFIER_TYPES.map((type) => (
                    <option key={type} value={type}>
                      {type === 'Account' ? 'UPI / Account' : type}
                    </option>
                  ))}
                </select>
              </div>
              <div className="grid gap-1.5">
                <Label htmlFor="watchlist-value">Identifier</Label>
                <Input
                  id="watchlist-value"
                  className="font-mono"
                  placeholder="+91 98765 43210"
                  aria-invalid={errors.value ? true : undefined}
                  {...register('value')}
                />
              </div>
            </div>
          )}
          {errors.value && <p className={FIELD_ERROR}>{errors.value.message}</p>}
          <fieldset className="grid gap-1.5">
            <legend className="mb-1.5 text-sm font-medium">Status</legend>
            <div className="flex gap-2">
              {(['malicious', 'suspicious'] as const).map((status) => (
                <label
                  key={status}
                  className={cn(
                    'flex flex-1 cursor-pointer items-center gap-2 rounded-lg border px-3 py-2 text-sm has-checked:border-primary has-checked:bg-primary/10',
                  )}
                >
                  <input
                    type="radio"
                    value={status}
                    className="accent-primary"
                    {...register('status')}
                  />
                  <span
                    aria-hidden
                    className={cn(
                      'size-2 rounded-full',
                      status === 'malicious' ? 'bg-severity-critical' : 'bg-severity-medium',
                    )}
                  />
                  {status === 'malicious' ? 'Malicious' : 'Suspicious'}
                </label>
              ))}
            </div>
          </fieldset>
          <div className="grid gap-1.5">
            <Label htmlFor="watchlist-note">Note</Label>
            <Textarea
              id="watchlist-note"
              rows={3}
              placeholder="Why it is on the watchlist (seen by the whole workspace)"
              aria-invalid={errors.note ? true : undefined}
              {...register('note')}
            />
            {errors.note && <p className={FIELD_ERROR}>{errors.note.message}</p>}
          </div>
          {confirmRemove && (
            <p role="alert" className="rounded-lg border bg-surface-2 px-3 py-2 text-sm">
              Remove this identifier? New cases containing it will no longer be flagged.
            </p>
          )}
        </form>
        <DialogFooter className="gap-2 sm:justify-between">
          {entry ? (
            <Button
              variant="destructive"
              disabled={busy}
              onClick={() => {
                if (!confirmRemove) {
                  setConfirmRemove(true)
                  return
                }
                remove.mutate(entry.id, {
                  onSuccess: () => {
                    toast.success('Removed from the watchlist')
                    close()
                  },
                  onError: (error) => {
                    showErrorToast('Could not remove the entry', error)
                  },
                })
              }}
            >
              {confirmRemove ? 'Confirm removal' : 'Remove from watchlist'}
            </Button>
          ) : (
            <span />
          )}
          <div className="flex gap-2">
            <Button variant="ghost" onClick={close}>
              Cancel
            </Button>
            <Button type="submit" form="watchlist-form" disabled={busy}>
              {busy && <LoaderCircle className="animate-spin" aria-hidden />}
              {entry ? 'Save' : 'Add to watchlist'}
            </Button>
          </div>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
