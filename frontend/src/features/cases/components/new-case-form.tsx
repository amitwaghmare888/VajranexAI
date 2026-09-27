import { zodResolver } from '@hookform/resolvers/zod'
import { FileText, LoaderCircle, Play, ShieldCheck } from 'lucide-react'
import { useForm, useWatch } from 'react-hook-form'
import { useNavigate } from 'react-router'
import { z } from 'zod'

import { Button } from '@/shared/ui/button'
import { showErrorToast } from '@/shared/ui/error-toast'
import { Input } from '@/shared/ui/input'
import { Label } from '@/shared/ui/label'
import { Textarea } from '@/shared/ui/textarea'

import { useCreateInvestigatedCase } from '../api'

// Limits mirror backend CaseCreateIn and EvidenceCreateIn.
const newCaseSchema = z.object({
  title: z.string().trim().min(1, 'Give the case a title').max(200),
  description: z.string().trim().max(2000).optional(),
  kind: z.enum(['text', 'chat']),
  text: z.string().trim().min(1, 'Paste the suspicious message or chat').max(100_000),
})

type NewCaseValues = z.infer<typeof newCaseSchema>

const CARD = 'rounded-xl border bg-card p-5'
const FIELD_ERROR = 'text-xs text-destructive'

/** New case (Stitch `new_case`): details, pasted evidence, and Run investigation. */
export function NewCaseForm() {
  const navigate = useNavigate()
  const create = useCreateInvestigatedCase()
  const {
    register,
    handleSubmit,
    control,
    formState: { errors, isSubmitting },
  } = useForm<NewCaseValues>({
    resolver: zodResolver(newCaseSchema),
    defaultValues: { title: '', description: '', kind: 'text', text: '' },
  })
  const text = useWatch({ control, name: 'text' })
  const kind = useWatch({ control, name: 'kind' })
  const bytes = new TextEncoder().encode(text).length

  const onSubmit = handleSubmit(async (values) => {
    try {
      const caseId = await create.mutateAsync(values)
      await navigate(`/cases/${caseId}`)
    } catch (error) {
      showErrorToast('Could not start the investigation', error)
    }
  })

  return (
    <form
      onSubmit={(event) => void onSubmit(event)}
      noValidate
      className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_340px]"
    >
      <div className="space-y-6">
        <section className={CARD} aria-labelledby="case-details-title">
          <h2 id="case-details-title" className="text-base font-semibold">
            Case details
          </h2>
          <div className="mt-4 grid gap-4">
            <div className="grid gap-1.5">
              <Label htmlFor="case-title">Case title</Label>
              <Input
                id="case-title"
                placeholder="Fake job offer via WhatsApp"
                aria-invalid={errors.title ? true : undefined}
                {...register('title')}
              />
              {errors.title && <p className={FIELD_ERROR}>{errors.title.message}</p>}
            </div>
            <div className="grid gap-1.5">
              <Label htmlFor="case-description">Description (optional)</Label>
              <Textarea id="case-description" rows={3} {...register('description')} />
            </div>
          </div>
        </section>

        <section className={CARD} aria-labelledby="evidence-title">
          <h2 id="evidence-title" className="text-base font-semibold">
            Add evidence
          </h2>
          <p className="mt-1 text-[13px] text-muted-foreground">
            Paste a message or a chat. File uploads (WhatsApp exports, screenshots, PDFs, audio)
            arrive in Sprint 2.
          </p>
          <fieldset className="mt-4 flex gap-4 text-sm">
            <legend className="sr-only">Evidence type</legend>
            {(['text', 'chat'] as const).map((kind) => (
              <label key={kind} className="flex items-center gap-2">
                <input type="radio" value={kind} {...register('kind')} className="accent-primary" />
                {kind === 'text' ? 'Single message' : 'Chat conversation'}
              </label>
            ))}
          </fieldset>
          <div className="mt-3 grid gap-1.5">
            <Label htmlFor="evidence-text">Evidence text</Label>
            <Textarea
              id="evidence-text"
              rows={9}
              className="font-mono text-[13px]"
              placeholder="Paste the suspicious message here"
              aria-invalid={errors.text ? true : undefined}
              {...register('text')}
            />
            {errors.text && <p className={FIELD_ERROR}>{errors.text.message}</p>}
          </div>
        </section>
      </div>

      <aside className="space-y-4">
        <section className={CARD} aria-labelledby="queue-title">
          <h2 id="queue-title" className="text-base font-semibold">
            Evidence · {text.trim() ? 1 : 0}
          </h2>
          {text.trim() ? (
            <div className="mt-4 flex items-start gap-3 text-sm">
              <span className="flex size-8 shrink-0 items-center justify-center rounded-lg border bg-surface-2">
                <FileText className="size-4 text-muted-foreground" aria-hidden />
              </span>
              <div>
                <p className="font-medium">Pasted text</p>
                <p className="font-mono text-xs text-muted-foreground">
                  {(bytes / 1024).toFixed(1)} KB · {kind === 'chat' ? 'chat' : 'message'}
                </p>
              </div>
            </div>
          ) : (
            <p className="mt-2 text-[13px] text-muted-foreground">Nothing added yet.</p>
          )}
          <p className="mt-4 flex gap-2 border-t pt-3 text-xs text-muted-foreground">
            <ShieldCheck className="size-4 shrink-0" aria-hidden />
            Evidence is hashed (SHA-256) on upload. Originals are never modified.
          </p>
        </section>
        <Button type="submit" className="w-full" disabled={isSubmitting}>
          {isSubmitting ? (
            <LoaderCircle className="animate-spin" aria-hidden />
          ) : (
            <Play aria-hidden />
          )}
          {isSubmitting ? 'Starting…' : 'Run investigation'}
        </Button>
      </aside>
    </form>
  )
}
