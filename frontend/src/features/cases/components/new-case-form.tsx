import { zodResolver } from '@hookform/resolvers/zod'
import { LoaderCircle, Play } from 'lucide-react'
import { useForm, useWatch } from 'react-hook-form'
import { useNavigate } from 'react-router'
import { z } from 'zod'

import { DropZone, EvidenceInputTabs, urlLines, useUploadQueue } from '@/features/evidence'
import { formatBytes } from '@/shared/lib/format-bytes'
import { Button } from '@/shared/ui/button'
import { showErrorToast } from '@/shared/ui/error-toast'
import { Input } from '@/shared/ui/input'
import { Label } from '@/shared/ui/label'
import { Textarea } from '@/shared/ui/textarea'

import { useCreateInvestigatedCase } from '../api'
import { NewCaseQueue } from './new-case-queue'

// Limits mirror backend CaseCreateIn, EvidenceCreateIn and UrlListIn.
const newCaseSchema = z.object({
  title: z.string().trim().min(1, 'Give the case a title').max(200),
  description: z.string().trim().max(2000).optional(),
  kind: z.enum(['text', 'chat']),
  text: z.string().trim().max(100_000),
  urls: z
    .string()
    .refine((value) => urlLines(value).length <= 100, 'At most 100 URLs')
    .refine((value) => urlLines(value).every((l) => l.length <= 2048), 'A URL is too long'),
})

type NewCaseValues = z.infer<typeof newCaseSchema>

const CARD = 'rounded-xl border bg-card p-5'
const FIELD_ERROR = 'text-xs text-destructive'

/** New case (Stitch `new_case`): details, files, pasted text and URLs, then Run investigation. */
export function NewCaseForm() {
  const navigate = useNavigate()
  const create = useCreateInvestigatedCase()
  const queue = useUploadQueue()
  const {
    register,
    handleSubmit,
    control,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<NewCaseValues>({
    resolver: zodResolver(newCaseSchema),
    defaultValues: { title: '', description: '', kind: 'text', text: '', urls: '' },
  })
  const [text, urls] = useWatch({ control, name: ['text', 'urls'] })
  const textBytes = new TextEncoder().encode(text.trim()).length
  const urlCount = urlLines(urls).length
  const items = queue.validCount + (textBytes ? 1 : 0) + urlCount

  const onSubmit = handleSubmit(async (values) => {
    if (items === 0) {
      setError('text', { message: 'Add at least one file, message or URL' })
      return
    }
    try {
      const caseId = await create.mutateAsync({
        title: values.title,
        description: values.description,
        text: values.text,
        kind: values.kind,
        urls: urlLines(values.urls),
        uploadFiles: queue.validCount ? queue.uploadAll : undefined,
      })
      await navigate(`/cases/${caseId}`)
    } catch (error) {
      showErrorToast('Could not start the investigation', error)
    }
  })

  return (
    <form onSubmit={(event) => void onSubmit(event)} noValidate>
      <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_360px]">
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
            <div className="mt-4 space-y-4">
              <DropZone onFiles={queue.add} disabled={isSubmitting} />
              <EvidenceInputTabs
                text={
                  <div className="grid gap-2">
                    <fieldset className="flex gap-4 text-sm">
                      <legend className="sr-only">Evidence type</legend>
                      {(['text', 'chat'] as const).map((kind) => (
                        <label key={kind} className="flex items-center gap-2">
                          <input
                            type="radio"
                            value={kind}
                            {...register('kind')}
                            className="accent-primary"
                          />
                          {kind === 'text' ? 'Single message' : 'Chat conversation'}
                        </label>
                      ))}
                    </fieldset>
                    <Label htmlFor="evidence-text">Evidence text</Label>
                    <Textarea
                      id="evidence-text"
                      rows={8}
                      className="font-mono text-[13px]"
                      placeholder="Paste the suspicious message here"
                      aria-invalid={errors.text ? true : undefined}
                      {...register('text')}
                    />
                    {errors.text && <p className={FIELD_ERROR}>{errors.text.message}</p>}
                  </div>
                }
                urls={
                  <div className="grid gap-1.5">
                    <Label htmlFor="evidence-urls">URLs, one per line</Label>
                    <Textarea
                      id="evidence-urls"
                      rows={6}
                      className="font-mono text-[13px]"
                      placeholder="hxxp://example[.]in/login"
                      aria-invalid={errors.urls ? true : undefined}
                      {...register('urls')}
                    />
                    {errors.urls && <p className={FIELD_ERROR}>{errors.urls.message}</p>}
                  </div>
                }
              />
            </div>
          </section>
        </div>
        <NewCaseQueue queue={queue} textBytes={textBytes} urlCount={urlCount} />
      </div>

      <div className="sticky bottom-0 z-20 -mx-6 mt-6 border-t material-bar">
        <div className="flex items-center justify-between gap-4 px-6 py-3">
          <p className="flex items-center gap-2 text-sm">
            <span
              aria-hidden
              className={
                items ? 'size-2 rounded-full bg-status-online' : 'size-2 rounded-full bg-surface-3'
              }
            />
            <span className="font-medium">{items}</span> valid item{items === 1 ? '' : 's'} ·{' '}
            <span className="font-mono">{formatBytes(queue.validBytes + textBytes)}</span>
          </p>
          <Button type="submit" disabled={isSubmitting || queue.busy}>
            {isSubmitting ? (
              <LoaderCircle className="animate-spin" aria-hidden />
            ) : (
              <Play aria-hidden />
            )}
            {isSubmitting ? 'Starting…' : 'Run investigation'}
          </Button>
        </div>
      </div>
    </form>
  )
}
