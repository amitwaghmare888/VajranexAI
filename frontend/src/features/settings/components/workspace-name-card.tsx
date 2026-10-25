import { zodResolver } from '@hookform/resolvers/zod'
import { useEffect } from 'react'
import { useForm } from 'react-hook-form'
import { toast } from 'sonner'
import { z } from 'zod'

import { useMe } from '@/features/auth'
import { Button } from '@/shared/ui/button'
import { showErrorToast } from '@/shared/ui/error-toast'
import { Input } from '@/shared/ui/input'
import { Skeleton } from '@/shared/ui/skeleton'

import { useRenameWorkspace } from '../api'

const NAME_MAX_LENGTH = 100 // backend NAME_MAX_LENGTH
const schema = z.object({
  name: z
    .string()
    .trim()
    .min(1, 'Enter a workspace name.')
    .max(NAME_MAX_LENGTH, 'Workspace name is too long.'),
})

/** The workspace name: admins rename it (audited); everyone else sees it. */
export function WorkspaceNameCard() {
  const { data: account, isPending } = useMe()
  const rename = useRenameWorkspace()
  const isAdmin = account?.role === 'admin'
  const current = account?.workspace.name ?? ''
  const form = useForm({ resolver: zodResolver(schema), defaultValues: { name: current } })
  const { reset } = form

  useEffect(() => {
    reset({ name: current })
  }, [current, reset])

  const save = form.handleSubmit(({ name }) => {
    rename.mutate(name, {
      onSuccess: (workspace) => {
        toast.success(`Workspace renamed to ${workspace.name}.`)
      },
      onError: (error) => {
        showErrorToast('Could not rename the workspace', error)
      },
    })
  })
  const error = form.formState.errors.name?.message

  return (
    <section aria-labelledby="workspace-name-title" className="rounded-xl border bg-card p-5">
      <h2 id="workspace-name-title" className="text-base font-semibold">
        Workspace
      </h2>
      {isPending ? (
        <Skeleton className="mt-3 h-9 w-72" />
      ) : isAdmin ? (
        <form
          onSubmit={(event) => void save(event)}
          className="mt-3 flex flex-wrap items-start gap-2"
        >
          <div className="grid min-w-0 flex-1 gap-1.5 sm:max-w-sm">
            <label htmlFor="workspace-name" className="text-xs text-muted-foreground">
              Name
            </label>
            <Input
              id="workspace-name"
              aria-invalid={error ? true : undefined}
              aria-describedby={error ? 'workspace-name-error' : undefined}
              {...form.register('name')}
            />
            {error && (
              <p id="workspace-name-error" className="text-xs text-destructive">
                {error}
              </p>
            )}
          </div>
          <Button
            type="submit"
            className="mt-5"
            disabled={rename.isPending || !form.formState.isDirty}
          >
            {rename.isPending ? 'Saving…' : 'Save'}
          </Button>
        </form>
      ) : (
        <div className="mt-3 text-sm">
          <p>{current}</p>
          <p className="mt-1 text-xs text-muted-foreground">Only admins can rename it.</p>
        </div>
      )}
    </section>
  )
}
